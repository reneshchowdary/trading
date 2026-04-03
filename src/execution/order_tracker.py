"""
Order lifecycle tracking and management.
Maintains order book and tracks order state changes.
"""
from typing import Dict, List, Optional, Set
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from dhanhq import dhanhq, DhanContext
from src.execution.order_types import OrderInfo
from src.utils.logger import StructuredLogger


class OrderStatus(Enum):
    """Order status enumeration."""
    PENDING = "PENDING"
    TRANSIT = "TRANSIT"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    TRADED = "TRADED"
    EXPIRED = "EXPIRED"
    UNKNOWN = "UNKNOWN"


@dataclass
class TrackedOrder:
    """Tracked order with lifecycle information."""
    
    order_id: str
    security_id: str
    exchange_segment: str
    transaction_type: str
    quantity: int
    price: float
    order_type: str
    product_type: str
    status: OrderStatus
    filled_quantity: int
    pending_quantity: int
    average_price: float
    created_at: datetime
    updated_at: datetime
    order_info: Optional[OrderInfo] = None
    status_history: List[tuple] = field(default_factory=list)  # (timestamp, status)
    
    @classmethod
    def from_order_info(cls, order_info: OrderInfo) -> "TrackedOrder":
        """Create TrackedOrder from OrderInfo."""
        now = datetime.now()
        status = cls._parse_status(order_info.order_status)
        
        tracked = cls(
            order_id=order_info.order_id,
            security_id=order_info.security_id,
            exchange_segment=order_info.exchange_segment,
            transaction_type=order_info.transaction_type,
            quantity=order_info.quantity,
            price=order_info.price,
            order_type=order_info.order_type,
            product_type=order_info.product_type,
            status=status,
            filled_quantity=order_info.traded_quantity,
            pending_quantity=order_info.remaining_quantity,
            average_price=order_info.average_price,
            created_at=now,
            updated_at=now,
            order_info=order_info,
            status_history=[(now, status)]
        )
        
        return tracked
    
    @staticmethod
    def _parse_status(status_str: str) -> OrderStatus:
        """Parse status string to OrderStatus enum."""
        status_map = {
            "PENDING": OrderStatus.PENDING,
            "TRANSIT": OrderStatus.TRANSIT,
            "REJECTED": OrderStatus.REJECTED,
            "CANCELLED": OrderStatus.CANCELLED,
            "TRADED": OrderStatus.TRADED,
            "EXPIRED": OrderStatus.EXPIRED,
        }
        return status_map.get(status_str.upper(), OrderStatus.UNKNOWN)
    
    def update_from_order_info(self, order_info: OrderInfo) -> bool:
        """
        Update tracked order from new order info.
        
        Args:
            order_info: New order information
            
        Returns:
            True if status changed
        """
        new_status = self._parse_status(order_info.order_status)
        status_changed = new_status != self.status
        
        if status_changed:
            self.status_history.append((datetime.now(), new_status))
            self.status = new_status
        
        self.filled_quantity = order_info.traded_quantity
        self.pending_quantity = order_info.remaining_quantity
        self.average_price = order_info.average_price
        self.updated_at = datetime.now()
        self.order_info = order_info
        
        return status_changed
    
    def is_terminal(self) -> bool:
        """Check if order is in terminal state."""
        return self.status in [
            OrderStatus.REJECTED,
            OrderStatus.CANCELLED,
            OrderStatus.TRADED,
            OrderStatus.EXPIRED
        ]
    
    def is_active(self) -> bool:
        """Check if order is active."""
        return self.status in [OrderStatus.PENDING, OrderStatus.TRANSIT]
    
    def is_filled(self) -> bool:
        """Check if order is fully filled."""
        return self.status == OrderStatus.TRADED and self.filled_quantity == self.quantity
    
    def is_partially_filled(self) -> bool:
        """Check if order is partially filled."""
        return self.filled_quantity > 0 and self.filled_quantity < self.quantity


class OrderTracker:
    """
    Tracks order lifecycle and maintains order book.
    Monitors order status changes and provides order history.
    """
    
    def __init__(
        self,
        client_id: str,
        access_token: str,
        logger: StructuredLogger,
        max_history: int = 1000
    ):
        """
        Initialize order tracker.
        
        Args:
            client_id: Dhan client ID
            access_token: Dhan access token
            logger: Structured logger instance
            max_history: Maximum orders to keep in history
        """
        self.client_id = client_id
        self.access_token = access_token
        self.logger = logger
        self.module_name = "OrderTracker"
        self.max_history = max_history
        
        # Initialize Dhan client
        self.dhan_context = DhanContext(client_id, access_token)
        self.client = dhanhq(self.dhan_context)
        
        # Order tracking
        self._orders: Dict[str, TrackedOrder] = {}  # order_id -> TrackedOrder
        self._active_orders: Set[str] = set()  # Set of active order IDs
        self._order_history: List[TrackedOrder] = []  # Historical orders
        
        self.logger.info(self.module_name, "OrderTracker initialized")
    
    def track_order(self, order_info: OrderInfo) -> TrackedOrder:
        """
        Start tracking an order.
        
        Args:
            order_info: Order information
            
        Returns:
            TrackedOrder instance
        """
        order_id = order_info.order_id
        
        if order_id in self._orders:
            # Update existing order
            tracked = self._orders[order_id]
            status_changed = tracked.update_from_order_info(order_info)
            
            if status_changed:
                self.logger.info(
                    self.module_name,
                    f"Order {order_id} status changed to {tracked.status.value}"
                )
            
            # Move to history if terminal
            if tracked.is_terminal() and order_id in self._active_orders:
                self._active_orders.remove(order_id)
                self._add_to_history(tracked)
                self.logger.info(
                    self.module_name,
                    f"Order {order_id} moved to history (terminal state)"
                )
        else:
            # Create new tracked order
            tracked = TrackedOrder.from_order_info(order_info)
            self._orders[order_id] = tracked
            
            if tracked.is_active():
                self._active_orders.add(order_id)
            
            self.logger.info(
                self.module_name,
                f"Started tracking order {order_id} (status: {tracked.status.value})"
            )
        
        return tracked
    
    def update_order(self, order_id: str) -> Optional[TrackedOrder]:
        """
        Update order status from broker.
        
        Args:
            order_id: Order ID to update
            
        Returns:
            Updated TrackedOrder or None
        """
        try:
            self.logger.debug(self.module_name, f"Updating order {order_id}")
            
            response = self.client.get_order_by_id(order_id)
            
            if response.get("status") == "success" and response.get("data"):
                order_info = OrderInfo.from_dhan_response(response["data"])
                return self.track_order(order_info)
            else:
                self.logger.warning(
                    self.module_name,
                    f"Failed to update order {order_id}: {response.get('remarks', '')}"
                )
                return None
                
        except Exception as e:
            self.logger.error(
                self.module_name,
                f"Failed to update order {order_id}",
                e
            )
            return None
    
    def update_all_active_orders(self) -> int:
        """
        Update all active orders from broker.
        
        Returns:
            Number of orders updated
        """
        updated_count = 0
        
        for order_id in list(self._active_orders):
            if self.update_order(order_id):
                updated_count += 1
        
        self.logger.info(
            self.module_name,
            f"Updated {updated_count}/{len(self._active_orders)} active orders"
        )
        
        return updated_count
    
    def refresh_all_orders(self) -> int:
        """
        Refresh all orders from broker.
        Fetches complete order list and updates tracking.
        
        Returns:
            Number of orders refreshed
        """
        try:
            self.logger.debug(self.module_name, "Refreshing all orders")
            
            response = self.client.get_order_list()
            
            if response.get("status") == "success":
                data = response.get("data")
                if data:
                    order_list = data
                    
                    for order_data in order_list:
                        order_info = OrderInfo.from_dhan_response(order_data)
                        self.track_order(order_info)
                    
                    self.logger.info(
                        self.module_name,
                        f"Refreshed {len(order_list)} orders"
                    )
                    
                    return len(order_list)
                else:
                    # Success but no orders - this is normal
                    self.logger.info(
                        self.module_name,
                        "No orders found for today"
                    )
                    return 0
            else:
                self.logger.warning(
                    self.module_name,
                    f"Failed to refresh orders: status={response.get('status')}, "
                    f"remarks={response.get('remarks', 'N/A')}, "
                    f"error={response.get('error_code', 'N/A')}"
                )
                return 0
                
        except Exception as e:
            self.logger.error(
                self.module_name,
                "Failed to refresh orders",
                e
            )
            return 0
    
    def get_order(self, order_id: str) -> Optional[TrackedOrder]:
        """
        Get tracked order by ID.
        
        Args:
            order_id: Order ID
            
        Returns:
            TrackedOrder or None
        """
        return self._orders.get(order_id)
    
    def get_active_orders(self) -> List[TrackedOrder]:
        """Get all active orders."""
        return [
            self._orders[order_id]
            for order_id in self._active_orders
            if order_id in self._orders
        ]
    
    def get_orders_by_security(self, security_id: str) -> List[TrackedOrder]:
        """
        Get all orders for a security.
        
        Args:
            security_id: Security ID
            
        Returns:
            List of TrackedOrder
        """
        return [
            order for order in self._orders.values()
            if order.security_id == security_id
        ]
    
    def get_active_orders_by_security(self, security_id: str) -> List[TrackedOrder]:
        """
        Get active orders for a security.
        
        Args:
            security_id: Security ID
            
        Returns:
            List of active TrackedOrder
        """
        return [
            order for order in self.get_active_orders()
            if order.security_id == security_id
        ]
    
    def get_order_history(self, limit: Optional[int] = None) -> List[TrackedOrder]:
        """
        Get order history.
        
        Args:
            limit: Maximum number of orders to return
            
        Returns:
            List of historical TrackedOrder
        """
        if limit:
            return self._order_history[-limit:]
        return self._order_history.copy()
    
    def has_active_orders(self, security_id: Optional[str] = None) -> bool:
        """
        Check if there are active orders.
        
        Args:
            security_id: Optional security ID to filter
            
        Returns:
            True if active orders exist
        """
        if security_id:
            return len(self.get_active_orders_by_security(security_id)) > 0
        return len(self._active_orders) > 0
    
    def get_statistics(self) -> dict:
        """
        Get order tracking statistics.
        
        Returns:
            Dictionary with statistics
        """
        total_orders = len(self._orders)
        active_orders = len(self._active_orders)
        history_orders = len(self._order_history)
        
        filled_orders = sum(1 for o in self._orders.values() if o.is_filled())
        partially_filled = sum(1 for o in self._orders.values() if o.is_partially_filled())
        rejected_orders = sum(1 for o in self._orders.values() if o.status == OrderStatus.REJECTED)
        cancelled_orders = sum(1 for o in self._orders.values() if o.status == OrderStatus.CANCELLED)
        
        return {
            "total_orders": total_orders,
            "active_orders": active_orders,
            "history_orders": history_orders,
            "filled_orders": filled_orders,
            "partially_filled_orders": partially_filled,
            "rejected_orders": rejected_orders,
            "cancelled_orders": cancelled_orders
        }
    
    def _add_to_history(self, order: TrackedOrder):
        """Add order to history and maintain size limit."""
        self._order_history.append(order)
        
        # Trim history if needed
        if len(self._order_history) > self.max_history:
            self._order_history = self._order_history[-self.max_history:]

# Made with Bob
