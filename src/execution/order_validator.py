"""
Order validation module with pre-execution safety checks.
Validates orders before submission to broker.
"""
from typing import Optional, Tuple
from src.execution.order_types import OrderRequest, OrderType, ProductType
from src.utils.logger import StructuredLogger


class ValidationError(Exception):
    """Custom exception for validation failures."""
    pass


class OrderValidator:
    """
    Validates orders before execution.
    Performs safety checks and risk validations.
    """
    
    def __init__(
        self,
        logger: StructuredLogger,
        max_order_value: float = 100000.0,  # Max order value in INR
        max_quantity: int = 1000,  # Max quantity per order
        min_price: float = 0.01,  # Minimum price
        max_price: float = 1000000.0  # Maximum price
    ):
        """
        Initialize order validator.
        
        Args:
            logger: Structured logger instance
            max_order_value: Maximum order value allowed
            max_quantity: Maximum quantity per order
            min_price: Minimum price allowed
            max_price: Maximum price allowed
        """
        self.logger = logger
        self.module_name = "OrderValidator"
        
        self.max_order_value = max_order_value
        self.max_quantity = max_quantity
        self.min_price = min_price
        self.max_price = max_price
    
    def validate_order(
        self,
        order: OrderRequest,
        available_funds: Optional[float] = None,
        current_price: Optional[float] = None
    ) -> Tuple[bool, Optional[str]]:
        """
        Comprehensive order validation.
        
        Args:
            order: Order request to validate
            available_funds: Available funds for trading
            current_price: Current market price of security
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        self.logger.info(
            self.module_name,
            f"Validating order: {order.transaction_type.value} "
            f"{order.quantity} x {order.security_id}"
        )
        
        # Basic parameter validation
        is_valid, error = order.validate()
        if not is_valid:
            self.logger.warning(
                self.module_name,
                f"Order validation failed: {error}"
            )
            return False, error
        
        # Quantity limits
        if order.quantity > self.max_quantity:
            error = f"Quantity {order.quantity} exceeds maximum {self.max_quantity}"
            self.logger.warning(self.module_name, error)
            return False, error
        
        # Price validation
        if order.order_type == OrderType.LIMIT:
            if order.price < self.min_price:
                error = f"Price {order.price} below minimum {self.min_price}"
                self.logger.warning(self.module_name, error)
                return False, error
            
            if order.price > self.max_price:
                error = f"Price {order.price} exceeds maximum {self.max_price}"
                self.logger.warning(self.module_name, error)
                return False, error
        
        # Order value check
        estimated_value = self._estimate_order_value(order, current_price)
        if estimated_value and estimated_value > self.max_order_value:
            error = f"Order value {estimated_value:.2f} exceeds maximum {self.max_order_value:.2f}"
            self.logger.warning(self.module_name, error)
            return False, error
        
        # Fund sufficiency check
        if available_funds is not None and estimated_value:
            if estimated_value > available_funds:
                error = f"Insufficient funds: need {estimated_value:.2f}, have {available_funds:.2f}"
                self.logger.warning(self.module_name, error)
                return False, error
        
        # Market order price sanity check
        if order.order_type == OrderType.MARKET and current_price:
            if not self._is_price_reasonable(current_price):
                error = f"Current price {current_price} appears unreasonable"
                self.logger.warning(self.module_name, error)
                return False, error
        
        self.logger.info(self.module_name, "Order validation passed")
        return True, None
    
    def _estimate_order_value(
        self,
        order: OrderRequest,
        current_price: Optional[float]
    ) -> Optional[float]:
        """
        Estimate order value for validation.
        
        Args:
            order: Order request
            current_price: Current market price
            
        Returns:
            Estimated order value or None
        """
        if order.order_type == OrderType.LIMIT:
            return order.price * order.quantity
        elif order.order_type == OrderType.MARKET and current_price:
            # Add 1% buffer for market orders
            return current_price * order.quantity * 1.01
        return None
    
    def _is_price_reasonable(self, price: float) -> bool:
        """
        Check if price is within reasonable bounds.
        
        Args:
            price: Price to check
            
        Returns:
            True if price is reasonable
        """
        return self.min_price <= price <= self.max_price
    
    def validate_modification(
        self,
        order_id: str,
        new_quantity: Optional[int] = None,
        new_price: Optional[float] = None,
        new_trigger_price: Optional[float] = None
    ) -> Tuple[bool, Optional[str]]:
        """
        Validate order modification parameters.
        
        Args:
            order_id: Order ID to modify
            new_quantity: New quantity (if changing)
            new_price: New price (if changing)
            new_trigger_price: New trigger price (if changing)
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        self.logger.info(
            self.module_name,
            f"Validating modification for order {order_id}"
        )
        
        if not order_id:
            return False, "Order ID is required"
        
        if new_quantity is not None:
            if new_quantity <= 0:
                return False, "New quantity must be positive"
            if new_quantity > self.max_quantity:
                return False, f"New quantity exceeds maximum {self.max_quantity}"
        
        if new_price is not None:
            if new_price < self.min_price:
                return False, f"New price below minimum {self.min_price}"
            if new_price > self.max_price:
                return False, f"New price exceeds maximum {self.max_price}"
        
        if new_trigger_price is not None:
            if new_trigger_price < self.min_price:
                return False, f"New trigger price below minimum {self.min_price}"
            if new_trigger_price > self.max_price:
                return False, f"New trigger price exceeds maximum {self.max_price}"
        
        self.logger.info(self.module_name, "Modification validation passed")
        return True, None
    
    def validate_cancellation(self, order_id: str) -> Tuple[bool, Optional[str]]:
        """
        Validate order cancellation.
        
        Args:
            order_id: Order ID to cancel
            
        Returns:
            Tuple of (is_valid, error_message)
        """
        self.logger.info(
            self.module_name,
            f"Validating cancellation for order {order_id}"
        )
        
        if not order_id:
            return False, "Order ID is required"
        
        self.logger.info(self.module_name, "Cancellation validation passed")
        return True, None
    
    def update_limits(
        self,
        max_order_value: Optional[float] = None,
        max_quantity: Optional[int] = None,
        min_price: Optional[float] = None,
        max_price: Optional[float] = None
    ) -> None:
        """
        Update validation limits.
        
        Args:
            max_order_value: New maximum order value
            max_quantity: New maximum quantity
            min_price: New minimum price
            max_price: New maximum price
        """
        if max_order_value is not None:
            self.max_order_value = max_order_value
            self.logger.info(
                self.module_name,
                f"Updated max_order_value to {max_order_value}"
            )
        
        if max_quantity is not None:
            self.max_quantity = max_quantity
            self.logger.info(
                self.module_name,
                f"Updated max_quantity to {max_quantity}"
            )
        
        if min_price is not None:
            self.min_price = min_price
            self.logger.info(
                self.module_name,
                f"Updated min_price to {min_price}"
            )
        
        if max_price is not None:
            self.max_price = max_price
            self.logger.info(
                self.module_name,
                f"Updated max_price to {max_price}"
            )
    
    def get_limits(self) -> dict:
        """
        Get current validation limits.
        
        Returns:
            Dictionary of current limits
        """
        return {
            "max_order_value": self.max_order_value,
            "max_quantity": self.max_quantity,
            "min_price": self.min_price,
            "max_price": self.max_price
        }

# Made with Bob
