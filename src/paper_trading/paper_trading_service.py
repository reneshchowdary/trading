"""
Paper trading service.

Orchestrates the full paper trading pipeline on live market data.
"""
import time
from datetime import datetime
from typing import Optional
from src.strategy.base_strategy import BaseStrategy, MarketData
from src.strategy.signal_types import Signal, SignalAction
from src.options.trade_service import OptionsTradeService
from src.paper_trading.paper_execution_engine import PaperExecutionEngine
from src.paper_trading.position_tracker import PositionTracker
from src.backtesting.options_pricing import SimplifiedOptionPricer
from src.execution.market_hours import MarketHoursChecker
from src.utils.logger import StructuredLogger


class PaperTradingService:
    """
    Main paper trading service.
    
    Orchestrates:
    - Market data → Strategy → Signals
    - Signals → Options construction → Virtual orders
    - Virtual execution → Position tracking → P&L
    - Market hours enforcement
    - Continuous monitoring
    """
    
    def __init__(
        self,
        strategy: BaseStrategy,
        options_service: OptionsTradeService,
        logger: StructuredLogger,
        transaction_cost_per_trade: float = 100.0,
        slippage_pct: float = 0.5,
        profit_target_pct: float = 50.0,
        stop_loss_pct: float = 200.0
    ):
        """
        Initialize paper trading service.
        
        Args:
            strategy: Trading strategy
            options_service: Options trade construction service
            logger: Structured logger
            transaction_cost_per_trade: Fixed cost per trade (INR)
            slippage_pct: Slippage percentage
            profit_target_pct: Profit target percentage
            stop_loss_pct: Stop loss percentage
        """
        self.strategy = strategy
        self.options_service = options_service
        self.logger = logger
        self.module_name = "PaperTrading"
        
        # Initialize components
        self.pricer = SimplifiedOptionPricer(logger=logger)
        self.execution_engine = PaperExecutionEngine(
            pricer=self.pricer,
            logger=logger,
            transaction_cost_per_trade=transaction_cost_per_trade,
            slippage_pct=slippage_pct
        )
        self.position_tracker = PositionTracker(
            pricer=self.pricer,
            logger=logger,
            profit_target_pct=profit_target_pct,
            stop_loss_pct=stop_loss_pct
        )
        self.market_hours = MarketHoursChecker(logger=logger)
        
        # State tracking
        self.last_signal: Optional[Signal] = None
        self.last_signal_time: Optional[datetime] = None
        self.signal_cooldown_seconds = 60  # Ignore duplicate signals within 60 seconds
        
        self.logger.info(
            self.module_name,
            "Paper trading service initialized"
        )
    
    def process_market_data(
        self,
        market_data: MarketData
    ) -> dict:
        """
        Process incoming market data through the full pipeline.
        
        Args:
            market_data: Current market data
            
        Returns:
            Processing result dictionary
        """
        result = {
            "timestamp": market_data.timestamp.isoformat(),
            "security_id": market_data.security_id,
            "ltp": market_data.ltp,
            "market_open": False,
            "signal_generated": False,
            "signal_action": None,
            "trade_executed": False,
            "position_updated": False,
            "exit_triggered": False,
            "message": ""
        }
        
        # Check market hours
        can_trade, reason = self.market_hours.can_place_order(market_data.timestamp)
        result["market_open"] = can_trade
        
        if not can_trade:
            result["message"] = f"Market closed: {reason}"
            self.logger.debug(self.module_name, result["message"])
            return result
        
        # Update existing position if any
        if self.position_tracker.has_open_position():
            self.position_tracker.update_position(
                spot_price=market_data.ltp,
                current_time=market_data.timestamp
            )
            result["position_updated"] = True
            
            # Check exit conditions
            should_exit, exit_reason = self.position_tracker.check_exit_conditions(
                market_data.timestamp
            )
            
            if should_exit:
                self._handle_exit(
                    spot_price=market_data.ltp,
                    current_time=market_data.timestamp,
                    exit_reason=exit_reason
                )
                result["exit_triggered"] = True
                result["message"] = f"Position exited: {exit_reason}"
                return result
        
        # Generate signal from strategy
        signal = self.strategy.evaluate(market_data)
        
        if signal is None:
            result["message"] = "No signal generated"
            return result
        
        result["signal_generated"] = True
        result["signal_action"] = signal.action.value
        self.last_signal = signal
        self.last_signal_time = market_data.timestamp
        
        # Process signal
        if signal.action == SignalAction.NO_ACTION:
            result["message"] = "No action signal"
            return result
        
        # Check signal cooldown (avoid duplicate signals)
        if self._is_signal_duplicate(signal, market_data.timestamp):
            result["message"] = "Signal ignored (cooldown)"
            self.logger.debug(
                self.module_name,
                f"Ignoring duplicate {signal.action.value} signal (cooldown active)"
            )
            return result
        
        # Log signal
        self.logger.info(
            self.module_name,
            f"📊 Signal received: {signal.action.value} for {signal.security_id} "
            f"@ ₹{signal.current_price:.2f}"
        )
        
        # Handle signal
        if signal.action == SignalAction.EXIT:
            if self.position_tracker.has_open_position():
                self._handle_exit(
                    spot_price=market_data.ltp,
                    current_time=market_data.timestamp,
                    exit_reason="Exit signal",
                    signal_id=signal.signal_id
                )
                result["trade_executed"] = True
                result["message"] = "Exit executed"
            else:
                result["message"] = "Exit signal but no open position"
        
        elif signal.action in [SignalAction.BULLISH, SignalAction.BEARISH]:
            # Check if need to exit opposite position first
            if self.position_tracker.has_open_position():
                current_pos = self.position_tracker.get_current_position()
                if current_pos:
                    # Determine if signal is opposite to current position
                    signal_direction = "BULLISH" if signal.action == SignalAction.BULLISH else "BEARISH"
                    if current_pos.direction.value != signal_direction:
                        # Exit opposite position
                        self._handle_exit(
                            spot_price=market_data.ltp,
                            current_time=market_data.timestamp,
                            exit_reason=f"Opposite signal ({signal.action.value})",
                            signal_id=signal.signal_id
                        )
            
            # Enter new position if no position open
            if not self.position_tracker.has_open_position():
                success = self._handle_entry(
                    signal=signal,
                    spot_price=market_data.ltp,
                    current_time=market_data.timestamp
                )
                result["trade_executed"] = success
                result["message"] = "Entry executed" if success else "Entry failed"
            else:
                result["message"] = "Position already open"
        
        return result
    
    def _handle_entry(
        self,
        signal: Signal,
        spot_price: float,
        current_time: datetime
    ) -> bool:
        """
        Handle entry signal.
        
        Args:
            signal: Entry signal
            spot_price: Current spot price
            current_time: Current time
            
        Returns:
            True if entry successful
        """
        # Construct spread using options service
        instruction = self.options_service.process_signal(
            signal=signal,
            spot_price=spot_price,
            current_time=current_time
        )
        
        if instruction is None:
            self.logger.warning(
                self.module_name,
                f"Failed to construct spread for {signal.action.value} signal"
            )
            return False
        
        if instruction.get("action") != "ENTER":
            self.logger.warning(
                self.module_name,
                f"Unexpected instruction action: {instruction.get('action')}"
            )
            return False
        
        spread = instruction["spread"]
        
        # Create and execute entry order
        order = self.execution_engine.create_entry_order(
            spread=spread,
            spot_price=spot_price,
            current_time=current_time,
            signal_id=signal.signal_id
        )
        
        success, message, filled_credit = self.execution_engine.execute_entry_order(
            order=order,
            current_time=current_time
        )
        
        if not success or filled_credit is None:
            self.logger.error(
                self.module_name,
                f"Entry order execution failed: {message}"
            )
            return False
        
        # Open position
        position = self.position_tracker.open_position(
            spread=spread,
            entry_credit=filled_credit,
            entry_spot_price=spot_price,
            entry_time=current_time,
            entry_transaction_cost=order.transaction_cost,
            entry_signal_id=signal.signal_id
        )
        
        self.logger.info(
            self.module_name,
            f"✅ ENTRY COMPLETE: Position {position.position_id} opened "
            f"with credit ₹{filled_credit:.2f}"
        )
        
        return True
    
    def _handle_exit(
        self,
        spot_price: float,
        current_time: datetime,
        exit_reason: str,
        signal_id: Optional[str] = None
    ) -> bool:
        """
        Handle exit.
        
        Args:
            spot_price: Current spot price
            current_time: Current time
            exit_reason: Reason for exit
            signal_id: Signal ID if triggered by signal
            
        Returns:
            True if exit successful
        """
        if not self.position_tracker.has_open_position():
            self.logger.warning(
                self.module_name,
                "Cannot exit: no open position"
            )
            return False
        
        current_pos = self.position_tracker.get_current_position()
        if current_pos is None:
            return False
        
        # Create and execute exit order
        order = self.execution_engine.create_exit_order(
            spread=current_pos.spread,
            spot_price=spot_price,
            current_time=current_time,
            exit_reason=exit_reason,
            signal_id=signal_id
        )
        
        success, message, filled_debit = self.execution_engine.execute_exit_order(
            order=order,
            current_time=current_time
        )
        
        if not success or filled_debit is None:
            self.logger.error(
                self.module_name,
                f"Exit order execution failed: {message}"
            )
            return False
        
        # Close position
        closed_position = self.position_tracker.close_position(
            exit_debit=filled_debit,
            exit_spot_price=spot_price,
            exit_time=current_time,
            exit_transaction_cost=order.transaction_cost,
            exit_reason=exit_reason,
            exit_signal_id=signal_id
        )
        
        if closed_position:
            self.logger.info(
                self.module_name,
                f"✅ EXIT COMPLETE: Position {closed_position.position_id} closed "
                f"with P&L ₹{closed_position.realized_pnl:.2f} ({closed_position.realized_pnl_pct:+.2f}%)"
            )
        
        return True
    
    def _is_signal_duplicate(
        self,
        signal: Signal,
        current_time: datetime
    ) -> bool:
        """
        Check if signal is duplicate (same action within cooldown period).
        
        Args:
            signal: Current signal
            current_time: Current time
            
        Returns:
            True if duplicate
        """
        if self.last_signal is None or self.last_signal_time is None:
            return False
        
        # Check if same action
        if signal.action != self.last_signal.action:
            return False
        
        # Check cooldown
        time_since_last = (current_time - self.last_signal_time).total_seconds()
        return time_since_last < self.signal_cooldown_seconds
    
    def get_status(self) -> dict:
        """
        Get current paper trading status.
        
        Returns:
            Status dictionary
        """
        position = self.position_tracker.get_current_position()
        stats = self.position_tracker.get_statistics()
        order_stats = self.execution_engine.get_order_statistics()
        
        status = {
            "timestamp": datetime.now().isoformat(),
            "has_open_position": position is not None,
            "last_signal": self.last_signal.action.value if self.last_signal else None,
            "last_signal_time": self.last_signal_time.isoformat() if self.last_signal_time else None,
            "statistics": {
                "positions": stats,
                "orders": order_stats
            }
        }
        
        if position:
            status["current_position"] = {
                "position_id": position.position_id,
                "direction": position.direction.value,
                "entry_credit": position.entry_credit,
                "current_value": position.current_value,
                "unrealized_pnl": position.unrealized_pnl,
                "unrealized_pnl_pct": position.unrealized_pnl_pct,
                "days_held": position.get_days_held(),
                "days_to_expiry": position.get_days_to_expiry()
            }
        
        return status
    
    def print_status(self):
        """Print current status to console."""
        status = self.get_status()
        
        print("\n" + "="*70)
        print("PAPER TRADING STATUS")
        print("="*70)
        print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        print(f"Last Signal: {status['last_signal'] or 'None'}")
        
        if status["has_open_position"]:
            pos = status["current_position"]
            print(f"\n📊 OPEN POSITION:")
            print(f"  ID: {pos['position_id']}")
            print(f"  Direction: {pos['direction']}")
            print(f"  Entry Credit: ₹{pos['entry_credit']:.2f}")
            print(f"  Current Value: ₹{pos['current_value']:.2f}")
            print(f"  Unrealized P&L: ₹{pos['unrealized_pnl']:.2f} ({pos['unrealized_pnl_pct']:+.2f}%)")
            print(f"  Days Held: {pos['days_held']:.2f}")
            print(f"  Days to Expiry: {pos['days_to_expiry']:.2f}")
        else:
            print("\n📊 No open position")
        
        stats = status["statistics"]["positions"]
        print(f"\n📈 CUMULATIVE STATISTICS:")
        print(f"  Total Positions: {stats['total_positions']}")
        print(f"  Win Rate: {stats['win_rate']:.1f}%")
        print(f"  Net P&L: ₹{stats['net_pnl']:.2f}")
        print(f"  Average P&L: ₹{stats['average_pnl']:.2f}")
        print(f"  Max Profit: ₹{stats['max_profit']:.2f}")
        print(f"  Max Loss: ₹{stats['max_loss']:.2f}")
        print("="*70 + "\n")

# Made with Bob
