"""
Main broker connectivity service orchestrator.
Coordinates all components and manages the service lifecycle.
"""
import signal
import sys
import time
from typing import Optional

from src.utils.config import Config
from src.utils.logger import StructuredLogger, create_logger
from src.broker_service.dhan_client import DhanClient, DhanClientError
from src.broker_service.health_monitor import HealthMonitor


class BrokerConnectivityService:
    """
    Main service that orchestrates broker connectivity, health monitoring,
    and automatic recovery from failures.
    """
    
    def __init__(self, config: Config):
        """
        Initialize the broker connectivity service.
        
        Args:
            config: Configuration object
        """
        self.config = config
        self.module_name = "BrokerConnectivityService"
        
        # Initialize logger
        self.logger = create_logger("BrokerConnectivityService", config.log_file)
        
        # Initialize components
        self.dhan_client: Optional[DhanClient] = None
        self.health_monitor: Optional[HealthMonitor] = None
        
        # Service state
        self._running = False
        self._shutdown_requested = False
        
        # Setup signal handlers for graceful shutdown
        signal.signal(signal.SIGINT, self._signal_handler)
        signal.signal(signal.SIGTERM, self._signal_handler)
    
    def _signal_handler(self, signum, frame):
        """
        Handle shutdown signals gracefully.
        
        Args:
            signum: Signal number
            frame: Current stack frame
        """
        signal_name = signal.Signals(signum).name
        self.logger.info(
            self.module_name,
            f"Received {signal_name} signal, initiating graceful shutdown"
        )
        self._shutdown_requested = True
    
    def _initialize_client(self) -> bool:
        """
        Initialize and connect the Dhan client.
        
        Returns:
            bool: True if initialization successful, False otherwise
        """
        try:
            self.logger.info(self.module_name, "Initializing Dhan client")
            
            self.dhan_client = DhanClient(
                client_id=self.config.dhan_client_id,
                access_token=self.config.dhan_access_token,
                logger=self.logger,
                max_retries=self.config.max_retries,
                retry_delay=self.config.retry_delay
            )
            
            self.dhan_client.connect()
            
            self.logger.info(self.module_name, "Dhan client initialized successfully")
            return True
            
        except DhanClientError as e:
            self.logger.error(
                self.module_name,
                "Failed to initialize Dhan client",
                e
            )
            return False
        except Exception as e:
            self.logger.error(
                self.module_name,
                "Unexpected error during client initialization",
                e
            )
            return False
    
    def _initialize_health_monitor(self) -> bool:
        """
        Initialize and start the health monitoring service.
        
        Returns:
            bool: True if initialization successful, False otherwise
        """
        try:
            if not self.dhan_client:
                self.logger.error(
                    self.module_name,
                    "Cannot initialize health monitor: Dhan client not available"
                )
                return False
            
            self.logger.info(self.module_name, "Initializing health monitor")
            
            self.health_monitor = HealthMonitor(
                health_check_func=self.dhan_client.health_check,
                logger=self.logger,
                check_interval=self.config.health_check_interval
            )
            
            self.health_monitor.start()
            
            self.logger.info(self.module_name, "Health monitor initialized successfully")
            return True
            
        except Exception as e:
            self.logger.error(
                self.module_name,
                "Failed to initialize health monitor",
                e
            )
            return False
    
    def start(self) -> None:
        """
        Start the broker connectivity service.
        Initializes all components and begins continuous operation.
        """
        self.logger.info(self.module_name, "Starting Broker Connectivity Service")
        self.logger.info(
            self.module_name,
            f"Configuration: Health check interval={self.config.health_check_interval}s, "
            f"Max retries={self.config.max_retries}, "
            f"Retry delay={self.config.retry_delay}s"
        )
        
        # Initialize client
        if not self._initialize_client():
            self.logger.critical(
                self.module_name,
                "Failed to initialize client, service cannot start"
            )
            return
        
        # Initialize health monitor
        if not self._initialize_health_monitor():
            self.logger.critical(
                self.module_name,
                "Failed to initialize health monitor, service cannot start"
            )
            return
        
        self._running = True
        self.logger.info(
            self.module_name,
            "Broker Connectivity Service started successfully"
        )
        
        # Main service loop
        self._run_service_loop()
    
    def _run_service_loop(self) -> None:
        """
        Main service loop that keeps the service running.
        Monitors for shutdown signals and handles recovery.
        """
        self.logger.info(self.module_name, "Entering main service loop")
        
        try:
            while self._running and not self._shutdown_requested:
                # Service is running, health monitor handles periodic checks
                # Main loop just needs to stay alive and handle shutdown
                time.sleep(1)
                
                # Check if health monitor is still running
                if self.health_monitor and not self.health_monitor.is_running():
                    self.logger.warning(
                        self.module_name,
                        "Health monitor stopped unexpectedly, attempting restart"
                    )
                    self._recover_health_monitor()
        
        except KeyboardInterrupt:
            self.logger.info(self.module_name, "Keyboard interrupt received")
        
        except Exception as e:
            self.logger.critical(
                self.module_name,
                "Unexpected error in service loop",
                e
            )
        
        finally:
            self.stop()
    
    def _recover_health_monitor(self) -> None:
        """
        Attempt to recover the health monitor if it stops unexpectedly.
        """
        try:
            self.logger.info(self.module_name, "Attempting to recover health monitor")
            
            if self.health_monitor:
                self.health_monitor.stop()
            
            time.sleep(2)  # Brief pause before restart
            
            if self._initialize_health_monitor():
                self.logger.info(self.module_name, "Health monitor recovered successfully")
            else:
                self.logger.error(self.module_name, "Failed to recover health monitor")
        
        except Exception as e:
            self.logger.error(
                self.module_name,
                "Error during health monitor recovery",
                e
            )
    
    def stop(self) -> None:
        """
        Stop the broker connectivity service gracefully.
        Shuts down all components in proper order.
        """
        if not self._running:
            return
        
        self.logger.info(self.module_name, "Stopping Broker Connectivity Service")
        
        self._running = False
        
        # Stop health monitor
        if self.health_monitor:
            try:
                self.health_monitor.stop()
            except Exception as e:
                self.logger.error(
                    self.module_name,
                    "Error stopping health monitor",
                    e
                )
        
        self.logger.info(
            self.module_name,
            "Broker Connectivity Service stopped successfully"
        )
    
    def is_running(self) -> bool:
        """
        Check if the service is currently running.
        
        Returns:
            bool: True if running, False otherwise
        """
        return self._running


def main():
    """
    Main entry point for the broker connectivity service.
    Loads configuration and starts the service.
    """
    try:
        # Load configuration from environment
        config = Config.from_env()
        config.validate()
        
        # Create and start service
        service = BrokerConnectivityService(config)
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
