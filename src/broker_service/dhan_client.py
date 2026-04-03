"""
Dhan API client wrapper with automatic retry logic and error handling.
Provides a resilient interface to the Dhan broker API.
"""
import time
from typing import Optional, Dict, Any, Callable
from dhanhq import dhanhq, DhanContext
from src.utils.logger import StructuredLogger


class DhanClientError(Exception):
    """Custom exception for Dhan client errors."""
    pass


class DhanClient:
    """
    Wrapper for Dhan API with built-in retry logic and error handling.
    Ensures resilient communication with the broker.
    """
    
    def __init__(
        self,
        client_id: str,
        access_token: str,
        logger: StructuredLogger,
        max_retries: int = 3,
        retry_delay: int = 2
    ):
        """
        Initialize the Dhan API client.
        
        Args:
            client_id: Dhan client ID
            access_token: Dhan access token
            logger: Structured logger instance
            max_retries: Maximum number of retry attempts
            retry_delay: Delay between retries in seconds
        """
        self.client_id = client_id
        self.access_token = access_token
        self.logger = logger
        self.max_retries = max_retries
        self.retry_delay = retry_delay
        self.client: Optional[dhanhq] = None
        self.module_name = "DhanClient"
    
    def connect(self) -> None:
        """
        Establish connection to Dhan API.
        
        Raises:
            DhanClientError: If connection fails after all retries
        """
        self.logger.info(self.module_name, "Attempting to connect to Dhan API")
        
        try:
            # Dhan API v2.1.0+ requires DhanContext object for initialization
            dhan_context = DhanContext(self.client_id, self.access_token)
            self.client = dhanhq(dhan_context)
            self.logger.info(self.module_name, "Successfully connected to Dhan API")
        except Exception as e:
            self.logger.error(self.module_name, "Failed to connect to Dhan API", e)
            raise DhanClientError(f"Connection failed: {str(e)}") from e
    
    def _retry_operation(
        self,
        operation: Callable,
        operation_name: str
    ) -> Any:
        """
        Execute an operation with automatic retry logic.
        
        Args:
            operation: Function to execute
            operation_name: Name of the operation for logging
            
        Returns:
            Result of the operation
            
        Raises:
            DhanClientError: If operation fails after all retries
        """
        last_error = None
        
        for attempt in range(1, self.max_retries + 1):
            try:
                self.logger.info(
                    self.module_name,
                    f"Executing {operation_name} (attempt {attempt}/{self.max_retries})"
                )
                result = operation()
                self.logger.info(self.module_name, f"{operation_name} completed successfully")
                return result
                
            except Exception as e:
                last_error = e
                self.logger.warning(
                    self.module_name,
                    f"{operation_name} failed on attempt {attempt}/{self.max_retries}",
                    e
                )
                
                if attempt < self.max_retries:
                    self.logger.info(
                        self.module_name,
                        f"Retrying {operation_name} in {self.retry_delay} seconds"
                    )
                    time.sleep(self.retry_delay)
        
        # All retries exhausted
        self.logger.error(
            self.module_name,
            f"{operation_name} failed after {self.max_retries} attempts",
            last_error
        )
        raise DhanClientError(
            f"{operation_name} failed after {self.max_retries} attempts: {str(last_error)}"
        ) from last_error
    
    def get_fund_limits(self) -> Dict[str, Any]:
        """
        Fetch account fund limits from Dhan API.
        
        Returns:
            Dict containing fund limit information
            
        Raises:
            DhanClientError: If client is not connected or operation fails
        """
        if not self.client:
            raise DhanClientError("Client not connected. Call connect() first.")
        
        def operation():
            return self.client.get_fund_limits()
        
        return self._retry_operation(operation, "get_fund_limits")
    
    def get_positions(self) -> Dict[str, Any]:
        """
        Fetch current positions from Dhan API.
        
        Returns:
            Dict containing position information
            
        Raises:
            DhanClientError: If client is not connected or operation fails
        """
        if not self.client:
            raise DhanClientError("Client not connected. Call connect() first.")
        
        def operation():
            return self.client.get_positions()
        
        return self._retry_operation(operation, "get_positions")
    
    def get_holdings(self) -> Dict[str, Any]:
        """
        Fetch holdings from Dhan API.
        
        Returns:
            Dict containing holdings information
            
        Raises:
            DhanClientError: If client is not connected or operation fails
        """
        if not self.client:
            raise DhanClientError("Client not connected. Call connect() first.")
        
        def operation():
            return self.client.get_holdings()
        
        return self._retry_operation(operation, "get_holdings")
    
    def get_quote(self, security_id: str, exchange_segment: str) -> Dict[str, Any]:
        """
        Fetch real-time quote for a security.
        
        Args:
            security_id: Security ID
            exchange_segment: Exchange segment (NSE_EQ, BSE_EQ, etc.)
            
        Returns:
            Dict containing quote data (LTP, bid/ask, volume, OHLC)
            
        Raises:
            DhanClientError: If client is not connected or operation fails
        """
        if not self.client:
            raise DhanClientError("Client not connected. Call connect() first.")
        
        def operation():
            return self.client.quote_data(security_id, exchange_segment)
        
        return self._retry_operation(operation, "get_quote")
    
    def get_order_list(self) -> Dict[str, Any]:
        """
        Fetch list of all orders for the day.
        
        Returns:
            Dict containing order list
            
        Raises:
            DhanClientError: If client is not connected or operation fails
        """
        if not self.client:
            raise DhanClientError("Client not connected. Call connect() first.")
        
        def operation():
            return self.client.get_order_list()
        
        return self._retry_operation(operation, "get_order_list")
    
    def health_check(self) -> bool:
        """
        Perform a health check by fetching fund limits.
        
        Returns:
            bool: True if health check passes, False otherwise
        """
        try:
            self.logger.info(self.module_name, "Performing health check")
            fund_limits = self.get_fund_limits()
            
            # Validate response structure
            if not isinstance(fund_limits, dict):
                self.logger.warning(
                    self.module_name,
                    f"Health check returned unexpected type: {type(fund_limits)}"
                )
                return False
            
            self.logger.info(self.module_name, "Health check passed")
            return True
            
        except Exception as e:
            self.logger.error(self.module_name, "Health check failed", e)
            return False
    
    def is_connected(self) -> bool:
        """
        Check if client is connected.
        
        Returns:
            bool: True if connected, False otherwise
        """
        return self.client is not None

# Made with Bob
