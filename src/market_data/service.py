"""
Market Data Ingestion Service.
Orchestrates WebSocket connection, subscriptions, tick buffering, and reconnection.
"""
import signal
import sys
import threading
from typing import Dict, Any, List

from src.utils.config import Config
from src.utils.logger import StructuredLogger, create_logger
from src.market_data.websocket_client import DhanWebSocketClient, MarketDataError
from src.market_data.subscription_manager import SubscriptionManager, Instrument
from src.market_data.tick_buffer import TickBuffer
from src.market_data.reconnect_manager import ReconnectManager


class MarketDataService:
    """
    Main market data ingestion service.
    Manages WebSocket connection, subscriptions, and automatic reconnection.
    """
    
    def __init__(self, config: Config, instruments: List[Instrument]):
        """
        Initialize the market data service.
        
        Args:
            config: Configuration object
            instruments: List of instruments to subscribe to
        """
        self.config = config
        self.module_name = "MarketDataService"
        
        # Initialize logger
        self.logger = create_logger("MarketDataService", config.log_file)
        
        # Initialize components
        self.tick_buffer = TickBuffer()
        self.subscription_manager = SubscriptionManager(self.logger)
        self.subscription_manager.add_instruments(instruments)
        
        self.ws_client: DhanWebSocketClient = None
        self.reconnect_manager: ReconnectManager = None
        
        # Service state
        self._running = False
        self._shutdown_requested = False
        self._feed_thread: threading.Thread = None
        
        # Setup signal handlers
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """Handle shutdown signals gracefully."""
        signal_name = signal.Signals(signum).name
        self.logger.info(
            self.module_name,
            f"Received {signal_name} signal, initiating shutdown"
        )
        self._shutdown_requested = True
    
    def _on_tick(self, tick_data: Dict[str, Any]) -> None:
        """
        Callback for tick data from WebSocket.
        
        Args:
            tick_data: Tick data dictionary
        """
        try:
            # Extract security ID and symbol
            security_id = tick_data.get('security_id') or tick_data.get('securityId')
            
            if not security_id:
                self.logger.warning(
                    self.module_name,
                    f"Tick missing security_id: {tick_data}"
                )
                return
            
            # Get instrument info
            instrument = self.subscription_manager.get_instrument_by_security_id(
                str(security_id)
            )
            
            symbol = instrument.symbol if instrument else str(security_id)
            
            # Update tick buffer
            self.tick_buffer.update_tick(str(security_id), symbol, tick_data)
            
            # Log tick receipt (debug level to avoid log spam)
            self.logger.debug(
                self.module_name,
                f"Tick received: {symbol} @ {tick_data.get('LTP', 'N/A')}"
            )
            
            # Log every 100th tick at info level
            if self.tick_buffer.get_tick_count() % 100 == 0:
                stats = self.tick_buffer.get_statistics()
                self.logger.info(
                    self.module_name,
                    f"Ticks received: {stats['total_ticks_received']} "
                    f"(instruments: {stats['unique_instruments']})"
                )
        
        except Exception as e:
            self.logger.error(
                self.module_name,
                "Error processing tick",
                e
            )
    
    def _on_connect(self) -> None:
        """Callback for WebSocket connection."""
        self.logger.info(self.module_name, "WebSocket connected successfully")
        
        # Subscribe to instruments
        try:
            instruments = self.subscription_manager.get_instruments_for_subscription()
            self.ws_client.subscribe(instruments)
            
            # Mark as subscribed
            keys = [inst.get_key() for inst in self.subscription_manager._instruments.values()]
            self.subscription_manager.mark_subscribed(keys)
            
            self.logger.info(
                self.module_name,
                f"Subscribed to {len(instruments)} instruments"
            )
        
        except Exception as e:
            self.logger.error(
                self.module_name,
                "Failed to subscribe after connection",
                e
            )
    
    def _on_disconnect(self, reason: str) -> None:
        """
        Callback for WebSocket disconnection.
        
        Args:
            reason: Disconnection reason
        """
        self.logger.warning(
            self.module_name,
            f"WebSocket disconnected: {reason}"
        )
        
        # Clear subscription state
        self.subscription_manager.clear_subscriptions()
        
        # Start reconnection if not shutting down
        if not self._shutdown_requested and self._running:
            self.logger.info(
                self.module_name,
                "Initiating automatic reconnection"
            )
            self.reconnect_manager.start_reconnect()
    
    def _attempt_reconnect(self) -> bool:
        """
        Attempt to reconnect to market feed.
        
        Returns:
            True if reconnection successful, False otherwise
        """
        try:
            self.logger.info(self.module_name, "Attempting to reconnect")
            
            # Disconnect existing connection if any
            if self.ws_client:
                try:
                    self.ws_client.disconnect()
                except:
                    pass
            
            # Create new WebSocket client
            self._initialize_websocket()
            
            # Start feed in background thread
            self._start_feed_thread()
            
            # Give it a moment to connect
            import time
            time.sleep(2)
            
            if self.ws_client.is_connected():
                self.logger.info(self.module_name, "Reconnection successful")
                return True
            else:
                self.logger.warning(self.module_name, "Reconnection failed")
                return False
        
        except Exception as e:
            self.logger.error(self.module_name, "Reconnection attempt failed", e)
            return False
    
    def _initialize_websocket(self) -> None:
        """Initialize WebSocket client."""
        self.logger.info(self.module_name, "Initializing WebSocket client")
        
        self.ws_client = DhanWebSocketClient(
            client_id=self.config.dhan_client_id,
            access_token=self.config.dhan_access_token,
            logger=self.logger,
            on_tick_callback=self._on_tick,
            on_connect_callback=self._on_connect,
            on_disconnect_callback=self._on_disconnect
        )
        
        # Get instruments for subscription
        instruments = self.subscription_manager.get_instruments_for_subscription()
        
        self.ws_client.connect(instruments)
        
        self.logger.info(self.module_name, "WebSocket client initialized")
    
    def _initialize_reconnect_manager(self) -> None:
        """Initialize reconnection manager."""
        self.logger.info(self.module_name, "Initializing reconnection manager")
        
        self.reconnect_manager = ReconnectManager(
            logger=self.logger,
            reconnect_callback=self._attempt_reconnect,
            initial_delay=2.0,
            max_delay=60.0,
            backoff_multiplier=2.0,
            max_attempts=None  # Unlimited attempts
        )
        
        self.logger.info(self.module_name, "Reconnection manager initialized")
    
    def _start_feed_thread(self) -> None:
        """Start WebSocket feed in a background thread."""
        self._feed_thread = threading.Thread(
            target=self._run_feed,
            daemon=True
        )
        self._feed_thread.start()
        self.logger.info(self.module_name, "Feed thread started")
    
    def _run_feed(self) -> None:
        """Run WebSocket feed (blocking call in thread)."""
        try:
            self.ws_client.start()
        except Exception as e:
            self.logger.error(self.module_name, "Feed thread error", e)
    
    def start(self) -> None:
        """Start the market data service."""
        self.logger.info(self.module_name, "Starting Market Data Service")
        
        # Initialize components
        self._initialize_websocket()
        self._initialize_reconnect_manager()
        
        # Start feed
        self._start_feed_thread()
        
        self._running = True
        self.logger.info(self.module_name, "Market Data Service started successfully")
        
        # Main service loop
        self._run_service_loop()
    
    def _run_service_loop(self) -> None:
        """Main service loop."""
        self.logger.info(self.module_name, "Entering main service loop")
        
        try:
            import time
            while self._running and not self._shutdown_requested:
                time.sleep(1)
                
                # Periodically log statistics
                if self.tick_buffer.get_tick_count() > 0:
                    if self.tick_buffer.get_tick_count() % 500 == 0:
                        stats = self.tick_buffer.get_statistics()
                        self.logger.info(
                            self.module_name,
                            f"Buffer stats: {stats}"
                        )
        
        except KeyboardInterrupt:
            self.logger.info(self.module_name, "Keyboard interrupt received")
        
        except Exception as e:
            self.logger.critical(self.module_name, "Service loop error", e)
        
        finally:
            self.stop()
    
    def stop(self) -> None:
        """Stop the market data service."""
        if not self._running:
            return
        
        self.logger.info(self.module_name, "Stopping Market Data Service")
        
        self._running = False
        
        # Stop reconnection
        if self.reconnect_manager:
            self.reconnect_manager.stop_reconnect()
        
        # Disconnect WebSocket
        if self.ws_client:
            self.ws_client.disconnect()
        
        # Log final statistics
        stats = self.tick_buffer.get_statistics()
        self.logger.info(
            self.module_name,
            f"Final statistics: {stats}"
        )
        
        self.logger.info(self.module_name, "Market Data Service stopped")
    
    def is_running(self) -> bool:
        """Check if service is running."""
        return self._running


def main():
    """Main entry point for market data service."""
    try:
        # Load configuration
        config = Config.from_env()
        config.validate()
        
        # Define test instruments (small set for validation)
        # These are example instruments - adjust based on actual requirements
        instruments = [
            Instrument(
                exchange_segment="NSE_EQ",
                security_id="1333",  # HDFC Bank
                symbol="HDFCBANK"
            ),
            Instrument(
                exchange_segment="NSE_EQ",
                security_id="11536",  # TCS
                symbol="TCS"
            ),
            Instrument(
                exchange_segment="NSE_EQ",
                security_id="13",  # Reliance
                symbol="RELIANCE"
            )
        ]
        
        # Create and start service
        service = MarketDataService(config, instruments)
        service.start()
    
    except ValueError as e:
        print(f"Configuration error: {e}", file=sys.stderr)
        sys.exit(1)
    
    except Exception as e:
        print(f"Fatal error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

# Made with Bob
