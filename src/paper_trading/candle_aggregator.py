"""
15-minute candle aggregator for live market data.

Aggregates live ticks into proper OHLC candles for strategy evaluation.
"""
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Optional, Callable, Dict, Any
import threading
from src.utils.logger import StructuredLogger


@dataclass
class Candle:
    """Represents a completed 15-minute OHLC candle."""
    security_id: str
    timestamp: datetime  # Candle start time
    open: float
    high: float
    low: float
    close: float
    volume: int
    tick_count: int = 0
    
    def to_dict(self) -> dict:
        """Convert to dictionary."""
        return {
            "security_id": self.security_id,
            "timestamp": self.timestamp.isoformat(),
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "volume": self.volume,
            "tick_count": self.tick_count
        }


@dataclass
class PartialCandle:
    """Represents a candle being built from ticks."""
    security_id: str
    start_time: datetime
    end_time: datetime
    open: Optional[float] = None
    high: Optional[float] = None
    low: Optional[float] = None
    close: Optional[float] = None
    volume: int = 0
    tick_count: int = 0
    first_tick_time: Optional[datetime] = None
    last_tick_time: Optional[datetime] = None
    
    def update_with_tick(self, price: float, volume: int, tick_time: datetime):
        """
        Update partial candle with new tick.
        
        Args:
            price: Tick price
            volume: Tick volume
            tick_time: Tick timestamp
        """
        # Set open on first tick
        if self.open is None:
            self.open = price
            self.first_tick_time = tick_time
        
        # Update high
        if self.high is None or price > self.high:
            self.high = price
        
        # Update low
        if self.low is None or price < self.low:
            self.low = price
        
        # Always update close with latest price
        self.close = price
        self.last_tick_time = tick_time
        
        # Accumulate volume
        self.volume += volume
        self.tick_count += 1
    
    def is_complete(self, current_time: datetime) -> bool:
        """
        Check if candle period has ended.
        
        Args:
            current_time: Current time
            
        Returns:
            True if candle period has ended
        """
        return current_time >= self.end_time
    
    def to_candle(self) -> Optional[Candle]:
        """
        Convert to completed candle.
        
        Returns:
            Candle if valid, None otherwise
        """
        if self.open is None or self.close is None:
            return None
        
        return Candle(
            security_id=self.security_id,
            timestamp=self.start_time,
            open=self.open,
            high=self.high if self.high is not None else self.open,
            low=self.low if self.low is not None else self.open,
            close=self.close,
            volume=self.volume,
            tick_count=self.tick_count
        )


class CandleAggregator:
    """
    Aggregates live ticks into 15-minute OHLC candles.
    
    Responsibilities:
    - Maintain current partial candle
    - Detect candle completion
    - Emit completed candles
    - Handle market hours boundaries
    """
    
    CANDLE_INTERVAL_MINUTES = 15
    
    def __init__(
        self,
        security_id: str,
        logger: StructuredLogger,
        on_candle_complete: Optional[Callable[[Candle], None]] = None
    ):
        """
        Initialize candle aggregator.
        
        Args:
            security_id: Security to aggregate
            logger: Structured logger
            on_candle_complete: Callback for completed candles
        """
        self.security_id = security_id
        self.logger = logger
        self.module_name = "CandleAggregator"
        self.on_candle_complete = on_candle_complete
        
        # State
        self.current_candle: Optional[PartialCandle] = None
        self.last_completed_candle: Optional[Candle] = None
        self.completed_candles: list[Candle] = []
        
        # Thread safety
        self._lock = threading.RLock()
        
        self.logger.info(
            self.module_name,
            f"Candle aggregator initialized for {security_id} "
            f"(interval: {self.CANDLE_INTERVAL_MINUTES} minutes)"
        )
    
    def process_tick(
        self,
        price: float,
        volume: int,
        tick_time: datetime
    ):
        """
        Process incoming tick and update candle.
        
        Args:
            price: Tick price
            volume: Tick volume
            tick_time: Tick timestamp
        """
        with self._lock:
            # Get candle period for this tick
            candle_start = self._get_candle_start_time(tick_time)
            candle_end = candle_start + timedelta(minutes=self.CANDLE_INTERVAL_MINUTES)
            
            # Check if we need to complete current candle
            if self.current_candle is not None:
                if tick_time >= self.current_candle.end_time:
                    # Complete current candle
                    self._complete_current_candle(tick_time)
            
            # Create new candle if needed
            if self.current_candle is None or self.current_candle.start_time != candle_start:
                self.current_candle = PartialCandle(
                    security_id=self.security_id,
                    start_time=candle_start,
                    end_time=candle_end
                )
                self.logger.debug(
                    self.module_name,
                    f"Started new candle: {candle_start.strftime('%Y-%m-%d %H:%M')} - "
                    f"{candle_end.strftime('%H:%M')}"
                )
            
            # Update current candle with tick
            self.current_candle.update_with_tick(price, volume, tick_time)
            
            self.logger.debug(
                self.module_name,
                f"Tick processed: {self.security_id} @ ₹{price:.2f} "
                f"(candle: {self.current_candle.start_time.strftime('%H:%M')}, "
                f"ticks: {self.current_candle.tick_count})"
            )
    
    def _get_candle_start_time(self, tick_time: datetime) -> datetime:
        """
        Get candle start time for a given tick time.
        
        Aligns to 15-minute boundaries (09:15, 09:30, 09:45, etc.)
        
        Args:
            tick_time: Tick timestamp
            
        Returns:
            Candle start time
        """
        # Round down to nearest 15-minute boundary
        minutes = (tick_time.minute // self.CANDLE_INTERVAL_MINUTES) * self.CANDLE_INTERVAL_MINUTES
        return tick_time.replace(minute=minutes, second=0, microsecond=0)
    
    def _complete_current_candle(self, current_time: datetime):
        """
        Complete current candle and emit it.
        
        Args:
            current_time: Current time
        """
        if self.current_candle is None:
            return
        
        # Convert to completed candle
        candle = self.current_candle.to_candle()
        
        if candle is None:
            self.logger.warning(
                self.module_name,
                f"Cannot complete candle: no data (period: "
                f"{self.current_candle.start_time.strftime('%H:%M')})"
            )
            self.current_candle = None
            return
        
        # Store completed candle
        self.last_completed_candle = candle
        self.completed_candles.append(candle)
        
        self.logger.info(
            self.module_name,
            f"✅ Candle completed: {candle.timestamp.strftime('%Y-%m-%d %H:%M')} | "
            f"O:{candle.open:.2f} H:{candle.high:.2f} L:{candle.low:.2f} C:{candle.close:.2f} | "
            f"V:{candle.volume} | Ticks:{candle.tick_count}"
        )
        
        # Emit callback
        if self.on_candle_complete:
            try:
                self.on_candle_complete(candle)
            except Exception as e:
                self.logger.error(
                    self.module_name,
                    f"Error in candle completion callback: {e}"
                )
        
        # Clear current candle
        self.current_candle = None
    
    def force_complete_current_candle(self, current_time: datetime) -> Optional[Candle]:
        """
        Force completion of current candle (e.g., at market close).
        
        Args:
            current_time: Current time
            
        Returns:
            Completed candle or None
        """
        with self._lock:
            if self.current_candle is None:
                return None
            
            self.logger.info(
                self.module_name,
                f"Force completing candle: {self.current_candle.start_time.strftime('%H:%M')}"
            )
            
            self._complete_current_candle(current_time)
            return self.last_completed_candle
    
    def get_current_candle_info(self) -> Optional[Dict[str, Any]]:
        """
        Get information about current partial candle.
        
        Returns:
            Dictionary with candle info or None
        """
        with self._lock:
            if self.current_candle is None:
                return None
            
            return {
                "start_time": self.current_candle.start_time.isoformat(),
                "end_time": self.current_candle.end_time.isoformat(),
                "open": self.current_candle.open,
                "high": self.current_candle.high,
                "low": self.current_candle.low,
                "close": self.current_candle.close,
                "volume": self.current_candle.volume,
                "tick_count": self.current_candle.tick_count,
                "is_complete": self.current_candle.is_complete(datetime.now())
            }
    
    def get_last_completed_candle(self) -> Optional[Candle]:
        """Get last completed candle."""
        with self._lock:
            return self.last_completed_candle
    
    def get_completed_candles(self) -> list[Candle]:
        """Get all completed candles."""
        with self._lock:
            return self.completed_candles.copy()
    
    def get_statistics(self) -> Dict[str, Any]:
        """Get aggregator statistics."""
        with self._lock:
            return {
                "security_id": self.security_id,
                "total_completed_candles": len(self.completed_candles),
                "has_current_candle": self.current_candle is not None,
                "current_candle_ticks": self.current_candle.tick_count if self.current_candle else 0,
                "last_completed_time": self.last_completed_candle.timestamp.isoformat() if self.last_completed_candle else None
            }

# Made with Bob
