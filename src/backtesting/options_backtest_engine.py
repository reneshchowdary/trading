"""
Options backtest engine.

Orchestrates backtesting of options spread strategies using historical data.
"""
from typing import List, Optional, TYPE_CHECKING
from datetime import datetime
from src.strategy.base_strategy import BaseStrategy, MarketData
from src.strategy.signal_types import SignalAction
from src.options.trade_service import OptionsTradeService
from src.backtesting.data_types import HistoricalDataset, HistoricalCandle
from src.backtesting.options_pricing import SimplifiedOptionPricer
from src.backtesting.options_spread_simulator import OptionsSpreadSimulator, SimulatedSpreadTrade
from src.utils.logger import StructuredLogger

if TYPE_CHECKING:
    from src.options.options_types import OptionsSpread


class OptionsBacktestEngine:
    """
    Backtest engine for options spread strategies.
    
    Flow:
    1. Load historical data
    2. Replay data through strategy
    3. Translate signals to spreads
    4. Simulate spread trades
    5. Track P&L and metrics
    """
    
    def __init__(
        self,
        strategy: BaseStrategy,
        options_service: OptionsTradeService,
        dataset: HistoricalDataset,
        logger: StructuredLogger,
        initial_capital: float = 500000.0,
        risk_per_trade_pct: float = 2.0,
        lot_size: int = 50
    ):
        """
        Initialize options backtest engine.
        
        Args:
            strategy: Trading strategy
            options_service: Options trade construction service
            dataset: Historical data
            logger: Structured logger
            initial_capital: Starting capital in INR (default: ₹5,00,000)
            risk_per_trade_pct: Risk per trade as % of capital (default: 2%)
            lot_size: NIFTY lot size (default: 50)
        """
        self.strategy = strategy
        self.options_service = options_service
        self.dataset = dataset
        self.logger = logger
        self.module_name = "OptionsBacktest"
        
        # Capital management
        self.initial_capital = initial_capital
        self.current_capital = initial_capital
        self.risk_per_trade_pct = risk_per_trade_pct
        self.lot_size = lot_size
        self.peak_capital = initial_capital
        self.max_drawdown = 0.0
        
        # Equity tracking
        self.equity_curve: List[dict] = []
        
        # Initialize pricing and simulator
        self.pricer = SimplifiedOptionPricer(logger=logger)
        self.simulator = OptionsSpreadSimulator(
            pricer=self.pricer,
            profit_target_pct=0.5,
            stop_loss_pct=2.0,
            logger=logger
        )
        
        # Tracking
        self.signals_generated: List = []
        self.spreads_constructed: List = []
        self.current_candle_index = 0
        self.previous_candle: Optional[HistoricalCandle] = None  # Track previous candle for prev_close
        
        self.logger.info(
            self.module_name,
            f"Initialized: {strategy.__class__.__name__} with {len(dataset.candles)} candles"
        )
        self.logger.info(
            self.module_name,
            f"Capital: ₹{initial_capital:,.0f}, Risk/Trade: {risk_per_trade_pct}%, Lot Size: {lot_size}"
        )
    
    def run(self) -> dict:
        """
        Run the backtest.
        
        Returns:
            Backtest results dictionary
        """
        self.logger.info(
            self.module_name,
            f"Starting backtest: {self.dataset.start_date} to {self.dataset.end_date}"
        )
        
        start_time = datetime.now()
        total_candles = len(self.dataset.candles)
        
        # Process each candle
        for i, candle in enumerate(self.dataset.candles):
            self.current_candle_index = i
            
            # Log progress
            if (i + 1) % 100 == 0 or i == 0:
                self.logger.info(
                    self.module_name,
                    f"Progress: {i+1}/{total_candles} candles processed"
                )
            
            # Process candle
            self._process_candle(candle)
        
        # Close any remaining position
        if self.simulator.get_active_trade():
            last_candle = self.dataset.candles[-1]
            self.simulator.exit_spread(
                exit_time=last_candle.timestamp,
                spot_price=last_candle.close,
                reason="Backtest end"
            )
        
        # Calculate duration
        duration = (datetime.now() - start_time).total_seconds()
        
        self.logger.info(
            self.module_name,
            f"Backtest completed in {duration:.2f}s: "
            f"{total_candles} candles, {len(self.signals_generated)} signals, "
            f"{len(self.simulator.get_completed_trades())} trades"
        )
        
        # Compile results
        return self._compile_results()
    
    def _process_candle(self, candle: HistoricalCandle):
        """
        Process a single candle.
        
        Args:
            candle: Historical candle
        """
        # Update active trade P&L
        if self.simulator.get_active_trade():
            self.simulator.update_active_trade(
                current_time=candle.timestamp,
                spot_price=candle.close
            )
            
            # Check exit conditions
            exit_reason = self.simulator.check_exit_conditions()
            if exit_reason:
                # Track capital before exit
                capital_before = self.current_capital
                
                # Exit the trade
                trade = self.simulator.exit_spread(
                    exit_time=candle.timestamp,
                    spot_price=candle.close,
                    reason=exit_reason
                )
                
                # Update capital with realized P&L
                if trade.realized_pnl is not None:
                    self.current_capital += trade.realized_pnl
                
                # Update peak and drawdown
                if self.current_capital > self.peak_capital:
                    self.peak_capital = self.current_capital
                
                drawdown = (self.peak_capital - self.current_capital) / self.peak_capital * 100
                if drawdown > self.max_drawdown:
                    self.max_drawdown = drawdown
                
                # Record equity point
                self.equity_curve.append({
                    'timestamp': candle.timestamp.isoformat(),
                    'capital': self.current_capital,
                    'trade_pnl': trade.realized_pnl,
                    'drawdown_pct': drawdown
                })
                
                # Log exit with capital update
                holding_days = (trade.exit_time - trade.entry_time).days if trade.exit_time else 0
                self.logger.info(
                    self.module_name,
                    f"🔚 TRADE EXITED #{len(self.simulator.get_completed_trades())}"
                )
                self.logger.info(
                    self.module_name,
                    f"   Time: {candle.timestamp.strftime('%Y-%m-%d %H:%M')}"
                )
                self.logger.info(
                    self.module_name,
                    f"   Reason: {trade.exit_reason}"
                )
                self.logger.info(
                    self.module_name,
                    f"   Holding: {holding_days} days"
                )
                self.logger.info(
                    self.module_name,
                    f"   Quantity: {trade.quantity} lots"
                )
                self.logger.info(
                    self.module_name,
                    f"   Entry: ₹{trade.entry_credit:.2f} per lot @ ₹{trade.entry_spot_price:.2f}"
                )
                self.logger.info(
                    self.module_name,
                    f"   Exit: ₹{trade.exit_debit:.2f} per lot @ ₹{trade.exit_spot_price:.2f}"
                )
                self.logger.info(
                    self.module_name,
                    f"   P&L: ₹{trade.realized_pnl:.2f} ({trade.get_pnl_percent():.1f}%)"
                )
                self.logger.info(
                    self.module_name,
                    f"   Capital: ₹{capital_before:,.0f} → ₹{self.current_capital:,.0f}"
                )
        
        # Generate signal from strategy using proper MarketData object
        # Use actual previous candle close if available
        prev_close = self.previous_candle.close if self.previous_candle else candle.open
        
        market_data = MarketData(
            security_id=candle.security_id,
            timestamp=candle.timestamp,
            ltp=candle.close,
            volume=candle.volume,
            open_price=candle.open,
            high_price=candle.high,
            low_price=candle.low,
            close_price=candle.close,
            prev_close=prev_close  # Use actual previous candle close
        )
        signal = self.strategy.evaluate(market_data)
        
        # Store current candle as previous for next iteration
        self.previous_candle = candle
        
        if signal:
            self.signals_generated.append(signal)
            
            # Process actionable signals
            if signal.is_actionable():
                self._process_signal(signal, candle)
    
    def _process_signal(self, signal, candle: HistoricalCandle):
        """
        Process actionable signal.
        
        Args:
            signal: Trading signal
            candle: Current candle
        """
        # Translate signal to spread instruction
        instruction = self.options_service.process_signal(
            signal,
            spot_price=candle.close,
            current_time=candle.timestamp  # CRITICAL: Use candle timestamp for historical correctness
        )
        
        if instruction is None:
            return
        
        # Handle different instruction types
        if instruction['action'] == 'ENTER':
            self._handle_entry(instruction, candle)
        
        elif instruction['action'] == 'EXIT':
            self._handle_exit(instruction, candle)
        
        elif instruction['action'] == 'EXIT_THEN_ENTER':
            self.logger.info(
                self.module_name,
                f"🔄 REVERSAL TRIGGERED at {candle.timestamp.strftime('%Y-%m-%d %H:%M')}"
            )
            
            # Exit current position first
            if self.simulator.get_active_trade():
                old_trade = self.simulator.get_active_trade()
                old_direction = old_trade.spread.direction.value if old_trade else "UNKNOWN"
                
                self.simulator.exit_spread(
                    exit_time=candle.timestamp,
                    spot_price=candle.close,
                    reason=instruction.get('exit_reason', 'Opposite signal')
                )
                
                self.logger.info(
                    self.module_name,
                    f"   Exited {old_direction} position"
                )
            
            # Immediately construct and enter new position in same candle
            new_direction = instruction.get('new_direction')
            signal = instruction.get('signal')
            
            if new_direction and signal:
                # Re-process signal to construct new spread
                new_instruction = self.options_service.process_signal(
                    signal,
                    spot_price=candle.close,
                    current_time=candle.timestamp
                )
                
                if new_instruction and new_instruction['action'] == 'ENTER':
                    self._handle_entry(new_instruction, candle)
                    self.logger.info(
                        self.module_name,
                        f"   Entered {new_direction.value} position"
                    )
                    self.logger.info(
                        self.module_name,
                        f"✅ REVERSAL COMPLETE"
                    )
                else:
                    self.logger.warning(
                        self.module_name,
                        f"❌ REVERSAL FAILED: Could not enter new position"
                    )
    
    def _calculate_position_size(self, spread: 'OptionsSpread', entry_credit: float) -> int:
        """
        Calculate position size based on capital and risk.
        
        Args:
            spread: Options spread
            entry_credit: Entry credit per lot
            
        Returns:
            Number of lots to trade
        """
        # Calculate max loss per lot
        spread_width = abs(spread.short_leg.strike - spread.long_leg.strike)
        max_loss_per_lot = spread_width - entry_credit
        
        # Calculate risk amount
        risk_amount = self.current_capital * (self.risk_per_trade_pct / 100.0)
        
        # Calculate number of lots
        if max_loss_per_lot > 0:
            lots = int(risk_amount / (max_loss_per_lot * self.lot_size))
        else:
            lots = 1
        
        # Ensure at least 1 lot
        lots = max(1, lots)
        
        # Log sizing decision
        self.logger.info(
            self.module_name,
            f"Position Sizing: Capital=₹{self.current_capital:,.0f}, "
            f"Risk={self.risk_per_trade_pct}% (₹{risk_amount:,.0f}), "
            f"MaxLoss/Lot=₹{max_loss_per_lot * self.lot_size:,.0f}, "
            f"Lots={lots}"
        )
        
        return lots
    
    def _handle_entry(self, instruction: dict, candle: HistoricalCandle):
        """
        Handle spread entry.
        
        Args:
            instruction: Entry instruction
            candle: Current candle
        """
        if not self.simulator.can_enter_trade():
            self.logger.warning(
                self.module_name,
                f"❌ ENTRY BLOCKED: Active trade exists at {candle.timestamp}"
            )
            return
        
        spread = instruction['spread']
        self.spreads_constructed.append(spread)
        
        # Calculate days to expiry with precision
        time_to_expiry_seconds = (spread.short_leg.expiry - candle.timestamp).total_seconds()
        days_to_expiry = time_to_expiry_seconds / 86400.0
        
        # Estimate entry credit to calculate position size
        entry_credit = self.pricer.estimate_entry_credit(
            spread, candle.close, candle.timestamp
        )
        
        # Calculate position size based on capital and risk
        quantity = self._calculate_position_size(spread, entry_credit)
        
        # Enter spread with calculated quantity
        trade = self.simulator.enter_spread(
            spread=spread,
            entry_time=candle.timestamp,
            spot_price=candle.close,
            quantity=quantity
        )
        
        # Record capital before trade
        capital_before = self.current_capital
        
        # DETAILED TRADE LOG
        self.logger.info(
            self.module_name,
            f"✅ TRADE ENTERED #{len(self.spreads_constructed)}"
        )
        self.logger.info(
            self.module_name,
            f"   Time: {candle.timestamp.strftime('%Y-%m-%d %H:%M')}"
        )
        self.logger.info(
            self.module_name,
            f"   Type: {spread.spread_type.value} ({spread.direction.value})"
        )
        self.logger.info(
            self.module_name,
            f"   Strikes: Short {spread.short_leg.strike} / Long {spread.long_leg.strike}"
        )
        self.logger.info(
            self.module_name,
            f"   Expiry: {spread.short_leg.expiry.strftime('%d-%b-%Y')} (DTE: {days_to_expiry})"
        )
        self.logger.info(
            self.module_name,
            f"   Spot: ₹{candle.close:.2f}"
        )
        self.logger.info(
            self.module_name,
            f"   Quantity: {quantity} lots ({quantity * self.lot_size} contracts)"
        )
        self.logger.info(
            self.module_name,
            f"   Entry Credit: ₹{trade.entry_credit:.2f} per lot (₹{trade.entry_credit * quantity:.2f} total)"
        )
        self.logger.info(
            self.module_name,
            f"   Capital: ₹{capital_before:,.0f}"
        )
    
    def _handle_exit(self, instruction: dict, candle: HistoricalCandle):
        """
        Handle spread exit.
        
        Args:
            instruction: Exit instruction
            candle: Current candle
        """
        if not self.simulator.get_active_trade():
            self.logger.warning(
                self.module_name,
                f"❌ EXIT FAILED: No active trade at {candle.timestamp}"
            )
            return
        
        active_trade = self.simulator.get_active_trade()
        capital_before = self.current_capital
        
        # Exit spread
        trade = self.simulator.exit_spread(
            exit_time=candle.timestamp,
            spot_price=candle.close,
            reason=instruction.get('exit_reason', 'Exit signal')
        )
        
        # Update capital with realized P&L
        if trade.realized_pnl is not None:
            self.current_capital += trade.realized_pnl
        
        # Update peak and drawdown
        if self.current_capital > self.peak_capital:
            self.peak_capital = self.current_capital
        
        drawdown = (self.peak_capital - self.current_capital) / self.peak_capital * 100
        if drawdown > self.max_drawdown:
            self.max_drawdown = drawdown
        
        # Record equity point
        self.equity_curve.append({
            'timestamp': candle.timestamp.isoformat(),
            'capital': self.current_capital,
            'trade_pnl': trade.realized_pnl,
            'drawdown_pct': drawdown
        })
        
        # Calculate holding period
        holding_days = (trade.exit_time - trade.entry_time).days if trade.exit_time else 0
        
        # DETAILED EXIT LOG
        self.logger.info(
            self.module_name,
            f"🔚 TRADE EXITED #{len(self.simulator.get_completed_trades())}"
        )
        self.logger.info(
            self.module_name,
            f"   Time: {candle.timestamp.strftime('%Y-%m-%d %H:%M')}"
        )
        self.logger.info(
            self.module_name,
            f"   Reason: {trade.exit_reason}"
        )
        self.logger.info(
            self.module_name,
            f"   Holding: {holding_days} days"
        )
        self.logger.info(
            self.module_name,
            f"   Quantity: {trade.quantity} lots"
        )
        self.logger.info(
            self.module_name,
            f"   Entry: ₹{trade.entry_credit:.2f} per lot @ ₹{trade.entry_spot_price:.2f}"
        )
        self.logger.info(
            self.module_name,
            f"   Exit: ₹{trade.exit_debit:.2f} per lot @ ₹{trade.exit_spot_price:.2f}"
        )
        self.logger.info(
            self.module_name,
            f"   P&L: ₹{trade.realized_pnl:.2f} ({trade.get_pnl_percent():.1f}%)"
        )
        self.logger.info(
            self.module_name,
            f"   Capital: ₹{capital_before:,.0f} → ₹{self.current_capital:,.0f}"
        )
    
    def _compile_results(self) -> dict:
        """
        Compile backtest results.
        
        Returns:
            Results dictionary
        """
        stats = self.simulator.get_statistics()
        completed_trades = self.simulator.get_completed_trades()
        
        # Signal breakdown
        signal_counts = {}
        for signal in self.signals_generated:
            action = signal.action.value
            signal_counts[action] = signal_counts.get(action, 0) + 1
        
        # Extract validation metadata
        validation_metadata = self.dataset.validation_metadata or {}
        
        # Calculate capital metrics
        final_capital = self.current_capital
        total_return = ((final_capital - self.initial_capital) / self.initial_capital) * 100
        
        return {
            "backtest_info": {
                "strategy": self.strategy.__class__.__name__,
                "security": self.dataset.security_id,
                "period": {
                    "start": self.dataset.start_date.isoformat(),
                    "end": self.dataset.end_date.isoformat()
                },
                "total_candles": len(self.dataset.candles),
                "completed_at": datetime.now().isoformat(),
                "timeframe": validation_metadata.get('timeframe', 'unknown'),
                "data_source": validation_metadata.get('data_source', 'unknown'),
                "is_synthetic": validation_metadata.get('is_synthetic', False)
            },
            "capital": {
                "initial_capital": self.initial_capital,
                "final_capital": final_capital,
                "peak_capital": self.peak_capital,
                "total_return_pct": total_return,
                "max_drawdown_pct": self.max_drawdown,
                "risk_per_trade_pct": self.risk_per_trade_pct,
                "lot_size": self.lot_size
            },
            "signals": {
                "total": len(self.signals_generated),
                "by_action": signal_counts
            },
            "spreads": {
                "constructed": len(self.spreads_constructed),
                "traded": len(completed_trades)
            },
            "performance": stats,
            "equity_curve": self.equity_curve,
            "trades": [
                {
                    "trade_number": i + 1,
                    "entry_time": t.entry_time.isoformat(),
                    "entry_credit": t.entry_credit,
                    "entry_spot": t.entry_spot_price,
                    "exit_time": t.exit_time.isoformat() if t.exit_time else None,
                    "exit_debit": t.exit_debit,
                    "exit_spot": t.exit_spot_price,
                    "exit_reason": t.exit_reason,
                    "quantity": t.quantity,
                    "pnl": t.realized_pnl,
                    "pnl_percent": t.get_pnl_percent(),
                    "spread_type": t.spread.spread_type.value,
                    "direction": t.spread.direction.value,
                    "short_strike": t.spread.short_leg.strike,
                    "long_strike": t.spread.long_leg.strike,
                    "expiry": t.spread.short_leg.expiry.isoformat(),
                    "dte_at_entry": (t.spread.short_leg.expiry - t.entry_time).total_seconds() / 86400.0
                }
                for i, t in enumerate(completed_trades)
            ]
        }
    
    def get_signals(self) -> List:
        """Get all generated signals."""
        return self.signals_generated
    
    def get_trades(self) -> List[SimulatedSpreadTrade]:
        """Get all completed trades."""
        return self.simulator.get_completed_trades()
    
    def get_statistics(self) -> dict:
        """Get trading statistics."""
        return self.simulator.get_statistics()


# Made with Bob