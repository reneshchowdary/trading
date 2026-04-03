"""
Order execution module with safe broker interaction.
Handles order placement, modification, and cancellation through Dhan API.
"""
from typing import Optional, Dict, Any
from datetime import datetime
from dhanhq import dhanhq, DhanContext
from src.execution.order_types import (
    OrderRequest, OrderResponse, OrderInfo, OrderStatus
)
from src.execution.order_validator import OrderValidator
from src.utils.logger import StructuredLogger


class ExecutionError(Exception):
    """Custom exception for execution failures."""
    pass


class OrderExecutor:
    """
    Executes orders through Dhan broker API.
    Provides safe wrapper around broker operations.
    """
    
    def __init__(
        self,
        client_id: str,
        access_token: str,
        logger: StructuredLogger,
        validator: OrderValidator,
        dry_run: bool = False
    ):
        """
        Initialize order executor.
        
        Args:
            client_id: Dhan client ID
            access_token: Dhan access token
            logger: Structured logger instance
            validator: Order validator instance
            dry_run: If True, validate but don't execute orders
        """
        self.client_id = client_id
        self.access_token = access_token
        self.logger = logger
        self.validator = validator
        self.dry_run = dry_run
        self.module_name = "OrderExecutor"
        
        # Initialize Dhan client
        self.dhan_context = DhanContext(client_id, access_token)
        self.client = dhanhq(self.dhan_context)
        
        self.logger.info(
            self.module_name,
            f"OrderExecutor initialized (dry_run={dry_run})"
        )
    
    def place_order(
        self,
        order: OrderRequest,
        available_funds: Optional[float] = None,
        current_price: Optional[float] = None
    ) -> OrderResponse:
        """
        Place an order with validation and safety checks.
        
        Args:
            order: Order request to place
            available_funds: Available funds for validation
            current_price: Current market price for validation
            
        Returns:
            OrderResponse with result
            
        Raises:
            ExecutionError: If execution fails
        """
        self.logger.info(
            self.module_name,
            f"Placing order: {order.transaction_type.value} "
            f"{order.quantity} x {order.security_id} @ "
            f"{order.order_type.value}"
        )
        
        # Validate order
        is_valid, error = self.validator.validate_order(
            order, available_funds, current_price
        )
        
        if not is_valid:
            self.logger.error(
                self.module_name,
                f"Order validation failed: {error}"
            )
            return OrderResponse(
                order_id=None,
                status="failure",
                remarks=f"Validation failed: {error}",
                raw_response={},
                timestamp=datetime.now()
            )
        
        # Dry run mode - don't actually place order
        if self.dry_run:
            self.logger.info(
                self.module_name,
                "DRY RUN: Order validated but not placed"
            )
            return OrderResponse(
                order_id="DRY_RUN_ORDER",
                status="success",
                remarks="Dry run - order not actually placed",
                raw_response={"dry_run": True},
                timestamp=datetime.now()
            )
        
        # Place order through Dhan API
        try:
            params = order.to_dhan_params()
            
            self.logger.info(
                self.module_name,
                f"Sending order to broker: {params}"
            )
            
            response = self.client.place_order(**params)
            
            self.logger.info(
                self.module_name,
                f"Broker response: {response}"
            )
            
            # Parse response
            order_response = OrderResponse(
                order_id=response.get("data", {}).get("orderId") if response.get("status") == "success" else None,
                status=response.get("status", "failure"),
                remarks=response.get("remarks", ""),
                raw_response=response,
                timestamp=datetime.now()
            )
            
            if order_response.is_successful():
                self.logger.info(
                    self.module_name,
                    f"Order placed successfully: {order_response.order_id}"
                )
            else:
                self.logger.warning(
                    self.module_name,
                    f"Order placement failed: {order_response.remarks}"
                )
            
            return order_response
            
        except Exception as e:
            self.logger.error(
                self.module_name,
                "Order placement exception",
                e
            )
            raise ExecutionError(f"Order placement failed: {str(e)}") from e
    
    def modify_order(
        self,
        order_id: str,
        new_quantity: Optional[int] = None,
        new_price: Optional[float] = None,
        new_trigger_price: Optional[float] = None,
        new_order_type: Optional[str] = None,
        new_validity: Optional[str] = None
    ) -> OrderResponse:
        """
        Modify an existing pending order.
        
        Args:
            order_id: Order ID to modify
            new_quantity: New quantity
            new_price: New price
            new_trigger_price: New trigger price
            new_order_type: New order type
            new_validity: New validity
            
        Returns:
            OrderResponse with result
            
        Raises:
            ExecutionError: If modification fails
        """
        self.logger.info(
            self.module_name,
            f"Modifying order {order_id}"
        )
        
        # Validate modification
        is_valid, error = self.validator.validate_modification(
            order_id, new_quantity, new_price, new_trigger_price
        )
        
        if not is_valid:
            self.logger.error(
                self.module_name,
                f"Modification validation failed: {error}"
            )
            return OrderResponse(
                order_id=None,
                status="failure",
                remarks=f"Validation failed: {error}",
                raw_response={},
                timestamp=datetime.now()
            )
        
        if self.dry_run:
            self.logger.info(
                self.module_name,
                "DRY RUN: Order modification validated but not executed"
            )
            return OrderResponse(
                order_id=order_id,
                status="success",
                remarks="Dry run - modification not actually executed",
                raw_response={"dry_run": True},
                timestamp=datetime.now()
            )
        
        try:
            # Build modification parameters
            params = {"order_id": order_id}
            
            if new_quantity is not None:
                params["quantity"] = new_quantity
            if new_price is not None:
                params["price"] = new_price
            if new_trigger_price is not None:
                params["trigger_price"] = new_trigger_price
            if new_order_type is not None:
                params["order_type"] = new_order_type
            if new_validity is not None:
                params["validity"] = new_validity
            
            self.logger.info(
                self.module_name,
                f"Sending modification to broker: {params}"
            )
            
            response = self.client.modify_order(**params)
            
            self.logger.info(
                self.module_name,
                f"Broker response: {response}"
            )
            
            order_response = OrderResponse(
                order_id=order_id,
                status=response.get("status", "failure"),
                remarks=response.get("remarks", ""),
                raw_response=response,
                timestamp=datetime.now()
            )
            
            if order_response.is_successful():
                self.logger.info(
                    self.module_name,
                    f"Order modified successfully: {order_id}"
                )
            else:
                self.logger.warning(
                    self.module_name,
                    f"Order modification failed: {order_response.remarks}"
                )
            
            return order_response
            
        except Exception as e:
            self.logger.error(
                self.module_name,
                "Order modification exception",
                e
            )
            raise ExecutionError(f"Order modification failed: {str(e)}") from e
    
    def cancel_order(self, order_id: str) -> OrderResponse:
        """
        Cancel a pending order.
        
        Args:
            order_id: Order ID to cancel
            
        Returns:
            OrderResponse with result
            
        Raises:
            ExecutionError: If cancellation fails
        """
        self.logger.info(
            self.module_name,
            f"Cancelling order {order_id}"
        )
        
        # Validate cancellation
        is_valid, error = self.validator.validate_cancellation(order_id)
        
        if not is_valid:
            self.logger.error(
                self.module_name,
                f"Cancellation validation failed: {error}"
            )
            return OrderResponse(
                order_id=None,
                status="failure",
                remarks=f"Validation failed: {error}",
                raw_response={},
                timestamp=datetime.now()
            )
        
        if self.dry_run:
            self.logger.info(
                self.module_name,
                "DRY RUN: Order cancellation validated but not executed"
            )
            return OrderResponse(
                order_id=order_id,
                status="success",
                remarks="Dry run - cancellation not actually executed",
                raw_response={"dry_run": True},
                timestamp=datetime.now()
            )
        
        try:
            self.logger.info(
                self.module_name,
                f"Sending cancellation to broker for order {order_id}"
            )
            
            response = self.client.cancel_order(order_id)
            
            self.logger.info(
                self.module_name,
                f"Broker response: {response}"
            )
            
            order_response = OrderResponse(
                order_id=order_id,
                status=response.get("status", "failure"),
                remarks=response.get("remarks", ""),
                raw_response=response,
                timestamp=datetime.now()
            )
            
            if order_response.is_successful():
                self.logger.info(
                    self.module_name,
                    f"Order cancelled successfully: {order_id}"
                )
            else:
                self.logger.warning(
                    self.module_name,
                    f"Order cancellation failed: {order_response.remarks}"
                )
            
            return order_response
            
        except Exception as e:
            self.logger.error(
                self.module_name,
                "Order cancellation exception",
                e
            )
            raise ExecutionError(f"Order cancellation failed: {str(e)}") from e
    
    def get_order_status(self, order_id: str) -> Optional[OrderInfo]:
        """
        Get current status of an order.
        
        Args:
            order_id: Order ID to query
            
        Returns:
            OrderInfo or None if not found
        """
        try:
            self.logger.debug(
                self.module_name,
                f"Fetching status for order {order_id}"
            )
            
            response = self.client.get_order_by_id(order_id)
            
            if response.get("status") == "success" and response.get("data"):
                order_info = OrderInfo.from_dhan_response(response["data"])
                return order_info
            
            return None
            
        except Exception as e:
            self.logger.error(
                self.module_name,
                f"Failed to fetch order status for {order_id}",
                e
            )
            return None
    
    def get_all_orders(self) -> list[OrderInfo]:
        """
        Get all orders for the day.
        
        Returns:
            List of OrderInfo objects
        """
        try:
            self.logger.debug(
                self.module_name,
                "Fetching all orders"
            )
            
            response = self.client.get_order_list()
            
            if response.get("status") == "success" and response.get("data"):
                orders = [
                    OrderInfo.from_dhan_response(order_data)
                    for order_data in response["data"]
                ]
                return orders
            
            return []
            
        except Exception as e:
            self.logger.error(
                self.module_name,
                "Failed to fetch order list",
                e
            )
            return []
    
    def set_dry_run(self, dry_run: bool) -> None:
        """
        Enable or disable dry run mode.
        
        Args:
            dry_run: True to enable dry run mode
        """
        self.dry_run = dry_run
        self.logger.info(
            self.module_name,
            f"Dry run mode {'enabled' if dry_run else 'disabled'}"
        )

# Made with Bob
