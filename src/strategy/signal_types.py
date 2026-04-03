"""
Signal type definitions for the strategy layer.

Defines structured signal types, actions, and metadata.
"""
from enum import Enum
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, Dict, Any


class SignalAction(Enum):
    """
    Signal action types - Directional signals, not execution actions.
    
    BULLISH: Bullish market view (options layer translates to bull put spread)
    BEARISH: Bearish market view (options layer translates to bear call spread)
    EXIT: Close current position
    NO_ACTION: No signal generated
    """
    BULLISH = "BULLISH"
    BEARISH = "BEARISH"
    EXIT = "EXIT"
    NO_ACTION = "NO_ACTION"
    
    # Legacy aliases for backward compatibility (deprecated)
    BUY = "BULLISH"
    SELL = "BEARISH"
    HOLD = "NO_ACTION"


class SignalStrength(Enum):
    """Signal strength/confidence levels."""
    STRONG = "STRONG"
    MODERATE = "MODERATE"
    WEAK = "WEAK"


class SignalReason(Enum):
    """Reason codes for signal generation."""
    # Entry reasons
    PRICE_BREAKOUT = "PRICE_BREAKOUT"
    PRICE_BREAKDOWN = "PRICE_BREAKDOWN"
    MOVING_AVERAGE_CROSS = "MOVING_AVERAGE_CROSS"
    SUPPORT_BOUNCE = "SUPPORT_BOUNCE"
    RESISTANCE_BREAK = "RESISTANCE_BREAK"
    VOLUME_SPIKE = "VOLUME_SPIKE"
    MOMENTUM_SHIFT = "MOMENTUM_SHIFT"
    
    # Exit reasons
    TARGET_REACHED = "TARGET_REACHED"
    STOP_LOSS_HIT = "STOP_LOSS_HIT"
    TRAILING_STOP = "TRAILING_STOP"
    TIME_EXIT = "TIME_EXIT"
    REVERSAL_SIGNAL = "REVERSAL_SIGNAL"
    
    # Hold/No action reasons
    INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
    NO_SETUP = "NO_SETUP"
    MARKET_CLOSED = "MARKET_CLOSED"
    POSITION_LIMIT = "POSITION_LIMIT"
    DUPLICATE_SIGNAL = "DUPLICATE_SIGNAL"
    WAITING_CONFIRMATION = "WAITING_CONFIRMATION"


@dataclass
class Signal:
    """
    Structured trading signal.
    
    Represents a strategy decision with full context and metadata.
    """
    
    # Core signal attributes
    security_id: str
    action: SignalAction
    strategy_name: str
    timestamp: datetime
    
    # Signal metadata
    strength: SignalStrength
    reason: SignalReason
    confidence: float  # 0.0 to 1.0
    
    # Price context
    current_price: float
    target_price: Optional[float] = None
    stop_loss: Optional[float] = None
    
    # Quantity suggestion
    suggested_quantity: Optional[int] = None
    
    # Strategy-specific data
    indicators: Dict[str, Any] = field(default_factory=dict)
    conditions: Dict[str, bool] = field(default_factory=dict)
    
    # Signal lifecycle
    signal_id: Optional[str] = None
    parent_signal_id: Optional[str] = None  # For exit signals
    
    # Additional context
    notes: Optional[str] = None
    
    def __post_init__(self):
        """Generate signal ID if not provided."""
        if self.signal_id is None:
            self.signal_id = f"{self.strategy_name}_{self.security_id}_{self.timestamp.strftime('%Y%m%d_%H%M%S')}"
    
    def is_entry_signal(self) -> bool:
        """Check if this is an entry signal."""
        return self.action in [SignalAction.BULLISH, SignalAction.BEARISH]
    
    def is_exit_signal(self) -> bool:
        """Check if this is an exit signal."""
        return self.action == SignalAction.EXIT
    
    def is_actionable(self) -> bool:
        """Check if this signal requires action."""
        return self.action != SignalAction.NO_ACTION
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert signal to dictionary for logging/storage."""
        return {
            "signal_id": self.signal_id,
            "security_id": self.security_id,
            "action": self.action.value,
            "strategy_name": self.strategy_name,
            "timestamp": self.timestamp.isoformat(),
            "strength": self.strength.value,
            "reason": self.reason.value,
            "confidence": self.confidence,
            "current_price": self.current_price,
            "target_price": self.target_price,
            "stop_loss": self.stop_loss,
            "suggested_quantity": self.suggested_quantity,
            "indicators": self.indicators,
            "conditions": self.conditions,
            "parent_signal_id": self.parent_signal_id,
            "notes": self.notes
        }


@dataclass
class SignalState:
    """
    Tracks the state of signals for a security.
    
    Used for duplicate suppression and signal lifecycle management.
    """
    
    security_id: str
    last_signal: Optional[Signal] = None
    last_signal_time: Optional[datetime] = None
    last_action: Optional[SignalAction] = None
    active_position: bool = False
    entry_signal_id: Optional[str] = None
    
    def update(self, signal: Signal):
        """Update state with new signal."""
        self.last_signal = signal
        self.last_signal_time = signal.timestamp
        self.last_action = signal.action
        
        # Track position state
        if signal.is_entry_signal():
            self.active_position = True
            self.entry_signal_id = signal.signal_id
        elif signal.is_exit_signal():
            self.active_position = False
            self.entry_signal_id = None
    
    def should_suppress_duplicate(self, new_signal: Signal, min_interval_seconds: int = 60) -> bool:
        """
        Check if new signal should be suppressed as duplicate.
        
        Args:
            new_signal: New signal to evaluate
            min_interval_seconds: Minimum time between identical signals
            
        Returns:
            True if signal should be suppressed
        """
        if self.last_signal is None:
            return False
        
        # Same action within minimum interval
        if (self.last_action == new_signal.action and 
            self.last_signal_time is not None):
            time_diff = (new_signal.timestamp - self.last_signal_time).total_seconds()
            if time_diff < min_interval_seconds:
                return True
        
        # Entry signal when position already active
        if new_signal.is_entry_signal() and self.active_position:
            return True
        
        # Exit signal when no position
        if new_signal.is_exit_signal() and not self.active_position:
            return True
        
        return False

# Made with Bob
