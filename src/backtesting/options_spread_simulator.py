"""
Options spread simulator for backtesting.

Simulates options spread trades with P&L tracking.
"""
from typing import Optional, List
from datetime import datetime
from dataclasses import dataclass, field
from src.options.options_types import OptionsSpread, SpreadPosition
from src.backtesting.options_pricing import SimplifiedOptionPricer
from src.utils.logger import StructuredLogger


@dataclass
class SimulatedSpreadTrade:
    """
    Represents a simulated options spread trade.
    """
    
    spread: OptionsSpread
    entry_time: datetime
    entry_credit: float
    entry_spot_price: float
    quantity: int = 1  # Number of lots traded
    
    # Exit details
    exit_time: Optional[datetime] = None
    exit_debit: Optional[float] = None
    exit_spot_price: Optional[float] = None
    exit_reason: Optional[str] = None
    
    # P&L tracking
    unrealized_pnl: Optional[float] = None
    realized_pnl: Optional[float] = None
    
    # Position tracking
    is_open: bool = True
    
    def get_max_loss(self) -> float:
        """
        Calculate maximum possible loss for this spread.
        
        For credit spreads:
        Max Loss = Spread Width - Entry Credit
        
        Returns:
            Maximum loss amount
        """
        spread_width = abs(self.spread.short_leg.strike - self.spread.long_leg.strike)
        max_loss = spread_width - self.entry_credit
        return max_loss
    
    def close_trade(
        self,
        exit_time: datetime,
        exit_debit: float,
        exit_spot_price: float,
        reason: str
    ):
        """Close the trade and calculate realized P&L."""
        self.exit_time = exit_time
        self.exit_debit = exit_debit
        self.exit_spot_price = exit_spot_price
        self.exit_reason = reason
        # P&L per lot, scaled by quantity
        self.realized_pnl = (self.entry_credit - exit_debit) * self.quantity
        
        # CRITICAL: Validate P&L doesn't exceed max loss
        max_loss = self.get_max_loss() * self.quantity
        if self.realized_pnl < -max_loss:
            # Cap loss at max loss (should not happen with correct pricing)
            self.realized_pnl = -max_loss
        
        self.is_open = False
    
    def update_unrealized_pnl(self, current_debit: float):
        """Update unrealized P&L."""
        # P&L per lot, scaled by quantity
        self.unrealized_pnl = (self.entry_credit - current_debit) * self.quantity
        
        # CRITICAL: Validate P&L doesn't exceed max loss
        max_loss = self.get_max_loss() * self.quantity
        if self.unrealized_pnl < -max_loss:
            # Cap loss at max loss
            self.unrealized_pnl = -max_loss
    
    def get_pnl_percent(self) -> Optional[float]:
        """
        Get P&L as percentage of maximum loss.
        
        CORRECT FORMULA: P&L / Max Loss * 100
        NOT: P&L / Entry Credit * 100
        
        This ensures percentage is meaningful for risk assessment.
        Max profit = +100% (keep full credit)
        Max loss = -100% (lose spread width - credit)
        
        Returns:
            P&L percentage relative to max loss
        """
        max_loss = self.get_max_loss()
        
        # Handle edge case
        if max_loss == 0:
            return 0.0
        
        if self.realized_pnl is not None:
            # For profits, show as % of entry credit (more intuitive)
            # For losses, show as % of max loss (risk-based)
            if self.realized_pnl >= 0:
                return (self.realized_pnl / self.entry_credit) * 100 if self.entry_credit > 0 else 0.0
            else:
                return (self.realized_pnl / max_loss) * 100
        elif self.unrealized_pnl is not None:
            if self.unrealized_pnl >= 0:
                return (self.unrealized_pnl / self.entry_credit) * 100 if self.entry_credit > 0 else 0.0
            else:
                return (self.unrealized_pnl / max_loss) * 100
        return None


class OptionsSpreadSimulator:
    """
    Simulates options spread trading for backtesting.
    
    Tracks spread positions, calculates P&L, and manages trade lifecycle.
    """
    
    def __init__(
        self,
        pricer: SimplifiedOptionPricer,
        profit_target_pct: float = 0.5,
        stop_loss_pct: float = 2.0,
        logger: Optional[StructuredLogger] = None
    ):
        """
        Initialize spread simulator.
        
        Args:
            pricer: Option pricing model
            profit_target_pct: Profit target as % of credit (default: 50%)
            stop_loss_pct: Stop loss as % of credit (default: 200%)
            logger: Structured logger
        """
        self.pricer = pricer
        self.profit_target_pct = profit_target_pct
        self.stop_loss_pct = stop_loss_pct
        self.logger = logger
        self.module_name = "SpreadSimulator"
        
        # Trade tracking
        self.active_trade: Optional[SimulatedSpreadTrade] = None
        self.completed_trades: List[SimulatedSpreadTrade] = []
        self._current_simulation_time: Optional[datetime] = None  # Track simulation time for exit checks
        
        if self.logger:
            self.logger.info(
                self.module_name,
                f"Initialized: profit_target={profit_target_pct*100}%, "
                f"stop_loss={stop_loss_pct*100}%"
            )
    
    def can_enter_trade(self) -> bool:
        """Check if new trade can be entered."""
        return self.active_trade is None
    
    def enter_spread(
        self,
        spread: OptionsSpread,
        entry_time: datetime,
        spot_price: float,
        quantity: int = 1
    ) -> SimulatedSpreadTrade:
        """
        Enter a new spread position.
        
        Args:
            spread: Options spread to enter
            entry_time: Entry timestamp
            spot_price: Spot price at entry
            quantity: Number of lots to trade
            
        Returns:
            SimulatedSpreadTrade
        """
        if not self.can_enter_trade():
            raise ValueError("Cannot enter trade: active trade exists")
        
        # Estimate entry credit per lot
        entry_credit = self.pricer.estimate_entry_credit(
            spread, spot_price, entry_time
        )
        
        # Create trade
        trade = SimulatedSpreadTrade(
            spread=spread,
            entry_time=entry_time,
            entry_credit=entry_credit,
            entry_spot_price=spot_price,
            quantity=quantity
        )
        
        self.active_trade = trade
        
        if self.logger:
            self.logger.info(
                self.module_name,
                f"Spread entered: {spread.spread_type.value} @ ₹{entry_credit:.2f} x {quantity} lots "
                f"(spot={spot_price:.2f})"
            )
        
        return trade
    
    def update_active_trade(
        self,
        current_time: datetime,
        spot_price: float
    ):
        """
        Update P&L for active trade.
        
        Args:
            current_time: Current timestamp
            spot_price: Current spot price
        """
        if self.active_trade is None:
            return
        
        # CRITICAL FIX: Set simulation time for exit condition checks
        self._current_simulation_time = current_time
        
        # Estimate current spread value
        current_debit = self.pricer.estimate_spread_value(
            self.active_trade.spread,
            spot_price,
            current_time
        )
        
        # Update unrealized P&L
        self.active_trade.update_unrealized_pnl(current_debit)
        
        if self.logger:
            self.logger.debug(
                self.module_name,
                f"P&L updated: ₹{self.active_trade.unrealized_pnl:.2f} "
                f"({self.active_trade.get_pnl_percent():.1f}%)"
            )
    
    def check_exit_conditions(self) -> Optional[str]:
        """
        Check if active trade should be exited.
        
        Must be called after update_active_trade() which sets the simulation time.
        
        Returns:
            Exit reason if should exit, None otherwise
        """
        if self.active_trade is None or self.active_trade.unrealized_pnl is None:
            return None
        
        if self._current_simulation_time is None:
            # Fallback for safety, but this should not happen in proper usage
            if self.logger:
                self.logger.warning(
                    self.module_name,
                    "check_exit_conditions called without simulation time set"
                )
            return None
        
        # Check profit target
        profit_target = self.active_trade.entry_credit * self.profit_target_pct
        if self.active_trade.unrealized_pnl >= profit_target:
            return "Profit target reached"
        
        # Check stop loss
        stop_loss = self.active_trade.entry_credit * self.stop_loss_pct
        if self.active_trade.unrealized_pnl <= -stop_loss:
            return "Stop loss hit"
        
        # Check expiry approaching (1 day before)
        # CRITICAL: Use simulation time, not datetime.now()
        # Use total_seconds() for precise calculation
        time_to_expiry_seconds = (self.active_trade.spread.short_leg.expiry - self._current_simulation_time).total_seconds()
        days_to_expiry = time_to_expiry_seconds / 86400.0
        if days_to_expiry <= 1.0:
            return "Expiry approaching"
        
        return None
    
    def exit_spread(
        self,
        exit_time: datetime,
        spot_price: float,
        reason: str
    ) -> SimulatedSpreadTrade:
        """
        Exit active spread position.
        
        Args:
            exit_time: Exit timestamp
            spot_price: Spot price at exit
            reason: Exit reason
            
        Returns:
            Closed SimulatedSpreadTrade
        """
        if self.active_trade is None:
            raise ValueError("No active trade to exit")
        
        # Estimate exit debit
        exit_debit = self.pricer.estimate_spread_value(
            self.active_trade.spread,
            spot_price,
            exit_time
        )
        
        # Apply slight slippage on exit (worse fill)
        exit_debit *= 1.05  # 5% worse fill on exit
        
        # Close trade
        self.active_trade.close_trade(
            exit_time=exit_time,
            exit_debit=exit_debit,
            exit_spot_price=spot_price,
            reason=reason
        )
        
        # Move to completed trades
        self.completed_trades.append(self.active_trade)
        
        if self.logger:
            self.logger.info(
                self.module_name,
                f"Spread exited: {reason} | P&L: ₹{self.active_trade.realized_pnl:.2f} "
                f"({self.active_trade.get_pnl_percent():.1f}%)"
            )
        
        closed_trade = self.active_trade
        self.active_trade = None
        
        return closed_trade
    
    def get_active_trade(self) -> Optional[SimulatedSpreadTrade]:
        """Get active trade if exists."""
        return self.active_trade
    
    def get_completed_trades(self) -> List[SimulatedSpreadTrade]:
        """Get list of completed trades."""
        return self.completed_trades
    
    def get_statistics(self) -> dict:
        """
        Get trading statistics.
        
        Returns:
            Statistics dictionary
        """
        if not self.completed_trades:
            return {
                "total_trades": 0,
                "winning_trades": 0,
                "losing_trades": 0,
                "win_rate": 0.0,
                "total_pnl": 0.0,
                "avg_pnl": 0.0,
                "max_profit": 0.0,
                "max_loss": 0.0
            }
        
        total_trades = len(self.completed_trades)
        winning_trades = sum(1 for t in self.completed_trades if t.realized_pnl and t.realized_pnl > 0)
        losing_trades = sum(1 for t in self.completed_trades if t.realized_pnl and t.realized_pnl < 0)
        
        total_pnl = sum(t.realized_pnl for t in self.completed_trades if t.realized_pnl)
        avg_pnl = total_pnl / total_trades if total_trades > 0 else 0.0
        
        profits = [t.realized_pnl for t in self.completed_trades if t.realized_pnl and t.realized_pnl > 0]
        losses = [t.realized_pnl for t in self.completed_trades if t.realized_pnl and t.realized_pnl < 0]
        
        max_profit = max(profits) if profits else 0.0
        max_loss = min(losses) if losses else 0.0
        
        return {
            "total_trades": total_trades,
            "winning_trades": winning_trades,
            "losing_trades": losing_trades,
            "win_rate": (winning_trades / total_trades * 100) if total_trades > 0 else 0.0,
            "total_pnl": total_pnl,
            "avg_pnl": avg_pnl,
            "max_profit": max_profit,
            "max_loss": max_loss
        }


# Made with Bob