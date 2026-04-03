"""
Execution safety controls and risk management.
Implements kill switch, position limits, daily loss limits, and duplicate order prevention.
"""
from typing import Optional, Dict, Set, Tuple
from dataclasses import dataclass
from datetime import datetime, date
from enum import Enum
from src.utils.logger import StructuredLogger


class SafetyStatus(Enum):
    """Safety control status."""
    ACTIVE = "ACTIVE"
    KILL_SWITCH_ENGAGED = "KILL_SWITCH_ENGAGED"
    DAILY_LOSS_LIMIT_BREACHED = "DAILY_LOSS_LIMIT_BREACHED"
    POSITION_LIMIT_BREACHED = "POSITION_LIMIT_BREACHED"
    ORDER_VALUE_LIMIT_BREACHED = "ORDER_VALUE_LIMIT_BREACHED"


@dataclass
class SafetyLimits:
    """Safety limit configuration."""
    
    # Daily loss limit (absolute value)
    max_daily_loss: float = 10000.0
    
    # Maximum position value per security
    max_position_value: float = 100000.0
    
    # Maximum total portfolio value
    max_portfolio_value: float = 500000.0
    
    # Maximum order value
    max_order_value: float = 50000.0
    
    # Maximum number of positions
    max_positions: int = 10
    
    # Maximum orders per day
    max_orders_per_day: int = 100


@dataclass
class DailyStats:
    """Daily trading statistics."""
    
    date: date
    total_orders: int = 0
    realized_pnl: float = 0.0
    unrealized_pnl: float = 0.0
    total_pnl: float = 0.0
    max_drawdown: float = 0.0
    
    def update_pnl(self, realized: float, unrealized: float):
        """Update P&L statistics."""
        self.realized_pnl = realized
        self.unrealized_pnl = unrealized
        self.total_pnl = realized + unrealized
        
        # Track max drawdown
        if self.total_pnl < self.max_drawdown:
            self.max_drawdown = self.total_pnl
    
    def increment_orders(self):
        """Increment order count."""
        self.total_orders += 1


class SafetyControls:
    """
    Execution safety controls and risk management.
    
    Provides:
    - Kill switch to halt all trading
    - Daily loss limits
    - Position size limits
    - Order value limits
    - Order count limits
    """
    
    def __init__(
        self,
        limits: SafetyLimits,
        logger: StructuredLogger
    ):
        """
        Initialize safety controls.
        
        Args:
            limits: Safety limit configuration
            logger: Structured logger instance
        """
        self.limits = limits
        self.logger = logger
        self.module_name = "SafetyControls"
        
        # Kill switch state
        self._kill_switch_engaged = False
        self._kill_switch_reason: Optional[str] = None
        self._kill_switch_timestamp: Optional[datetime] = None
        
        # Daily statistics
        self._daily_stats = DailyStats(date=date.today())
        
        # Status
        self._status = SafetyStatus.ACTIVE
        
        self.logger.info(
            self.module_name,
            f"SafetyControls initialized with limits: "
            f"max_daily_loss={limits.max_daily_loss}, "
            f"max_position_value={limits.max_position_value}, "
            f"max_order_value={limits.max_order_value}"
        )
    
    def engage_kill_switch(self, reason: str):
        """
        Engage kill switch to halt all trading.
        
        Args:
            reason: Reason for engaging kill switch
        """
        if not self._kill_switch_engaged:
            self._kill_switch_engaged = True
            self._kill_switch_reason = reason
            self._kill_switch_timestamp = datetime.now()
            self._status = SafetyStatus.KILL_SWITCH_ENGAGED
            
            self.logger.critical(
                self.module_name,
                f"KILL SWITCH ENGAGED: {reason}"
            )
    
    def disengage_kill_switch(self):
        """Disengage kill switch to resume trading."""
        if self._kill_switch_engaged:
            self._kill_switch_engaged = False
            self._kill_switch_reason = None
            self._kill_switch_timestamp = None
            self._status = SafetyStatus.ACTIVE
            
            self.logger.warning(
                self.module_name,
                "Kill switch disengaged - trading resumed"
            )
    
    def is_kill_switch_engaged(self) -> bool:
        """Check if kill switch is engaged."""
        return self._kill_switch_engaged
    
    def get_kill_switch_info(self) -> dict:
        """Get kill switch information."""
        return {
            "engaged": self._kill_switch_engaged,
            "reason": self._kill_switch_reason,
            "timestamp": self._kill_switch_timestamp
        }
    
    def check_daily_loss_limit(self, current_pnl: float) -> bool:
        """
        Check if daily loss limit is breached.
        
        Args:
            current_pnl: Current day's P&L
            
        Returns:
            True if within limits
        """
        if current_pnl < -self.limits.max_daily_loss:
            self._status = SafetyStatus.DAILY_LOSS_LIMIT_BREACHED
            self.engage_kill_switch(
                f"Daily loss limit breached: {current_pnl:.2f} < -{self.limits.max_daily_loss:.2f}"
            )
            return False
        return True
    
    def check_position_limit(
        self,
        security_id: str,
        position_value: float
    ) -> bool:
        """
        Check if position value limit is breached.
        
        Args:
            security_id: Security ID
            position_value: Position value
            
        Returns:
            True if within limits
        """
        if abs(position_value) > self.limits.max_position_value:
            self.logger.error(
                self.module_name,
                f"Position limit breached for {security_id}: "
                f"{abs(position_value):.2f} > {self.limits.max_position_value:.2f}"
            )
            self._status = SafetyStatus.POSITION_LIMIT_BREACHED
            return False
        return True
    
    def check_portfolio_limit(self, total_portfolio_value: float) -> bool:
        """
        Check if total portfolio value limit is breached.
        
        Args:
            total_portfolio_value: Total portfolio value
            
        Returns:
            True if within limits
        """
        if abs(total_portfolio_value) > self.limits.max_portfolio_value:
            self.logger.error(
                self.module_name,
                f"Portfolio limit breached: "
                f"{abs(total_portfolio_value):.2f} > {self.limits.max_portfolio_value:.2f}"
            )
            return False
        return True
    
    def check_order_value_limit(self, order_value: float) -> bool:
        """
        Check if order value limit is breached.
        
        Args:
            order_value: Order value
            
        Returns:
            True if within limits
        """
        if order_value > self.limits.max_order_value:
            self.logger.error(
                self.module_name,
                f"Order value limit breached: "
                f"{order_value:.2f} > {self.limits.max_order_value:.2f}"
            )
            self._status = SafetyStatus.ORDER_VALUE_LIMIT_BREACHED
            return False
        return True
    
    def check_position_count_limit(self, position_count: int) -> bool:
        """
        Check if position count limit is breached.
        
        Args:
            position_count: Number of positions
            
        Returns:
            True if within limits
        """
        if position_count >= self.limits.max_positions:
            self.logger.error(
                self.module_name,
                f"Position count limit breached: "
                f"{position_count} >= {self.limits.max_positions}"
            )
            return False
        return True
    
    def check_order_count_limit(self) -> bool:
        """
        Check if daily order count limit is breached.
        
        Returns:
            True if within limits
        """
        if self._daily_stats.total_orders >= self.limits.max_orders_per_day:
            self.logger.error(
                self.module_name,
                f"Daily order count limit breached: "
                f"{self._daily_stats.total_orders} >= {self.limits.max_orders_per_day}"
            )
            return False
        return True
    
    def can_place_order(
        self,
        order_value: float,
        position_count: int,
        current_pnl: float
    ) -> tuple[bool, Optional[str]]:
        """
        Check if order can be placed based on all safety controls.
        
        Args:
            order_value: Order value
            position_count: Current position count
            current_pnl: Current day's P&L
            
        Returns:
            (can_place, reason) tuple
        """
        # Check kill switch
        if self._kill_switch_engaged:
            return False, f"Kill switch engaged: {self._kill_switch_reason}"
        
        # Check daily loss limit
        if not self.check_daily_loss_limit(current_pnl):
            return False, "Daily loss limit breached"
        
        # Check order value limit
        if not self.check_order_value_limit(order_value):
            return False, "Order value limit breached"
        
        # Check position count limit
        if not self.check_position_count_limit(position_count):
            return False, "Position count limit breached"
        
        # Check order count limit
        if not self.check_order_count_limit():
            return False, "Daily order count limit breached"
        
        return True, None
    
    def check_duplicate_order(
        self,
        security_id: str,
        transaction_type: str,
        has_position: bool,
        has_pending_buy: bool,
        has_pending_sell: bool
    ) -> Tuple[bool, Optional[str]]:
        """
        Check for duplicate order conditions.
        
        Prevents:
        - BUY if position already exists
        - BUY if pending BUY order exists
        - SELL if no position exists
        - SELL if pending SELL order exists
        
        Args:
            security_id: Security ID
            transaction_type: BUY or SELL
            has_position: Whether position exists
            has_pending_buy: Whether pending BUY order exists
            has_pending_sell: Whether pending SELL order exists
            
        Returns:
            (is_allowed, reason) tuple
        """
        if transaction_type == "BUY":
            if has_position:
                reason = f"DUPLICATE_BLOCKED: Position already exists for {security_id}"
                self.logger.warning(self.module_name, reason)
                return False, reason
            
            if has_pending_buy:
                reason = f"DUPLICATE_BLOCKED: Pending BUY order exists for {security_id}"
                self.logger.warning(self.module_name, reason)
                return False, reason
        
        elif transaction_type == "SELL":
            if not has_position:
                reason = f"DUPLICATE_BLOCKED: No position to sell for {security_id}"
                self.logger.warning(self.module_name, reason)
                return False, reason
            
            if has_pending_sell:
                reason = f"DUPLICATE_BLOCKED: Pending SELL order exists for {security_id}"
                self.logger.warning(self.module_name, reason)
                return False, reason
        
        return True, None
    
    def update_daily_stats(self, realized_pnl: float, unrealized_pnl: float):
        """
        Update daily statistics.
        
        Args:
            realized_pnl: Realized P&L
            unrealized_pnl: Unrealized P&L
        """
        # Reset stats if new day
        today = date.today()
        if self._daily_stats.date != today:
            self._daily_stats = DailyStats(date=today)
            self.logger.info(
                self.module_name,
                f"Daily stats reset for {today}"
            )
        
        self._daily_stats.update_pnl(realized_pnl, unrealized_pnl)
        
        # Check daily loss limit
        self.check_daily_loss_limit(self._daily_stats.total_pnl)
    
    def record_order(self):
        """Record an order placement."""
        # Reset stats if new day
        today = date.today()
        if self._daily_stats.date != today:
            self._daily_stats = DailyStats(date=today)
        
        self._daily_stats.increment_orders()
    
    def get_daily_stats(self) -> DailyStats:
        """Get current daily statistics."""
        return self._daily_stats
    
    def get_status(self) -> SafetyStatus:
        """Get current safety status."""
        return self._status
    
    def get_limits(self) -> SafetyLimits:
        """Get configured limits."""
        return self.limits
    
    def get_summary(self) -> dict:
        """
        Get safety controls summary.
        
        Returns:
            Dictionary with safety control information
        """
        return {
            "status": self._status.value,
            "kill_switch": {
                "engaged": self._kill_switch_engaged,
                "reason": self._kill_switch_reason,
                "timestamp": self._kill_switch_timestamp
            },
            "daily_stats": {
                "date": self._daily_stats.date.isoformat(),
                "total_orders": self._daily_stats.total_orders,
                "realized_pnl": self._daily_stats.realized_pnl,
                "unrealized_pnl": self._daily_stats.unrealized_pnl,
                "total_pnl": self._daily_stats.total_pnl,
                "max_drawdown": self._daily_stats.max_drawdown
            },
            "limits": {
                "max_daily_loss": self.limits.max_daily_loss,
                "max_position_value": self.limits.max_position_value,
                "max_portfolio_value": self.limits.max_portfolio_value,
                "max_order_value": self.limits.max_order_value,
                "max_positions": self.limits.max_positions,
                "max_orders_per_day": self.limits.max_orders_per_day
            }
        }

# Made with Bob
