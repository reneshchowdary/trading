"""
Subscription manager for market data instruments.
Handles instrument configuration and subscription state.
"""
from typing import List, Dict, Any, Set
from dataclasses import dataclass
from src.utils.logger import StructuredLogger


@dataclass
class Instrument:
    """Instrument configuration."""
    
    exchange_segment: str
    security_id: str
    symbol: str
    
    def to_dict(self) -> Dict[str, Any]:
        """Convert to dictionary format for API."""
        return {
            "exchange_segment": self.exchange_segment,
            "security_id": self.security_id
        }
    
    def get_key(self) -> str:
        """Get unique key for this instrument."""
        return f"{self.exchange_segment}:{self.security_id}"


class SubscriptionManager:
    """
    Manages instrument subscriptions and state.
    Tracks which instruments are subscribed and provides subscription lists.
    """
    
    def __init__(self, logger: StructuredLogger):
        """
        Initialize the subscription manager.
        
        Args:
            logger: Structured logger instance
        """
        self.logger = logger
        self.module_name = "SubscriptionManager"
        
        self._instruments: Dict[str, Instrument] = {}
        self._subscribed: Set[str] = set()
    
    def add_instruments(self, instruments: List[Instrument]) -> None:
        """
        Add instruments to the manager.
        
        Args:
            instruments: List of Instrument objects
        """
        for inst in instruments:
            key = inst.get_key()
            self._instruments[key] = inst
            self.logger.info(
                self.module_name,
                f"Added instrument: {inst.symbol} ({key})"
            )
        
        self.logger.info(
            self.module_name,
            f"Total instruments configured: {len(self._instruments)}"
        )
    
    def get_instruments_for_subscription(self) -> List[Dict[str, Any]]:
        """
        Get list of instruments formatted for subscription.
        
        Returns:
            List of instrument dictionaries
        """
        return [inst.to_dict() for inst in self._instruments.values()]
    
    def mark_subscribed(self, instrument_keys: List[str]) -> None:
        """
        Mark instruments as subscribed.
        
        Args:
            instrument_keys: List of instrument keys
        """
        for key in instrument_keys:
            self._subscribed.add(key)
            self.logger.debug(self.module_name, f"Marked as subscribed: {key}")
    
    def mark_unsubscribed(self, instrument_keys: List[str]) -> None:
        """
        Mark instruments as unsubscribed.
        
        Args:
            instrument_keys: List of instrument keys
        """
        for key in instrument_keys:
            self._subscribed.discard(key)
            self.logger.debug(self.module_name, f"Marked as unsubscribed: {key}")
    
    def clear_subscriptions(self) -> None:
        """Clear all subscription state."""
        self._subscribed.clear()
        self.logger.info(self.module_name, "Cleared all subscription state")
    
    def get_instrument_by_key(self, key: str) -> Instrument:
        """
        Get instrument by key.
        
        Args:
            key: Instrument key (exchange:security_id)
            
        Returns:
            Instrument object or None
        """
        return self._instruments.get(key)
    
    def get_instrument_by_security_id(self, security_id: str) -> Instrument:
        """
        Get instrument by security ID.
        
        Args:
            security_id: Security ID
            
        Returns:
            Instrument object or None
        """
        for inst in self._instruments.values():
            if inst.security_id == security_id:
                return inst
        return None
    
    def is_subscribed(self, key: str) -> bool:
        """
        Check if instrument is subscribed.
        
        Args:
            key: Instrument key
            
        Returns:
            True if subscribed, False otherwise
        """
        return key in self._subscribed
    
    def get_subscribed_count(self) -> int:
        """
        Get count of subscribed instruments.
        
        Returns:
            Number of subscribed instruments
        """
        return len(self._subscribed)
    
    def get_total_count(self) -> int:
        """
        Get total count of configured instruments.
        
        Returns:
            Total number of instruments
        """
        return len(self._instruments)
    
    def get_statistics(self) -> Dict[str, Any]:
        """
        Get subscription statistics.
        
        Returns:
            Dictionary with statistics
        """
        return {
            "total_instruments": len(self._instruments),
            "subscribed_instruments": len(self._subscribed),
            "unsubscribed_instruments": len(self._instruments) - len(self._subscribed),
            "instruments": [
                {
                    "key": key,
                    "symbol": inst.symbol,
                    "subscribed": key in self._subscribed
                }
                for key, inst in self._instruments.items()
            ]
        }

# Made with Bob
