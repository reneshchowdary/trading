"""
WebSocket client for Dhan market data feed.
Handles connection, message parsing, and event callbacks.
"""
import json
from typing import Optional, Callable, Dict, Any, List
from dhanhq.marketfeed import MarketFeed
from dhanhq import DhanContext
from src.utils.logger import StructuredLogger


class MarketDataError(Exception):
    """Custom exception for market data errors."""
    pass


class DhanWebSocketClient:
    """
    WebSocket client for Dhan live market data feed.
    Manages connection lifecycle and message handling.
    """
    
    def __init__(
        self,
        client_id: str,
        access_token: str,
        logger: StructuredLogger,
        on_tick_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
        on_connect_callback: Optional[Callable[[], None]] = None,
        on_disconnect_callback: Optional[Callable[[str], None]] = None
    ):
        """
        Initialize the WebSocket client.
        
        Args:
            client_id: Dhan client ID
            access_token: Dhan access token
            logger: Structured logger instance
            on_tick_callback: Callback for tick data
            on_connect_callback: Callback for connection events
            on_disconnect_callback: Callback for disconnection events
        """
        self.client_id = client_id
        self.access_token = access_token
        self.logger = logger
        self.module_name = "WebSocketClient"
        
        self.on_tick = on_tick_callback
        self.on_connect = on_connect_callback
        self.on_disconnect = on_disconnect_callback
        
        self.feed: Optional[MarketFeed] = None
        self._connected = False
        self._subscribed_instruments: List[str] = []
        self._instruments: List[Dict[str, Any]] = []
    
    def connect(self, instruments: List[Dict[str, Any]]) -> None:
        """
        Establish WebSocket connection to Dhan market feed.
        
        Args:
            instruments: List of instruments to subscribe to
        
        Raises:
            MarketDataError: If connection fails
        """
        try:
            self.logger.info(self.module_name, "Connecting to Dhan market feed")
            
            # Store instruments for subscription
            self._instruments = instruments
            
            # Create Dhan context
            dhan_context = DhanContext(self.client_id, self.access_token)
            
            # Convert dictionaries to tuples for Dhan API
            # Dhan API expects: [(exchange_segment, security_id), ...]
            instrument_tuples = [
                (inst['exchange_segment'], inst['security_id'])
                for inst in instruments
            ]
            
            # Initialize Dhan market feed with context and instruments
            self.feed = MarketFeed(
                dhan_context,
                instrument_tuples,
                version='v2'  # Use v2 for better compatibility
            )
            
            self.logger.info(self.module_name, "Market feed client initialized")
            
        except Exception as e:
            self.logger.error(self.module_name, "Failed to initialize market feed", e)
            raise MarketDataError(f"Connection failed: {str(e)}") from e
    
    def subscribe(self, instruments: List[Dict[str, Any]]) -> None:
        """
        Subscribe to instruments for live data.
        
        Args:
            instruments: List of instrument dictionaries with exchange_segment and security_id
            
        Raises:
            MarketDataError: If subscription fails
        """
        if not self.feed:
            raise MarketDataError("Feed not initialized. Call connect() first.")
        
        try:
            self.logger.info(
                self.module_name,
                f"Subscribing to {len(instruments)} instruments"
            )
            
            # Convert dictionaries to tuples for Dhan API
            # Dhan API expects: [(exchange_segment, security_id), ...]
            instrument_tuples = [
                (inst['exchange_segment'], inst['security_id'])
                for inst in instruments
            ]
            
            # Subscribe using Dhan feed format
            self.feed.subscribe_symbols(instrument_tuples)
            
            self._subscribed_instruments = [
                f"{inst.get('exchange_segment', '')}:{inst.get('security_id', '')}"
                for inst in instruments
            ]
            
            self.logger.info(
                self.module_name,
                f"Subscription request sent for: {self._subscribed_instruments}"
            )
            
        except Exception as e:
            self.logger.error(self.module_name, "Subscription failed", e)
            raise MarketDataError(f"Subscription failed: {str(e)}") from e
    
    def unsubscribe(self, instruments: List[Dict[str, Any]]) -> None:
        """
        Unsubscribe from instruments.
        
        Args:
            instruments: List of instrument dictionaries
        """
        if not self.feed:
            self.logger.warning(self.module_name, "Feed not initialized")
            return
        
        try:
            self.logger.info(
                self.module_name,
                f"Unsubscribing from {len(instruments)} instruments"
            )
            
            # Convert dictionaries to tuples for Dhan API
            instrument_tuples = [
                (inst['exchange_segment'], inst['security_id'])
                for inst in instruments
            ]
            
            self.feed.unsubscribe_symbols(instrument_tuples)
            
        except Exception as e:
            self.logger.error(self.module_name, "Unsubscribe failed", e)
    
    def start(self) -> None:
        """
        Start the WebSocket feed (blocking call).
        This will run the event loop and block until disconnected.
        """
        if not self.feed:
            raise MarketDataError("Feed not initialized. Call connect() first.")
        
        try:
            self.logger.info(self.module_name, "Starting market feed event loop")
            
            # Override get_data method to capture ticks
            original_get_data = self.feed.get_data
            
            def wrapped_get_data():
                data = original_get_data()
                if data and self.on_tick:
                    try:
                        self.on_tick(data)
                    except Exception as e:
                        self.logger.error(
                            self.module_name,
                            "Error in tick callback",
                            e
                        )
                return data
            
            self.feed.get_data = wrapped_get_data
            
            # Notify connection
            self._connected = True
            if self.on_connect:
                try:
                    self.on_connect()
                except Exception as e:
                    self.logger.error(
                        self.module_name,
                        "Error in connect callback",
                        e
                    )
            
            # Run forever (blocking)
            self.feed.run_forever()
            
        except Exception as e:
            self.logger.error(self.module_name, "Feed event loop error", e)
            self._connected = False
            
            if self.on_disconnect:
                try:
                    self.on_disconnect(str(e))
                except Exception as callback_error:
                    self.logger.error(
                        self.module_name,
                        "Error in disconnect callback",
                        callback_error
                    )
            
            raise MarketDataError(f"Feed error: {str(e)}") from e
    
    def disconnect(self) -> None:
        """Disconnect from the market feed."""
        if self.feed:
            try:
                self.logger.info(self.module_name, "Disconnecting from market feed")
                self.feed.disconnect()
                self._connected = False
                self.logger.info(self.module_name, "Disconnected successfully")
            except Exception as e:
                self.logger.error(self.module_name, "Error during disconnect", e)
    
    def is_connected(self) -> bool:
        """
        Check if WebSocket is connected.
        
        Returns:
            True if connected, False otherwise
        """
        return self._connected
    
    def get_subscribed_instruments(self) -> List[str]:
        """
        Get list of subscribed instruments.
        
        Returns:
            List of subscribed instrument identifiers
        """
        return self._subscribed_instruments.copy()

# Made with Bob
