"""
Options trade service orchestrator.

Main entry point for options trade construction.
Coordinates signal processing, spread construction, and position management.
"""
from typing import Optional
from datetime import datetime
from src.strategy.signal_types import Signal
from src.options.options_types import SpreadPosition
from src.options.strike_selection import StrikeSelector
from src.options.expiry_selection import ExpirySelector
from src.options.position_state import PositionStateManager
from src.options.spread_constructor import SpreadConstructor
from src.utils.logger import StructuredLogger


class OptionsTradeService:
    """
    Main orchestrator for options trade construction.
    
    Responsibilities:
    - Process directional signals from strategy
    - Construct appropriate options spreads
    - Manage position lifecycle
    - Enforce trading rules and constraints
    - Provide position status and metrics
    """
    
    def __init__(
        self,
        logger: StructuredLogger,
        otm_distance: int = 50,
        hedge_distance: int = 100,
        min_days_to_expiry: int = 2,
        profit_target_pct: float = 0.5,
        stop_loss_pct: float = 2.0
    ):
        """
        Initialize options trade service.
        
        Args:
            logger: Structured logger
            otm_distance: Distance from ATM for short strike (default: 50)
            hedge_distance: Distance between short and long strikes (default: 100)
            min_days_to_expiry: Minimum days before expiry to enter (default: 2)
            profit_target_pct: Profit target as % of credit (default: 50%)
            stop_loss_pct: Stop loss as % of credit (default: 200%)
        """
        self.logger = logger
        self.module_name = "OptionsTradeService"
        
        # Store profit/loss targets for position creation
        self.profit_target_pct = profit_target_pct
        self.stop_loss_pct = stop_loss_pct
        
        # Initialize components
        self.strike_selector = StrikeSelector(
            otm_distance=otm_distance,
            hedge_distance=hedge_distance,
            logger=logger
        )
        
        self.expiry_selector = ExpirySelector(
            logger=logger
        )
        
        self.position_manager = PositionStateManager(
            logger=logger
        )
        
        self.spread_constructor = SpreadConstructor(
            strike_selector=self.strike_selector,
            expiry_selector=self.expiry_selector,
            position_manager=self.position_manager,
            logger=logger
        )
        
        self.logger.info(
            self.module_name,
            f"Options trade service initialized "
            f"(OTM: {otm_distance}, Hedge: {hedge_distance}, "
            f"Min expiry days: {min_days_to_expiry})"
        )
    
    def process_signal(
        self,
        signal: Signal,
        spot_price: float,
        current_time: datetime
    ) -> Optional[dict]:
        """
        Process directional signal and generate trade instruction.
        
        This is the main entry point for signal processing.
        
        Args:
            signal: Directional signal from strategy
            spot_price: Current NIFTY spot price
            current_time: Current simulation/market time (REQUIRED - must be signal.timestamp in backtesting)
            
        Returns:
            Trade instruction dict or None
            
        Trade instruction format:
        {
            "action": "ENTER" | "EXIT" | "EXIT_THEN_ENTER",
            "spread": OptionsSpread (if ENTER),
            "direction": SpreadDirection (if ENTER),
            "spot_price": float,
            "signal": Signal,
            "exit_reason": str (if EXIT)
        }
        """
        self.logger.info(
            self.module_name,
            f"Processing signal: {signal.action.value} @ ₹{signal.current_price:.2f}"
        )
        
        # Delegate to spread constructor - CRITICAL: Pass current_time through
        instruction = self.spread_constructor.process_signal(signal, spot_price, current_time)
        
        if instruction is None:
            self.logger.debug(
                self.module_name,
                "No trade instruction generated"
            )
            return None
        
        self.logger.info(
            self.module_name,
            f"Trade instruction generated: {instruction['action']}"
        )
        
        return instruction
    
    def enter_position(
        self,
        instruction: dict,
        entry_credit: float,
        entry_time: datetime
    ) -> bool:
        """
        Enter new position based on trade instruction.
        
        Args:
            instruction: Trade instruction from process_signal
            entry_credit: Actual credit received from spread entry
            entry_time: Position entry time (REQUIRED - must be candle timestamp in backtesting)
            
        Returns:
            True if position entered successfully
        """
        if instruction["action"] != "ENTER":
            self.logger.error(
                self.module_name,
                f"Invalid instruction action for entry: {instruction['action']}"
            )
            return False
        
        spread = instruction["spread"]
        
        # Update spread with actual credit
        spread.max_profit = entry_credit
        spread.breakeven = spread.short_leg.strike - entry_credit
        
        # Calculate profit target and stop loss
        profit_target = entry_credit * self.profit_target_pct
        stop_loss = entry_credit * self.stop_loss_pct
        
        try:
            # Open position via position manager - CRITICAL: Pass entry_time
            position = self.position_manager.open_position(
                spread=spread,
                entry_time=entry_time,
                entry_credit=entry_credit,
                profit_target=profit_target,
                stop_loss=stop_loss
            )
            
            self.logger.info(
                self.module_name,
                f"Position entered: {spread.spread_type.value} "
                f"(credit: ₹{entry_credit:.2f}, target: ₹{profit_target:.2f}, SL: ₹{stop_loss:.2f})"
            )
            return True
            
        except ValueError as e:
            self.logger.error(
                self.module_name,
                f"Failed to enter position: {str(e)}"
            )
            return False
    
    def exit_position(
        self,
        exit_value: float,
        reason: str,
        exit_time: datetime
    ) -> bool:
        """
        Exit active position.
        
        Args:
            exit_value: Current value of spread (debit to close)
            reason: Reason for exit
            exit_time: Position exit time (REQUIRED - must be candle timestamp in backtesting)
            
        Returns:
            True if position exited successfully
        """
        if not self.position_manager.has_active_position():
            self.logger.warning(
                self.module_name,
                "No active position to exit"
            )
            return False
        
        # CRITICAL: Pass exit_time to close_position
        self.position_manager.close_position(reason=reason, exit_time=exit_time, exit_value=exit_value)
        
        self.logger.info(
            self.module_name,
            f"Position exited: {reason}"
        )
        
        return True
    
    def update_position_pnl(self, current_spread_value: float) -> None:
        """
        Update P&L for active position.
        
        Args:
            current_spread_value: Current market value of spread
        """
        if not self.position_manager.has_active_position():
            return
        
        self.position_manager.update_position_pnl(current_spread_value)
    
    def check_exit_conditions(self) -> Optional[str]:
        """
        Check if active position should be exited.
        
        Returns:
            Exit reason if should exit, None otherwise
        """
        should_exit, reason = self.position_manager.check_exit_conditions()
        return reason if should_exit else None
    
    def should_roll_position(self, current_time: datetime) -> bool:
        """
        Check if active position should be rolled to next expiry.
        
        Args:
            current_time: Current simulation/market time (REQUIRED)
            
        Returns:
            True if position should be rolled
        """
        if not self.position_manager.has_active_position():
            return False
        
        position = self.position_manager.get_active_position()
        if position is None:
            return False
        
        expiry = position.spread.short_leg.expiry
        # CRITICAL: Pass current_time to should_roll_position
        return self.expiry_selector.should_roll_position(expiry, current_time)
    
    def get_position_status(self) -> dict:
        """
        Get current position status and metrics.
        
        Returns:
            Position status dict
        """
        return self.position_manager.get_position_summary()
    
    def get_active_position(self) -> Optional[SpreadPosition]:
        """
        Get active position if exists.
        
        Returns:
            Active SpreadPosition or None
        """
        return self.position_manager.get_active_position()
    
    def has_active_position(self) -> bool:
        """
        Check if there is an active position.
        
        Returns:
            True if active position exists
        """
        return self.position_manager.has_active_position()
    
    def get_position_history(self) -> list:
        """
        Get history of closed positions.
        
        Returns:
            List of closed SpreadPosition objects
        """
        return self.position_manager._position_history
    
    def get_statistics(self) -> dict:
        """
        Get trading statistics.
        
        Returns:
            Statistics dict with metrics
        """
        history = self.position_manager._position_history
        
        if not history:
            return {
                "total_trades": 0,
                "winning_trades": 0,
                "losing_trades": 0,
                "win_rate": 0.0,
                "total_pnl": 0.0,
                "avg_pnl": 0.0,
                "max_profit": 0.0,
                "max_loss": 0.0
            }
        
        total_trades = len(history)
        winning_trades = sum(1 for p in history if p.unrealized_pnl and p.unrealized_pnl > 0)
        losing_trades = sum(1 for p in history if p.unrealized_pnl and p.unrealized_pnl < 0)
        
        total_pnl = sum(p.unrealized_pnl for p in history if p.unrealized_pnl)
        avg_pnl = total_pnl / total_trades if total_trades > 0 else 0.0
        
        profits = [p.unrealized_pnl for p in history if p.unrealized_pnl and p.unrealized_pnl > 0]
        losses = [p.unrealized_pnl for p in history if p.unrealized_pnl and p.unrealized_pnl < 0]
        
        max_profit = max(profits) if profits else 0.0
        max_loss = min(losses) if losses else 0.0
        
        return {
            "total_trades": total_trades,
            "winning_trades": winning_trades,
            "losing_trades": losing_trades,
            "win_rate": (winning_trades / total_trades * 100) if total_trades > 0 else 0.0,
            "total_pnl": total_pnl,
            "avg_pnl": avg_pnl,
            "max_profit": max_profit,
            "max_loss": max_loss
        }


# Made with Bob