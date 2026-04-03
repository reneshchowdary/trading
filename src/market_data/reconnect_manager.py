"""
Reconnection manager with exponential backoff.
Handles automatic reconnection logic for market data feed.
"""
import time
import threading
from typing import Callable, Optional
from src.utils.logger import StructuredLogger


class ReconnectManager:
    """
    Manages automatic reconnection with exponential backoff.
    Prevents tight reconnect loops and provides controlled retry logic.
    """
    
    def __init__(
        self,
        logger: StructuredLogger,
        reconnect_callback: Callable[[], bool],
        initial_delay: float = 2.0,
        max_delay: float = 60.0,
        backoff_multiplier: float = 2.0,
        max_attempts: Optional[int] = None
    ):
        """
        Initialize the reconnect manager.
        
        Args:
            logger: Structured logger instance
            reconnect_callback: Function to call for reconnection (returns True on success)
            initial_delay: Initial delay in seconds before first reconnect
            max_delay: Maximum delay between reconnect attempts
            backoff_multiplier: Multiplier for exponential backoff
            max_attempts: Maximum reconnect attempts (None for unlimited)
        """
        self.logger = logger
        self.module_name = "ReconnectManager"
        self.reconnect_callback = reconnect_callback
        
        self.initial_delay = initial_delay
        self.max_delay = max_delay
        self.backoff_multiplier = backoff_multiplier
        self.max_attempts = max_attempts
        
        self._current_delay = initial_delay
        self._attempt_count = 0
        self._reconnecting = False
        self._stop_event = threading.Event()
        self._reconnect_thread: Optional[threading.Thread] = None
    
    def start_reconnect(self) -> None:
        """
        Start the reconnection process in a background thread.
        Does nothing if already reconnecting.
        """
        if self._reconnecting:
            self.logger.warning(
                self.module_name,
                "Reconnection already in progress"
            )
            return
        
        self.logger.info(self.module_name, "Starting reconnection process")
        self._reconnecting = True
        self._stop_event.clear()
        self._attempt_count = 0
        self._current_delay = self.initial_delay
        
        self._reconnect_thread = threading.Thread(
            target=self._reconnect_loop,
            daemon=True
        )
        self._reconnect_thread.start()
    
    def stop_reconnect(self) -> None:
        """Stop the reconnection process."""
        if not self._reconnecting:
            return
        
        self.logger.info(self.module_name, "Stopping reconnection process")
        self._stop_event.set()
        self._reconnecting = False
        
        if self._reconnect_thread and self._reconnect_thread.is_alive():
            self._reconnect_thread.join(timeout=5)
    
    def _reconnect_loop(self) -> None:
        """
        Main reconnection loop with exponential backoff.
        Runs in a separate thread.
        """
        self.logger.info(self.module_name, "Reconnection loop started")
        
        while self._reconnecting and not self._stop_event.is_set():
            # Check if max attempts reached
            if self.max_attempts and self._attempt_count >= self.max_attempts:
                self.logger.error(
                    self.module_name,
                    f"Maximum reconnect attempts ({self.max_attempts}) reached"
                )
                self._reconnecting = False
                break
            
            self._attempt_count += 1
            
            self.logger.info(
                self.module_name,
                f"Reconnect attempt #{self._attempt_count} "
                f"(delay: {self._current_delay:.1f}s)"
            )
            
            # Wait before attempting reconnect
            if self._stop_event.wait(timeout=self._current_delay):
                # Stop event was set
                break
            
            # Attempt reconnection
            try:
                success = self.reconnect_callback()
                
                if success:
                    self.logger.info(
                        self.module_name,
                        f"Reconnection successful after {self._attempt_count} attempts"
                    )
                    self._reconnecting = False
                    self._reset_backoff()
                    break
                else:
                    self.logger.warning(
                        self.module_name,
                        f"Reconnect attempt #{self._attempt_count} failed"
                    )
                    self._increase_backoff()
                    
            except Exception as e:
                self.logger.error(
                    self.module_name,
                    f"Error during reconnect attempt #{self._attempt_count}",
                    e
                )
                self._increase_backoff()
        
        self.logger.info(self.module_name, "Reconnection loop ended")
        self._reconnecting = False
    
    def _increase_backoff(self) -> None:
        """Increase the backoff delay using exponential backoff."""
        self._current_delay = min(
            self._current_delay * self.backoff_multiplier,
            self.max_delay
        )
        self.logger.debug(
            self.module_name,
            f"Backoff delay increased to {self._current_delay:.1f}s"
        )
    
    def _reset_backoff(self) -> None:
        """Reset backoff delay to initial value."""
        self._current_delay = self.initial_delay
        self._attempt_count = 0
        self.logger.debug(
            self.module_name,
            f"Backoff delay reset to {self._current_delay:.1f}s"
        )
    
    def is_reconnecting(self) -> bool:
        """
        Check if currently reconnecting.
        
        Returns:
            True if reconnection is in progress, False otherwise
        """
        return self._reconnecting
    
    def get_attempt_count(self) -> int:
        """
        Get current reconnect attempt count.
        
        Returns:
            Number of reconnect attempts made
        """
        return self._attempt_count
    
    def get_current_delay(self) -> float:
        """
        Get current backoff delay.
        
        Returns:
            Current delay in seconds
        """
        return self._current_delay
    
    def get_statistics(self) -> dict:
        """
        Get reconnection statistics.
        
        Returns:
            Dictionary with reconnection statistics
        """
        return {
            "is_reconnecting": self._reconnecting,
            "attempt_count": self._attempt_count,
            "current_delay": self._current_delay,
            "max_attempts": self.max_attempts,
            "initial_delay": self.initial_delay,
            "max_delay": self.max_delay
        }

# Made with Bob
