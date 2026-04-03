"""
In-memory tick buffer for storing latest market data.
Maintains the most recent tick for each subscribed instrument.
"""
import threading
from typing import Dict, Optional, Any
from datetime import datetime
from dataclasses import dataclass, field


@dataclass
class TickData:
    """Container for tick data."""
    
    symbol: str
    security_id: str
    last_price: Optional[float] = None
    volume: Optional[int] = None
    timestamp: Optional[datetime] = None
    raw_data: Dict[str, Any] = field(default_factory=dict)
    received_at: datetime = field(default_factory=datetime.now)
    
    def update_from_dict(self, data: Dict[str, Any]) -> None:
        """
        Update tick data from dictionary payload.
        
        Args:
            data: Dictionary containing tick data
        """
        self.raw_data = data
        self.received_at = datetime.now()
        
        # Extract common fields (adjust based on actual Dhan feed format)
        if 'LTP' in data:
            self.last_price = float(data['LTP'])
        elif 'last_price' in data:
            self.last_price = float(data['last_price'])
        
        if 'volume' in data:
            self.volume = int(data['volume'])
        elif 'Volume' in data:
            self.volume = int(data['Volume'])
        
        if 'timestamp' in data:
            self.timestamp = data['timestamp']
        elif 'exchange_timestamp' in data:
            self.timestamp = data['exchange_timestamp']


class TickBuffer:
    """
    Thread-safe in-memory buffer for latest tick data.
    Stores one tick per instrument, always keeping the most recent.
    """
    
    def __init__(self):
        """Initialize the tick buffer."""
        self._buffer: Dict[str, TickData] = {}
        self._lock = threading.RLock()
        self._tick_count = 0
    
    def update_tick(self, security_id: str, symbol: str, tick_data: Dict[str, Any]) -> None:
        """
        Update or create tick data for an instrument.
        
        Args:
            security_id: Unique security identifier
            symbol: Trading symbol
            tick_data: Dictionary containing tick information
        """
        with self._lock:
            if security_id not in self._buffer:
                self._buffer[security_id] = TickData(
                    symbol=symbol,
                    security_id=security_id
                )
            
            self._buffer[security_id].update_from_dict(tick_data)
            self._tick_count += 1
    
    def get_tick(self, security_id: str) -> Optional[TickData]:
        """
        Get the latest tick for an instrument.
        
        Args:
            security_id: Unique security identifier
            
        Returns:
            TickData if available, None otherwise
        """
        with self._lock:
            return self._buffer.get(security_id)
    
    def get_all_ticks(self) -> Dict[str, TickData]:
        """
        Get all latest ticks.
        
        Returns:
            Dictionary mapping security_id to TickData
        """
        with self._lock:
            return self._buffer.copy()
    
    def get_tick_count(self) -> int:
        """
        Get total number of ticks received.
        
        Returns:
            Total tick count
        """
        with self._lock:
            return self._tick_count
    
    def get_instrument_count(self) -> int:
        """
        Get number of instruments in buffer.
        
        Returns:
            Number of unique instruments
        """
        with self._lock:
            return len(self._buffer)
    
    def clear(self) -> None:
        """Clear all tick data from buffer."""
        with self._lock:
            self._buffer.clear()
            self._tick_count = 0
    
    def has_tick(self, security_id: str) -> bool:
        """
        Check if buffer has data for an instrument.
        
        Args:
            security_id: Unique security identifier
            
        Returns:
            True if tick data exists, False otherwise
        """
        with self._lock:
            return security_id in self._buffer
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get buffer statistics.
        
        Returns:
            Dictionary containing buffer statistics
        """
        with self._lock:
            return {
                "total_ticks_received": self._tick_count,
                "unique_instruments": len(self._buffer),
                "instruments": list(self._buffer.keys())
            }

# Made with Bob
