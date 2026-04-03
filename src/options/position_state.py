"""
Position state management for options spreads.

Tracks active positions and enforces position discipline rules.
"""
from typing import Optional, Dict
from datetime import datetime
from src.options.options_types import (
    OptionsSpread, SpreadPosition, SpreadType, SpreadDirection
)
from src.utils.logger import StructuredLogger


class PositionStateManager:
    """
    Manages state of options spread positions.
    
    Enforces:
    - One position at a time
    - Position direction tracking
    - Exit-before-entry logic
    - Duplicate prevention
    """
    
    def __init__(self, logger: StructuredLogger):
        """
        Initialize position state manager.
        
        Args:
            logger: Structured logger instance
        """
        self.logger = logger
        self.module_name = "PositionState"
        
        # Active position tracking
        self._active_position: Optional[SpreadPosition] = None
        self._position_history: list[SpreadPosition] = []
        
        # Last entry time for duplicate prevention
        self._last_entry_time: Optional[datetime] = None
        self._last_entry_direction: Optional[SpreadDirection] = None
        
        self.logger.info(
            self.module_name,
            "Position state manager initialized"
        )
    
    def has_active_position(self) -> bool:
        """Check if there is an active position."""
        return self._active_position is not None and self._active_position.is_active
    
    def get_active_position(self) -> Optional[SpreadPosition]:
        """Get current active position."""
        return self._active_position if self.has_active_position() else None
    
    def get_active_direction(self) -> Optional[SpreadDirection]:
        """Get direction of active position."""
        if self.has_active_position():
            return self._active_position.spread.direction
        return None
    
    def can_enter_position(
        self,
        direction: SpreadDirection,
        current_time: datetime,
        min_interval_seconds: int = 60  # Reduced to 1 minute for immediate reversals
    ) -> tuple[bool, Optional[str]]:
        """
        Check if new position can be entered.
        
        Enforces:
        - One position at a time
        - Minimum interval between same-direction entries (reduced for reversals)
        
        Args:
            direction: Desired position direction
            current_time: Current simulation/market time (REQUIRED - must be candle timestamp in backtesting)
            min_interval_seconds: Minimum time between entries (default: 60)
            
        Returns:
            (can_enter, reason) tuple
        """
        # Check if position already exists
        if self.has_active_position():
            active_dir = self.get_active_direction()
            
            # Same direction position exists
            if active_dir == direction:
                return False, f"Position already exists in {direction.value} direction"
            
            # Opposite direction position exists - allow immediate reversal
            # The caller should handle EXIT_THEN_ENTER logic
            return False, f"Must exit {active_dir.value} position before entering {direction.value}"
        
        # Check duplicate prevention (same direction within interval)
        # CRITICAL: Use current_time, not datetime.now()
        # NOTE: Opposite direction entries are NOT blocked by this check
        if (self._last_entry_time is not None and
            self._last_entry_direction == direction):
            
            time_since_last = (current_time - self._last_entry_time).total_seconds()
            
            if time_since_last < min_interval_seconds:
                return False, (
                    f"Too soon since last {direction.value} entry "
                    f"({int(time_since_last)}s < {min_interval_seconds}s)"
                )
        
        return True, None
    
    def must_exit_before_entry(self, new_direction: SpreadDirection) -> bool:
        """
        Check if existing position must be exited before new entry.
        
        Args:
            new_direction: Direction of new position
            
        Returns:
            True if exit required
        """
        if not self.has_active_position():
            return False
        
        active_direction = self.get_active_direction()
        
        # Must exit if directions are opposite
        return active_direction != new_direction
    
    def open_position(
        self,
        spread: OptionsSpread,
        entry_time: datetime,
        entry_credit: float,
        profit_target: Optional[float] = None,
        stop_loss: Optional[float] = None
    ) -> SpreadPosition:
        """
        Open a new spread position.
        
        Args:
            spread: Options spread to open
            entry_time: Position entry time (REQUIRED - must be candle timestamp in backtesting)
            entry_credit: Net credit received
            profit_target: Profit target amount
            stop_loss: Stop loss amount
            
        Returns:
            SpreadPosition instance
        """
        if self.has_active_position():
            raise ValueError("Cannot open position: active position exists")
        
        # Create position - CRITICAL: Use entry_time parameter, not datetime.now()
        position = SpreadPosition(
            spread=spread,
            entry_time=entry_time,
            entry_credit=entry_credit,
            profit_target=profit_target,
            stop_loss=stop_loss,
            is_active=True
        )
        
        # Update state
        self._active_position = position
        self._last_entry_time = entry_time
        self._last_entry_direction = spread.direction
        
        self.logger.info(
            self.module_name,
            f"Position opened: {spread.spread_type.value} "
            f"({spread.direction.value}) @ credit ₹{entry_credit:.2f}"
        )
        
        return position
    
    def close_position(
        self,
        reason: str,
        exit_time: datetime,
        exit_value: Optional[float] = None
    ):
        """
        Close active position.
        
        Args:
            reason: Reason for closing
            exit_time: Position exit time (REQUIRED - must be candle timestamp in backtesting)
            exit_value: Exit value of spread
        """
        if not self.has_active_position():
            self.logger.warning(
                self.module_name,
                f"Cannot close position: no active position (reason: {reason})"
            )
            return
        
        # Calculate final P&L if exit value provided
        if exit_value is not None:
            self._active_position.update_pnl(exit_value)
        
        # Close position - CRITICAL: Pass exit_time, not datetime.now()
        self._active_position.close_position(reason, exit_time)
        
        # Add to history
        self._position_history.append(self._active_position)
        
        pnl_str = f"{self._active_position.unrealized_pnl:.2f}" if self._active_position.unrealized_pnl else "N/A"
        self.logger.info(
            self.module_name,
            f"Position closed: {self._active_position.spread.spread_type.value} "
            f"(reason: {reason}, P&L: ₹{pnl_str})"
        )
        
        # Clear active position
        self._active_position = None
    
    def update_position_pnl(self, current_spread_value: float):
        """
        Update P&L of active position.
        
        Args:
            current_spread_value: Current market value of spread
        """
        if not self.has_active_position():
            return
        
        self._active_position.update_pnl(current_spread_value)
        
        self.logger.debug(
            self.module_name,
            f"Position P&L updated: ₹{self._active_position.unrealized_pnl:.2f}"
        )
    
    def check_exit_conditions(self) -> tuple[bool, Optional[str]]:
        """
        Check if active position should be exited.
        
        Returns:
            (should_exit, reason) tuple
        """
        if not self.has_active_position():
            return False, None
        
        position = self._active_position
        
        # Check profit target
        if position.should_exit_profit_target():
            return True, "Profit target reached"
        
        # Check stop loss
        if position.should_exit_stop_loss():
            return True, "Stop loss hit"
        
        return False, None
    
    def get_position_summary(self) -> Dict:
        """
        Get summary of current position state.
        
        Returns:
            Dictionary with position details
        """
        if not self.has_active_position():
            return {
                "has_position": False,
                "direction": None,
                "spread_type": None,
                "entry_time": None,
                "unrealized_pnl": None
            }
        
        position = self._active_position
        
        return {
            "has_position": True,
            "direction": position.spread.direction.value,
            "spread_type": position.spread.spread_type.value,
            "entry_time": position.entry_time.isoformat(),
            "entry_credit": position.entry_credit,
            "unrealized_pnl": position.unrealized_pnl,
            "short_strike": position.spread.short_leg.strike,
            "long_strike": position.spread.long_leg.strike,
            "expiry": position.spread.short_leg.expiry.isoformat()
        }
    
    def get_statistics(self) -> Dict:
        """
        Get position statistics.
        
        Returns:
            Dictionary with statistics
        """
        return {
            "has_active_position": self.has_active_position(),
            "active_direction": self.get_active_direction().value if self.get_active_direction() else None,
            "total_positions": len(self._position_history) + (1 if self.has_active_position() else 0),
            "closed_positions": len(self._position_history),
            "last_entry_time": self._last_entry_time.isoformat() if self._last_entry_time else None,
            "last_entry_direction": self._last_entry_direction.value if self._last_entry_direction else None
        }


# Made with Bob