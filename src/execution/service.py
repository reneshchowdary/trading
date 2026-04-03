"""
Order Execution Service.
Orchestrates order execution, position management, and safety controls.
"""
import time
from typing import Optional
from datetime import datetime
from dhanhq import dhanhq, DhanContext
from src.utils.logger import StructuredLogger
from src.utils.config import Config
from src.execution.order_types import OrderRequest, OrderResponse, OrderInfo
from src.execution.order_validator import OrderValidator
from src.execution.order_executor import OrderExecutor
from src.execution.position_manager import PositionManager
from src.execution.order_tracker import OrderTracker
from src.execution.safety_controls import SafetyControls, SafetyLimits


class ExecutionService:
    """
    Order Execution Service.
    
    Provides unified interface for:
    - Order placement with validation
    - Position tracking
    - Order lifecycle management
    - Safety controls and risk management
    """
    
    def __init__(
        self,
        config: Config,
        logger: StructuredLogger,
        dry_run: bool = True,
        safety_limits: Optional[SafetyLimits] = None
    ):
        """
        Initialize execution service.
        
        Args:
            config: Configuration instance
            logger: Structured logger instance
            dry_run: If True, simulate orders without execution
            safety_limits: Optional safety limits configuration
        """
        self.config = config
        self.logger = logger
        self.module_name = "ExecutionService"
        self.dry_run = dry_run
        
        # Initialize components
        self.validator = OrderValidator(logger)
        self.executor = OrderExecutor(
            client_id=config.dhan_client_id,
            access_token=config.dhan_access_token,
            logger=logger,
            validator=self.validator,
            dry_run=dry_run
        )
        self.position_manager = PositionManager(
            client_id=config.dhan_client_id,
            access_token=config.dhan_access_token,
            logger=logger
        )
        self.order_tracker = OrderTracker(
            client_id=config.dhan_client_id,
            access_token=config.dhan_access_token,
            logger=logger
        )
        
        # Initialize safety controls
        limits = safety_limits or SafetyLimits()
        self.safety_controls = SafetyControls(limits, logger)
        
        # Service state
        self._running = False
        self._last_refresh: Optional[datetime] = None
        
        mode = "DRY-RUN" if dry_run else "LIVE"
        self.logger.info(
            self.module_name,
            f"ExecutionService initialized in {mode} mode"
        )
    
    def start(self):
        """Start the execution service."""
        if self._running:
            self.logger.warning(self.module_name, "Service already running")
            return
        
        self._running = True
        self.logger.info(self.module_name, "Execution service started")
        
        # Initial refresh
        self.refresh_state()
    
    def stop(self):
        """Stop the execution service."""
        if not self._running:
            return
        
        self._running = False
        self.logger.info(self.module_name, "Execution service stopped")
    
    def refresh_state(self):
        """Refresh positions, orders, and fund limits."""
        try:
            self.logger.debug(self.module_name, "Refreshing state")
            
            # Refresh positions
            self.position_manager.refresh_positions()
            
            # Refresh holdings
            self.position_manager.refresh_holdings()
            
            # Refresh fund limits
            self.position_manager.refresh_fund_limits()
            
            # Refresh orders
            self.order_tracker.refresh_all_orders()
            
            # Update daily stats
            portfolio = self.position_manager.get_portfolio_summary()
            self.safety_controls.update_daily_stats(
                realized_pnl=portfolio.get("total_realized_pnl", 0.0),
                unrealized_pnl=portfolio.get("total_unrealized_pnl", 0.0)
            )
            
            self._last_refresh = datetime.now()
            
            self.logger.info(self.module_name, "State refreshed successfully")
            
        except Exception as e:
            self.logger.error(self.module_name, "Failed to refresh state", e)
    
    def place_order(
        self,
        order: OrderRequest,
        skip_safety_checks: bool = False
    ) -> OrderResponse:
        """
        Place an order with full validation and safety checks.
        
        Args:
            order: Order request
            skip_safety_checks: If True, skip safety control checks
            
        Returns:
            OrderResponse with result
        """
        try:
            # Check if service is running
            if not self._running:
                return OrderResponse(
                    order_id=None,
                    status="failure",
                    remarks="Execution service not running",
                    raw_response={},
                    timestamp=datetime.now()
                )
            
            # Get current state
            available_funds = self.position_manager.get_available_funds()
            position_count = len(self.position_manager.get_all_positions())
            portfolio = self.position_manager.get_portfolio_summary()
            current_pnl = portfolio.get("total_realized_pnl", 0.0) + portfolio.get("total_unrealized_pnl", 0.0)
            
            # Calculate order value
            order_value = order.quantity * order.price if order.price > 0 else 0
            
            # Safety checks
            if not skip_safety_checks:
                can_place, reason = self.safety_controls.can_place_order(
                    order_value=order_value,
                    position_count=position_count,
                    current_pnl=current_pnl
                )
                
                if not can_place:
                    self.logger.warning(
                        self.module_name,
                        f"Order rejected by safety controls: {reason}"
                    )
                    return OrderResponse(
                        order_id=None,
                        status="failure",
                        remarks=f"Safety control: {reason}",
                        raw_response={},
                        timestamp=datetime.now()
                    )
            
            # Place order
            response = self.executor.place_order(
                order=order,
                available_funds=available_funds
            )
            
            # Track order if successful
            if response.is_successful() and response.order_id:
                # Fetch order info to track
                order_info = self.executor.get_order_status(response.order_id)
                if order_info:
                    self.order_tracker.track_order(order_info)
                self.safety_controls.record_order()
                
                self.logger.info(
                    self.module_name,
                    f"Order placed successfully: {response.order_id}"
                )
            
            return response
            
        except Exception as e:
            self.logger.error(self.module_name, "Failed to place order", e)
            return OrderResponse(
                order_id=None,
                status="failure",
                remarks=f"Exception: {str(e)}",
                raw_response={},
                timestamp=datetime.now()
            )
    
    def modify_order(
        self,
        order_id: str,
        quantity: Optional[int] = None,
        price: Optional[float] = None,
        trigger_price: Optional[float] = None,
        order_type: Optional[str] = None,
        validity: Optional[str] = None
    ) -> OrderResponse:
        """
        Modify an existing order.
        
        Args:
            order_id: Order ID to modify
            quantity: New quantity (optional)
            price: New price (optional)
            trigger_price: New trigger price (optional)
            order_type: New order type (optional)
            validity: New validity (optional)
            
        Returns:
            OrderResponse with result
        """
        try:
            if not self._running:
                return OrderResponse(
                    order_id=None,
                    status="failure",
                    remarks="Execution service not running",
                    raw_response={},
                    timestamp=datetime.now()
                )
            
            response = self.executor.modify_order(
                order_id=order_id,
                new_quantity=quantity,
                new_price=price,
                new_trigger_price=trigger_price,
                new_order_type=order_type,
                new_validity=validity
            )
            
            # Update tracking
            if response.is_successful():
                self.order_tracker.update_order(order_id)
            
            return response
            
        except Exception as e:
            self.logger.error(self.module_name, "Failed to modify order", e)
            return OrderResponse(
                order_id=None,
                status="failure",
                remarks=f"Exception: {str(e)}",
                raw_response={},
                timestamp=datetime.now()
            )
    
    def cancel_order(self, order_id: str) -> OrderResponse:
        """
        Cancel an order.
        
        Args:
            order_id: Order ID to cancel
            
        Returns:
            OrderResponse with result
        """
        try:
            if not self._running:
                return OrderResponse(
                    order_id=None,
                    status="failure",
                    remarks="Execution service not running",
                    raw_response={},
                    timestamp=datetime.now()
                )
            
            response = self.executor.cancel_order(order_id)
            
            # Update tracking
            if response.is_successful():
                self.order_tracker.update_order(order_id)
            
            return response
            
        except Exception as e:
            self.logger.error(self.module_name, "Failed to cancel order", e)
            return OrderResponse(
                order_id=None,
                status="failure",
                remarks=f"Exception: {str(e)}",
                raw_response={},
                timestamp=datetime.now()
            )
    
    def get_order_status(self, order_id: str) -> Optional[OrderInfo]:
        """
        Get order status.
        
        Args:
            order_id: Order ID
            
        Returns:
            OrderInfo or None
        """
        return self.executor.get_order_status(order_id)
    
    def engage_kill_switch(self, reason: str):
        """
        Engage kill switch to halt all trading.
        
        Args:
            reason: Reason for engaging kill switch
        """
        self.safety_controls.engage_kill_switch(reason)
    
    def disengage_kill_switch(self):
        """Disengage kill switch to resume trading."""
        self.safety_controls.disengage_kill_switch()
    
    def get_service_status(self) -> dict:
        """
        Get comprehensive service status.
        
        Returns:
            Dictionary with service status
        """
        portfolio = self.position_manager.get_portfolio_summary()
        order_stats = self.order_tracker.get_statistics()
        safety_summary = self.safety_controls.get_summary()
        
        return {
            "running": self._running,
            "dry_run": self.dry_run,
            "last_refresh": self._last_refresh.isoformat() if self._last_refresh else None,
            "portfolio": portfolio,
            "orders": order_stats,
            "safety": safety_summary
        }
    
    def run_monitoring_loop(self, interval: int = 60):
        """
        Run continuous monitoring loop.
        
        Args:
            interval: Refresh interval in seconds
        """
        self.logger.info(
            self.module_name,
            f"Starting monitoring loop (interval: {interval}s)"
        )
        
        self.start()
        
        try:
            while self._running:
                # Refresh state
                self.refresh_state()
                
                # Update active orders
                self.order_tracker.update_all_active_orders()
                
                # Log status
                status = self.get_service_status()
                self.logger.info(
                    self.module_name,
                    f"Status: positions={status['portfolio']['total_positions']}, "
                    f"active_orders={status['orders']['active_orders']}, "
                    f"pnl={status['portfolio']['total_realized_pnl'] + status['portfolio']['total_unrealized_pnl']:.2f}"
                )
                
                # Sleep
                time.sleep(interval)
                
        except KeyboardInterrupt:
            self.logger.info(self.module_name, "Monitoring loop interrupted")
        except Exception as e:
            self.logger.error(self.module_name, "Monitoring loop error", e)
        finally:
            self.stop()


def main():
    """Main entry point for execution service."""
    import os
    
    # Initialize
    config = Config(
        dhan_client_id=os.getenv("DHAN_CLIENT_ID", ""),
        dhan_access_token=os.getenv("DHAN_ACCESS_TOKEN", "")
    )
    logger = StructuredLogger("ExecutionService", "logs/execution.log")
    
    # Create service in dry-run mode
    service = ExecutionService(
        config=config,
        logger=logger,
        dry_run=True
    )
    
    # Run monitoring loop
    service.run_monitoring_loop(interval=60)


if __name__ == "__main__":
    main()

# Made with Bob
