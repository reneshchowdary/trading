"""
Signal state management and duplicate suppression.

Tracks signal history and prevents duplicate or noisy signals.
"""
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from src.strategy.signal_types import Signal, SignalState, SignalAction
from src.utils.logger import StructuredLogger


class SignalManager:
    """
    Manages signal state and lifecycle.
    
    Responsibilities:
    - Track signal history per security
    - Suppress duplicate signals
    - Maintain signal state (position tracking)
    - Provide signal history
    """
    
    def __init__(
        self,
        logger: StructuredLogger,
        min_signal_interval: int = 60,
        max_history: int = 1000
    ):
        """
        Initialize signal manager.
        
        Args:
            logger: Structured logger instance
            min_signal_interval: Minimum seconds between identical signals
            max_history: Maximum signals to keep in history
        """
        self.logger = logger
        self.module_name = "SignalManager"
        self.min_signal_interval = min_signal_interval
        self.max_history = max_history
        
        # Signal state per security
        self._signal_states: Dict[str, SignalState] = {}
        
        # Signal history
        self._signal_history: List[Signal] = []
        
        # Statistics
        self._signals_generated = 0
        self._signals_suppressed = 0
        
        self.logger.info(
            self.module_name,
            f"SignalManager initialized (min_interval={min_signal_interval}s)"
        )
    
    def process_signal(self, signal: Signal) -> tuple[bool, Optional[str]]:
        """
        Process a signal and determine if it should be emitted.
        
        Args:
            signal: Signal to process
            
        Returns:
            (should_emit, reason) tuple
        """
        security_id = signal.security_id
        
        # Get or create signal state for this security
        if security_id not in self._signal_states:
            self._signal_states[security_id] = SignalState(security_id=security_id)
        
        state = self._signal_states[security_id]
        
        # Check for duplicate suppression
        if state.should_suppress_duplicate(signal, self.min_signal_interval):
            self._signals_suppressed += 1
            
            reason = self._get_suppression_reason(signal, state)
            
            self.logger.debug(
                self.module_name,
                f"Signal suppressed for {security_id}: {reason}"
            )
            
            return False, reason
        
        # Signal should be emitted
        self._signals_generated += 1
        
        # Update state
        state.update(signal)
        
        # Add to history
        self._add_to_history(signal)
        
        self.logger.info(
            self.module_name,
            f"Signal emitted: {signal.action.value} {security_id} "
            f"(reason: {signal.reason.value}, confidence: {signal.confidence:.2f})"
        )
        
        return True, None
    
    def _get_suppression_reason(self, signal: Signal, state: SignalState) -> str:
        """Get human-readable reason for signal suppression."""
        if signal.is_entry_signal() and state.active_position:
            return f"Position already active (entry signal: {state.entry_signal_id})"
        
        if signal.is_exit_signal() and not state.active_position:
            return "No active position to exit"
        
        if state.last_action == signal.action and state.last_signal_time:
            time_diff = (signal.timestamp - state.last_signal_time).total_seconds()
            return f"Duplicate {signal.action.value} signal within {time_diff:.0f}s"
        
        return "Duplicate signal"
    
    def _add_to_history(self, signal: Signal):
        """Add signal to history and maintain size limit."""
        self._signal_history.append(signal)
        
        # Trim history if needed
        if len(self._signal_history) > self.max_history:
            self._signal_history = self._signal_history[-self.max_history:]
    
    def get_signal_state(self, security_id: str) -> Optional[SignalState]:
        """Get current signal state for a security."""
        return self._signal_states.get(security_id)
    
    def has_active_position(self, security_id: str) -> bool:
        """Check if there's an active position for a security."""
        state = self._signal_states.get(security_id)
        return state.active_position if state else False
    
    def get_last_signal(self, security_id: str) -> Optional[Signal]:
        """Get last signal for a security."""
        state = self._signal_states.get(security_id)
        return state.last_signal if state else None
    
    def get_signal_history(
        self,
        security_id: Optional[str] = None,
        limit: Optional[int] = None,
        since: Optional[datetime] = None
    ) -> List[Signal]:
        """
        Get signal history with optional filters.
        
        Args:
            security_id: Filter by security (optional)
            limit: Maximum number of signals to return
            since: Only return signals after this time
            
        Returns:
            List of signals matching filters
        """
        signals = self._signal_history
        
        # Filter by security
        if security_id:
            signals = [s for s in signals if s.security_id == security_id]
        
        # Filter by time
        if since:
            signals = [s for s in signals if s.timestamp >= since]
        
        # Apply limit
        if limit:
            signals = signals[-limit:]
        
        return signals
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get signal manager statistics."""
        active_positions = sum(
            1 for state in self._signal_states.values()
            if state.active_position
        )
        
        return {
            "signals_generated": self._signals_generated,
            "signals_suppressed": self._signals_suppressed,
            "suppression_rate": (
                self._signals_suppressed / (self._signals_generated + self._signals_suppressed)
                if (self._signals_generated + self._signals_suppressed) > 0
                else 0.0
            ),
            "active_positions": active_positions,
            "tracked_securities": len(self._signal_states),
            "history_size": len(self._signal_history)
        }
    
    def clear_state(self, security_id: Optional[str] = None):
        """
        Clear signal state.
        
        Args:
            security_id: Clear state for specific security, or all if None
        """
        if security_id:
            if security_id in self._signal_states:
                del self._signal_states[security_id]
                self.logger.info(
                    self.module_name,
                    f"Cleared state for {security_id}"
                )
        else:
            self._signal_states.clear()
            self.logger.info(
                self.module_name,
                "Cleared all signal states"
            )
    
    def reset_statistics(self):
        """Reset statistics counters."""
        self._signals_generated = 0
        self._signals_suppressed = 0
        self.logger.info(self.module_name, "Statistics reset")

# Made with Bob
