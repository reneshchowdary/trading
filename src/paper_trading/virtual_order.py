"""
Virtual order types for paper trading.

Represents simulated orders without real broker interaction.
"""
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Optional
from src.options.options_types import OptionsSpread


class VirtualOrderStatus(Enum):
    """Status of virtual order."""
    PENDING = "PENDING"      # Order created, not yet filled
    FILLED = "FILLED"        # Order filled successfully
    REJECTED = "REJECTED"    # Order rejected
    CANCELLED = "CANCELLED"  # Order cancelled


class VirtualOrderType(Enum):
    """Type of virtual order."""
    ENTER_SPREAD = "ENTER_SPREAD"  # Enter new spread position
    EXIT_SPREAD = "EXIT_SPREAD"    # Exit existing spread position


@dataclass
class VirtualOrder:
    """
    Represents a virtual order in paper trading.
    
    Simulates order lifecycle without real broker interaction.
    """
    order_id: str
    order_type: VirtualOrderType
    spread: OptionsSpread
    spot_price: float
    created_at: datetime
    status: VirtualOrderStatus = VirtualOrderStatus.PENDING
    filled_at: Optional[datetime] = None
    filled_price: Optional[float] = None  # Credit received (for entry) or debit paid (for exit)
    rejection_reason: Optional[str] = None
    
    # Transaction costs
    transaction_cost: float = 0.0
    slippage: float = 0.0
    
    # Metadata
    signal_id: Optional[str] = None
    notes: str = ""
    
    def fill(
        self,
        filled_price: float,
        filled_at: datetime,
        transaction_cost: float = 0.0,
        slippage: float = 0.0
    ):
        """
        Mark order as filled.
        
        Args:
            filled_price: Actual fill price (credit for entry, debit for exit)
            filled_at: Fill timestamp
            transaction_cost: Transaction cost applied
            slippage: Slippage applied
        """
        self.status = VirtualOrderStatus.FILLED
        self.filled_at = filled_at
        self.filled_price = filled_price
        self.transaction_cost = transaction_cost
        self.slippage = slippage
    
    def reject(self, reason: str):
        """
        Mark order as rejected.
        
        Args:
            reason: Rejection reason
        """
        self.status = VirtualOrderStatus.REJECTED
        self.rejection_reason = reason
    
    def cancel(self):
        """Mark order as cancelled."""
        self.status = VirtualOrderStatus.CANCELLED
    
    def is_filled(self) -> bool:
        """Check if order is filled."""
        return self.status == VirtualOrderStatus.FILLED
    
    def is_pending(self) -> bool:
        """Check if order is pending."""
        return self.status == VirtualOrderStatus.PENDING
    
    def to_dict(self) -> dict:
        """Convert to dictionary for logging/storage."""
        return {
            "order_id": self.order_id,
            "order_type": self.order_type.value,
            "status": self.status.value,
            "spread_type": self.spread.spread_type.value,
            "direction": self.spread.direction.value,
            "short_strike": self.spread.short_leg.strike,
            "long_strike": self.spread.long_leg.strike,
            "expiry": self.spread.short_leg.expiry.isoformat(),
            "spot_price": self.spot_price,
            "created_at": self.created_at.isoformat(),
            "filled_at": self.filled_at.isoformat() if self.filled_at else None,
            "filled_price": self.filled_price,
            "transaction_cost": self.transaction_cost,
            "slippage": self.slippage,
            "rejection_reason": self.rejection_reason,
            "signal_id": self.signal_id,
            "notes": self.notes
        }

# Made with Bob
