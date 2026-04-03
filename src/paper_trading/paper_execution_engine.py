"""
Paper execution engine.

Simulates order execution on live market data without real broker interaction.
"""
import uuid
from datetime import datetime
from typing import Optional, Tuple
from src.paper_trading.virtual_order import VirtualOrder, VirtualOrderType, VirtualOrderStatus
from src.paper_trading.virtual_position import VirtualPosition
from src.options.options_types import OptionsSpread
from src.backtesting.options_pricing import SimplifiedOptionPricer
from src.utils.logger import StructuredLogger


class PaperExecutionEngine:
    """
    Simulates trade execution for paper trading.
    
    Responsibilities:
    - Create virtual orders
    - Simulate immediate fills with realistic pricing
    - Apply transaction costs and slippage
    - Track order history
    """
    
    def __init__(
        self,
        pricer: SimplifiedOptionPricer,
        logger: StructuredLogger,
        transaction_cost_per_trade: float = 100.0,  # Fixed cost per trade
        slippage_pct: float = 0.5  # 0.5% slippage
    ):
        """
        Initialize paper execution engine.
        
        Args:
            pricer: Options pricing model
            logger: Structured logger
            transaction_cost_per_trade: Fixed transaction cost per trade (INR)
            slippage_pct: Slippage percentage (e.g., 0.5 for 0.5%)
        """
        self.pricer = pricer
        self.logger = logger
        self.module_name = "PaperExecution"
        
        self.transaction_cost_per_trade = transaction_cost_per_trade
        self.slippage_pct = slippage_pct
        
        # Order tracking
        self.order_history = []
        self.order_counter = 0
        
        self.logger.info(
            self.module_name,
            f"Paper execution engine initialized: "
            f"transaction_cost=₹{transaction_cost_per_trade:.2f}, "
            f"slippage={slippage_pct}%"
        )
    
    def create_entry_order(
        self,
        spread: OptionsSpread,
        spot_price: float,
        current_time: datetime,
        signal_id: Optional[str] = None
    ) -> VirtualOrder:
        """
        Create virtual order to enter spread position.
        
        Args:
            spread: Options spread to enter
            spot_price: Current spot price
            current_time: Current time
            signal_id: Signal ID that triggered entry
            
        Returns:
            VirtualOrder
        """
        order_id = self._generate_order_id()
        
        order = VirtualOrder(
            order_id=order_id,
            order_type=VirtualOrderType.ENTER_SPREAD,
            spread=spread,
            spot_price=spot_price,
            created_at=current_time,
            signal_id=signal_id,
            notes=f"Enter {spread.direction.value} spread"
        )
        
        self.logger.info(
            self.module_name,
            f"Created entry order {order_id}: {spread.spread_type.value} "
            f"@ spot ₹{spot_price:.2f}"
        )
        
        return order
    
    def create_exit_order(
        self,
        spread: OptionsSpread,
        spot_price: float,
        current_time: datetime,
        exit_reason: str = "",
        signal_id: Optional[str] = None
    ) -> VirtualOrder:
        """
        Create virtual order to exit spread position.
        
        Args:
            spread: Options spread to exit
            spot_price: Current spot price
            current_time: Current time
            exit_reason: Reason for exit
            signal_id: Signal ID that triggered exit
            
        Returns:
            VirtualOrder
        """
        order_id = self._generate_order_id()
        
        order = VirtualOrder(
            order_id=order_id,
            order_type=VirtualOrderType.EXIT_SPREAD,
            spread=spread,
            spot_price=spot_price,
            created_at=current_time,
            signal_id=signal_id,
            notes=f"Exit {spread.direction.value} spread: {exit_reason}"
        )
        
        self.logger.info(
            self.module_name,
            f"Created exit order {order_id}: {spread.spread_type.value} "
            f"@ spot ₹{spot_price:.2f} (reason: {exit_reason})"
        )
        
        return order
    
    def execute_entry_order(
        self,
        order: VirtualOrder,
        current_time: datetime
    ) -> Tuple[bool, str, Optional[float]]:
        """
        Execute entry order (simulate fill).
        
        Args:
            order: Virtual order to execute
            current_time: Current time
            
        Returns:
            (success, message, filled_price) tuple
        """
        if order.order_type != VirtualOrderType.ENTER_SPREAD:
            error = f"Order {order.order_id} is not an entry order"
            self.logger.error(self.module_name, error)
            order.reject(error)
            self.order_history.append(order)
            return False, error, None
        
        # Estimate entry credit using pricer
        entry_credit = self.pricer.estimate_entry_credit(
            order.spread,
            order.spot_price,
            current_time
        )
        
        # Apply slippage (worse fill on entry = lower credit)
        slippage_amount = entry_credit * (self.slippage_pct / 100.0)
        filled_credit = entry_credit - slippage_amount
        
        # Validate credit
        if filled_credit <= 0:
            error = f"Invalid entry credit: ₹{filled_credit:.2f} <= 0"
            self.logger.warning(self.module_name, error)
            order.reject(error)
            self.order_history.append(order)
            return False, error, None
        
        # Fill order
        order.fill(
            filled_price=filled_credit,
            filled_at=current_time,
            transaction_cost=self.transaction_cost_per_trade,
            slippage=slippage_amount
        )
        
        self.order_history.append(order)
        
        self.logger.info(
            self.module_name,
            f"✅ Entry order {order.order_id} FILLED: "
            f"credit=₹{filled_credit:.2f} "
            f"(estimated=₹{entry_credit:.2f}, slippage=₹{slippage_amount:.2f}, "
            f"cost=₹{self.transaction_cost_per_trade:.2f})"
        )
        
        return True, "Order filled", filled_credit
    
    def execute_exit_order(
        self,
        order: VirtualOrder,
        current_time: datetime
    ) -> Tuple[bool, str, Optional[float]]:
        """
        Execute exit order (simulate fill).
        
        Args:
            order: Virtual order to execute
            current_time: Current time
            
        Returns:
            (success, message, filled_price) tuple
        """
        if order.order_type != VirtualOrderType.EXIT_SPREAD:
            error = f"Order {order.order_id} is not an exit order"
            self.logger.error(self.module_name, error)
            order.reject(error)
            self.order_history.append(order)
            return False, error, None
        
        # Estimate exit debit using pricer
        exit_debit = self.pricer.estimate_spread_value(
            order.spread,
            order.spot_price,
            current_time
        )
        
        # Apply slippage (worse fill on exit = higher debit)
        slippage_amount = exit_debit * (self.slippage_pct / 100.0)
        filled_debit = exit_debit + slippage_amount
        
        # Fill order
        order.fill(
            filled_price=filled_debit,
            filled_at=current_time,
            transaction_cost=self.transaction_cost_per_trade,
            slippage=slippage_amount
        )
        
        self.order_history.append(order)
        
        self.logger.info(
            self.module_name,
            f"✅ Exit order {order.order_id} FILLED: "
            f"debit=₹{filled_debit:.2f} "
            f"(estimated=₹{exit_debit:.2f}, slippage=₹{slippage_amount:.2f}, "
            f"cost=₹{self.transaction_cost_per_trade:.2f})"
        )
        
        return True, "Order filled", filled_debit
    
    def _generate_order_id(self) -> str:
        """Generate unique order ID."""
        self.order_counter += 1
        return f"PAPER_{datetime.now().strftime('%Y%m%d')}_{self.order_counter:06d}"
    
    def get_order_history(self) -> list:
        """Get all orders."""
        return self.order_history
    
    def get_filled_orders(self) -> list:
        """Get only filled orders."""
        return [o for o in self.order_history if o.is_filled()]
    
    def get_order_statistics(self) -> dict:
        """Get order execution statistics."""
        total_orders = len(self.order_history)
        filled_orders = len(self.get_filled_orders())
        rejected_orders = len([o for o in self.order_history if o.status == VirtualOrderStatus.REJECTED])
        
        return {
            "total_orders": total_orders,
            "filled_orders": filled_orders,
            "rejected_orders": rejected_orders,
            "fill_rate": (filled_orders / total_orders * 100) if total_orders > 0 else 0.0
        }

# Made with Bob
