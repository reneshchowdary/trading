"""
Virtual position tracker for paper trading.

Tracks simulated positions and P&L without real broker interaction.
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from src.options.options_types import OptionsSpread, SpreadDirection


@dataclass
class VirtualPosition:
    """
    Represents a virtual position in paper trading.
    
    Tracks entry, current value, and P&L for a single spread position.
    """
    position_id: str
    spread: OptionsSpread
    direction: SpreadDirection
    
    # Entry details
    entry_time: datetime
    entry_credit: float  # Credit received when entering
    entry_spot_price: float
    
    # Current state
    current_value: float = 0.0  # Current spread value (debit to close)
    current_spot_price: float = 0.0
    last_update_time: Optional[datetime] = None
    
    # P&L tracking
    unrealized_pnl: float = 0.0
    unrealized_pnl_pct: float = 0.0
    
    # Exit details (when closed)
    exit_time: Optional[datetime] = None
    exit_debit: Optional[float] = None  # Debit paid when exiting
    exit_spot_price: Optional[float] = None
    realized_pnl: Optional[float] = None
    realized_pnl_pct: Optional[float] = None
    
    # Transaction costs
    entry_transaction_cost: float = 0.0
    exit_transaction_cost: float = 0.0
    total_transaction_cost: float = 0.0
    
    # Metadata
    entry_signal_id: Optional[str] = None
    exit_signal_id: Optional[str] = None
    exit_reason: str = ""
    notes: str = ""
    
    def update_current_value(
        self,
        current_value: float,
        current_spot_price: float,
        update_time: datetime
    ):
        """
        Update current spread value and calculate unrealized P&L.
        
        For credit spreads:
        - Entry: receive credit (positive)
        - Current: spread value is debit to close (positive)
        - P&L = entry_credit - current_value - transaction_costs
        
        Args:
            current_value: Current spread value (debit to close)
            current_spot_price: Current underlying spot price
            update_time: Update timestamp
        """
        self.current_value = current_value
        self.current_spot_price = current_spot_price
        self.last_update_time = update_time
        
        # Calculate unrealized P&L
        # P&L = credit received - current debit - entry costs
        self.unrealized_pnl = self.entry_credit - current_value - self.entry_transaction_cost
        
        # Calculate P&L percentage (relative to entry credit)
        if self.entry_credit > 0:
            self.unrealized_pnl_pct = (self.unrealized_pnl / self.entry_credit) * 100
        else:
            self.unrealized_pnl_pct = 0.0
    
    def close_position(
        self,
        exit_debit: float,
        exit_spot_price: float,
        exit_time: datetime,
        exit_transaction_cost: float = 0.0,
        exit_reason: str = "",
        exit_signal_id: Optional[str] = None
    ):
        """
        Close the position and calculate realized P&L.
        
        Args:
            exit_debit: Debit paid to close spread
            exit_spot_price: Spot price at exit
            exit_time: Exit timestamp
            exit_transaction_cost: Transaction cost for exit
            exit_reason: Reason for exit
            exit_signal_id: Signal ID that triggered exit
        """
        self.exit_debit = exit_debit
        self.exit_spot_price = exit_spot_price
        self.exit_time = exit_time
        self.exit_transaction_cost = exit_transaction_cost
        self.exit_reason = exit_reason
        self.exit_signal_id = exit_signal_id
        
        # Calculate total transaction costs
        self.total_transaction_cost = self.entry_transaction_cost + exit_transaction_cost
        
        # Calculate realized P&L
        # P&L = credit received - debit paid - total costs
        self.realized_pnl = self.entry_credit - exit_debit - self.total_transaction_cost
        
        # Calculate realized P&L percentage
        if self.entry_credit > 0:
            self.realized_pnl_pct = (self.realized_pnl / self.entry_credit) * 100
        else:
            self.realized_pnl_pct = 0.0
    
    def is_open(self) -> bool:
        """Check if position is still open."""
        return self.exit_time is None
    
    def is_closed(self) -> bool:
        """Check if position is closed."""
        return self.exit_time is not None
    
    def get_days_held(self, current_time: Optional[datetime] = None) -> float:
        """
        Get number of days position has been held.
        
        Args:
            current_time: Current time (defaults to last update time)
            
        Returns:
            Days held (float)
        """
        if current_time is None:
            current_time = self.last_update_time or self.entry_time
        
        delta = current_time - self.entry_time
        return delta.total_seconds() / 86400.0
    
    def get_days_to_expiry(self, current_time: Optional[datetime] = None) -> float:
        """
        Get days until expiry.
        
        Args:
            current_time: Current time (defaults to last update time)
            
        Returns:
            Days to expiry (float)
        """
        if current_time is None:
            current_time = self.last_update_time or self.entry_time
        
        delta = self.spread.short_leg.expiry - current_time
        return max(0.0, delta.total_seconds() / 86400.0)
    
    def to_dict(self) -> dict:
        """Convert to dictionary for logging/storage."""
        return {
            "position_id": self.position_id,
            "spread_type": self.spread.spread_type.value,
            "direction": self.direction.value,
            "short_strike": self.spread.short_leg.strike,
            "long_strike": self.spread.long_leg.strike,
            "expiry": self.spread.short_leg.expiry.isoformat(),
            "entry_time": self.entry_time.isoformat(),
            "entry_credit": self.entry_credit,
            "entry_spot_price": self.entry_spot_price,
            "current_value": self.current_value,
            "current_spot_price": self.current_spot_price,
            "last_update_time": self.last_update_time.isoformat() if self.last_update_time else None,
            "unrealized_pnl": self.unrealized_pnl,
            "unrealized_pnl_pct": self.unrealized_pnl_pct,
            "exit_time": self.exit_time.isoformat() if self.exit_time else None,
            "exit_debit": self.exit_debit,
            "exit_spot_price": self.exit_spot_price,
            "realized_pnl": self.realized_pnl,
            "realized_pnl_pct": self.realized_pnl_pct,
            "entry_transaction_cost": self.entry_transaction_cost,
            "exit_transaction_cost": self.exit_transaction_cost,
            "total_transaction_cost": self.total_transaction_cost,
            "entry_signal_id": self.entry_signal_id,
            "exit_signal_id": self.exit_signal_id,
            "exit_reason": self.exit_reason,
            "days_held": self.get_days_held(),
            "days_to_expiry": self.get_days_to_expiry(),
            "is_open": self.is_open()
        }

# Made with Bob
