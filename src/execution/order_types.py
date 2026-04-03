"""
Order type definitions and enumerations.
Provides type-safe order parameters aligned with Dhan API.
"""
from enum import Enum
from dataclasses import dataclass
from typing import Optional
from datetime import datetime


class ExchangeSegment(Enum):
    """Exchange segment enumeration."""
    NSE_EQ = "NSE_EQ"
    NSE_FNO = "NSE_FNO"
    NSE_CURR = "NSE_CURR"
    BSE_EQ = "BSE_EQ"
    BSE_FNO = "BSE_FNO"
    BSE_CURR = "BSE_CURR"
    MCX = "MCX"


class TransactionType(Enum):
    """Transaction type enumeration."""
    BUY = "BUY"
    SELL = "SELL"


class OrderType(Enum):
    """Order type enumeration."""
    MARKET = "MARKET"
    LIMIT = "LIMIT"
    STOP_LOSS = "STOP_LOSS"
    STOP_LOSS_MARKET = "STOP_LOSS_MARKET"


class ProductType(Enum):
    """Product type enumeration."""
    INTRADAY = "INTRADAY"  # MIS - Margin Intraday Square-off
    CNC = "CNC"  # Cash and Carry (Delivery)
    MARGIN = "MARGIN"  # Margin product


class Validity(Enum):
    """Order validity enumeration."""
    DAY = "DAY"
    IOC = "IOC"  # Immediate or Cancel


class OrderStatus(Enum):
    """Order status enumeration."""
    PENDING = "PENDING"
    TRANSIT = "TRANSIT"
    REJECTED = "REJECTED"
    CANCELLED = "CANCELLED"
    TRADED = "TRADED"
    EXPIRED = "EXPIRED"


@dataclass
class OrderRequest:
    """
    Order request container with validation.
    Represents a complete order to be placed.
    """
    
    security_id: str
    exchange_segment: ExchangeSegment
    transaction_type: TransactionType
    quantity: int
    order_type: OrderType
    product_type: ProductType
    price: float = 0.0
    trigger_price: float = 0.0
    disclosed_quantity: int = 0
    after_market_order: bool = False
    validity: Validity = Validity.DAY
    amo_time: Optional[str] = None
    bo_profit_value: float = 0.0
    bo_stop_loss_value: float = 0.0
    correlation_id: Optional[str] = None
    
    def validate(self) -> tuple[bool, Optional[str]]:
        """
        Validate order request parameters.
        
        Returns:
            Tuple of (is_valid, error_message)
        """
        # Quantity validation
        if self.quantity <= 0:
            return False, "Quantity must be positive"
        
        # Price validation for LIMIT orders
        if self.order_type == OrderType.LIMIT and self.price <= 0:
            return False, "LIMIT orders require positive price"
        
        # Trigger price validation for STOP_LOSS orders
        if self.order_type in [OrderType.STOP_LOSS, OrderType.STOP_LOSS_MARKET]:
            if self.trigger_price <= 0:
                return False, "STOP_LOSS orders require positive trigger price"
        
        # Disclosed quantity validation
        if self.disclosed_quantity < 0:
            return False, "Disclosed quantity cannot be negative"
        
        if self.disclosed_quantity > self.quantity:
            return False, "Disclosed quantity cannot exceed total quantity"
        
        return True, None
    
    def to_dhan_params(self) -> dict:
        """
        Convert to Dhan API parameters.
        
        Returns:
            Dictionary of parameters for Dhan place_order API
        """
        params = {
            "security_id": self.security_id,
            "exchange_segment": self.exchange_segment.value,
            "transaction_type": self.transaction_type.value,
            "quantity": self.quantity,
            "order_type": self.order_type.value,
            "product_type": self.product_type.value,
            "price": self.price,
            "validity": self.validity.value
        }
        
        # Add optional parameters if set
        if self.trigger_price > 0:
            params["trigger_price"] = self.trigger_price
        
        if self.disclosed_quantity > 0:
            params["disclosed_quantity"] = self.disclosed_quantity
        
        if self.after_market_order:
            params["after_market_order"] = True
            if self.amo_time:
                params["amo_time"] = self.amo_time
        
        if self.bo_profit_value > 0:
            params["bo_profit_value"] = self.bo_profit_value
        
        if self.bo_stop_loss_value > 0:
            params["bo_stop_loss_value"] = self.bo_stop_loss_value
        
        if self.correlation_id:
            params["correlation_id"] = self.correlation_id
        
        return params


@dataclass
class OrderResponse:
    """
    Order response from broker.
    Represents the result of an order placement.
    """
    
    order_id: Optional[str]
    status: str
    remarks: str
    raw_response: dict
    timestamp: datetime
    
    def is_successful(self) -> bool:
        """Check if order was placed successfully."""
        return self.status == "success" and self.order_id is not None
    
    def is_rejected(self) -> bool:
        """Check if order was rejected."""
        return self.status == "failure" or "reject" in self.remarks.lower()


@dataclass
class OrderInfo:
    """
    Order information from broker.
    Represents current state of an order.
    """
    
    order_id: str
    correlation_id: Optional[str]
    order_status: str
    transaction_type: str
    exchange_segment: str
    product_type: str
    order_type: str
    validity: str
    security_id: str
    quantity: int
    disclosed_quantity: int
    price: float
    trigger_price: float
    traded_quantity: int
    remaining_quantity: int
    average_price: float
    order_timestamp: Optional[datetime]
    exchange_timestamp: Optional[datetime]
    rejection_reason: Optional[str]
    raw_data: dict
    
    @classmethod
    def from_dhan_response(cls, data: dict) -> "OrderInfo":
        """
        Create OrderInfo from Dhan API response.
        
        Args:
            data: Order data from Dhan API
            
        Returns:
            OrderInfo instance
        """
        return cls(
            order_id=data.get("orderId", ""),
            correlation_id=data.get("correlationId"),
            order_status=data.get("orderStatus", ""),
            transaction_type=data.get("transactionType", ""),
            exchange_segment=data.get("exchangeSegment", ""),
            product_type=data.get("productType", ""),
            order_type=data.get("orderType", ""),
            validity=data.get("validity", ""),
            security_id=data.get("securityId", ""),
            quantity=int(data.get("quantity", 0)),
            disclosed_quantity=int(data.get("disclosedQuantity", 0)),
            price=float(data.get("price", 0)),
            trigger_price=float(data.get("triggerPrice", 0)),
            traded_quantity=int(data.get("tradedQuantity", 0)),
            remaining_quantity=int(data.get("quantity", 0)) - int(data.get("tradedQuantity", 0)),
            average_price=float(data.get("averagePrice", 0)),
            order_timestamp=None,  # Parse if available
            exchange_timestamp=None,  # Parse if available
            rejection_reason=data.get("rejectionReason"),
            raw_data=data
        )
    
    def is_pending(self) -> bool:
        """Check if order is pending."""
        return self.order_status in ["PENDING", "TRANSIT"]
    
    def is_completed(self) -> bool:
        """Check if order is fully executed."""
        return self.order_status == "TRADED" and self.remaining_quantity == 0
    
    def is_rejected(self) -> bool:
        """Check if order was rejected."""
        return self.order_status == "REJECTED"
    
    def is_cancelled(self) -> bool:
        """Check if order was cancelled."""
        return self.order_status == "CANCELLED"

# Made with Bob
