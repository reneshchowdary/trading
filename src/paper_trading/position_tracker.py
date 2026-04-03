"""
Position tracker for paper trading.

Manages virtual positions and P&L tracking.
"""
from typing import Optional, List
from datetime import datetime
from src.paper_trading.virtual_position import VirtualPosition
from src.options.options_types import OptionsSpread, SpreadDirection
from src.backtesting.options_pricing import SimplifiedOptionPricer
from src.utils.logger import StructuredLogger


class PositionTracker:
    """
    Tracks virtual positions and P&L for paper trading.
    
    Responsibilities:
    - Maintain current open position (only one at a time)
    - Update position value and P&L continuously
    - Track position history
    - Calculate cumulative P&L
    """
    
    def __init__(
        self,
        pricer: SimplifiedOptionPricer,
        logger: StructuredLogger,
        profit_target_pct: float = 50.0,  # 50% profit target
        stop_loss_pct: float = 200.0      # 200% stop loss
    ):
        """
        Initialize position tracker.
        
        Args:
            pricer: Options pricing model
            logger: Structured logger
            profit_target_pct: Profit target percentage
            stop_loss_pct: Stop loss percentage
        """
        self.pricer = pricer
        self.logger = logger
        self.module_name = "PositionTracker"
        
        self.profit_target_pct = profit_target_pct
        self.stop_loss_pct = stop_loss_pct
        
        # Position tracking
        self.current_position: Optional[VirtualPosition] = None
        self.position_history: List[VirtualPosition] = []
        self.position_counter = 0
        
        # P&L tracking
        self.cumulative_realized_pnl = 0.0
        self.cumulative_transaction_costs = 0.0
        
        self.logger.info(
            self.module_name,
            f"Position tracker initialized: "
            f"profit_target={profit_target_pct}%, stop_loss={stop_loss_pct}%"
        )
    
    def has_open_position(self) -> bool:
        """Check if there is an open position."""
        return self.current_position is not None and self.current_position.is_open()
    
    def get_current_position(self) -> Optional[VirtualPosition]:
        """Get current open position."""
        return self.current_position if self.has_open_position() else None
    
    def open_position(
        self,
        spread: OptionsSpread,
        entry_credit: float,
        entry_spot_price: float,
        entry_time: datetime,
        entry_transaction_cost: float = 0.0,
        entry_signal_id: Optional[str] = None
    ) -> VirtualPosition:
        """
        Open new position.
        
        Args:
            spread: Options spread
            entry_credit: Credit received at entry
            entry_spot_price: Spot price at entry
            entry_time: Entry timestamp
            entry_transaction_cost: Transaction cost for entry
            entry_signal_id: Signal ID that triggered entry
            
        Returns:
            VirtualPosition
            
        Raises:
            ValueError: If position already open
        """
        if self.has_open_position() and self.current_position is not None:
            raise ValueError(
                f"Cannot open new position: position {self.current_position.position_id} "
                f"is already open"
            )
        
        position_id = self._generate_position_id()
        
        position = VirtualPosition(
            position_id=position_id,
            spread=spread,
            direction=spread.direction,
            entry_time=entry_time,
            entry_credit=entry_credit,
            entry_spot_price=entry_spot_price,
            entry_transaction_cost=entry_transaction_cost,
            entry_signal_id=entry_signal_id
        )
        
        self.current_position = position
        
        self.logger.info(
            self.module_name,
            f"✅ Position {position_id} OPENED: "
            f"{spread.spread_type.value} ({spread.direction.value}) "
            f"credit=₹{entry_credit:.2f}, spot=₹{entry_spot_price:.2f}, "
            f"strikes={spread.short_leg.strike}/{spread.long_leg.strike}"
        )
        
        return position
    
    def update_position(
        self,
        spot_price: float,
        current_time: datetime
    ) -> Optional[VirtualPosition]:
        """
        Update current position value and P&L.
        
        Args:
            spot_price: Current spot price
            current_time: Current timestamp
            
        Returns:
            Updated position or None if no open position
        """
        if not self.has_open_position() or self.current_position is None:
            return None
        
        position = self.current_position
        
        # Calculate current spread value
        current_value = self.pricer.estimate_spread_value(
            position.spread,
            spot_price,
            current_time
        )
        
        # Update position
        position.update_current_value(current_value, spot_price, current_time)
        
        self.logger.debug(
            self.module_name,
            f"Position {position.position_id} updated: "
            f"value=₹{current_value:.2f}, spot=₹{spot_price:.2f}, "
            f"P&L=₹{position.unrealized_pnl:.2f} ({position.unrealized_pnl_pct:+.2f}%)"
        )
        
        return position
    
    def check_exit_conditions(
        self,
        current_time: datetime
    ) -> tuple[bool, str]:
        """
        Check if position should be exited based on profit target or stop loss.
        
        Args:
            current_time: Current timestamp
            
        Returns:
            (should_exit, reason) tuple
        """
        if not self.has_open_position() or self.current_position is None:
            return False, ""
        
        position = self.current_position
        
        # Check profit target
        if position.unrealized_pnl_pct >= self.profit_target_pct:
            return True, f"Profit target reached ({position.unrealized_pnl_pct:.2f}% >= {self.profit_target_pct}%)"
        
        # Check stop loss
        if position.unrealized_pnl_pct <= -self.stop_loss_pct:
            return True, f"Stop loss hit ({position.unrealized_pnl_pct:.2f}% <= -{self.stop_loss_pct}%)"
        
        # Check expiry proximity (exit if < 1 day to expiry)
        days_to_expiry = position.get_days_to_expiry(current_time)
        if days_to_expiry < 1.0:
            return True, f"Expiry approaching ({days_to_expiry:.2f} days remaining)"
        
        return False, ""
    
    def close_position(
        self,
        exit_debit: float,
        exit_spot_price: float,
        exit_time: datetime,
        exit_transaction_cost: float = 0.0,
        exit_reason: str = "",
        exit_signal_id: Optional[str] = None
    ) -> Optional[VirtualPosition]:
        """
        Close current position.
        
        Args:
            exit_debit: Debit paid to close
            exit_spot_price: Spot price at exit
            exit_time: Exit timestamp
            exit_transaction_cost: Transaction cost for exit
            exit_reason: Reason for exit
            exit_signal_id: Signal ID that triggered exit
            
        Returns:
            Closed position or None if no open position
        """
        if not self.has_open_position() or self.current_position is None:
            self.logger.warning(
                self.module_name,
                "Cannot close position: no open position"
            )
            return None
        
        position = self.current_position
        
        # Close position
        position.close_position(
            exit_debit=exit_debit,
            exit_spot_price=exit_spot_price,
            exit_time=exit_time,
            exit_transaction_cost=exit_transaction_cost,
            exit_reason=exit_reason,
            exit_signal_id=exit_signal_id
        )
        
        # Update cumulative P&L (safe because position is closed)
        if position.realized_pnl is not None:
            self.cumulative_realized_pnl += position.realized_pnl
        self.cumulative_transaction_costs += position.total_transaction_cost
        
        # Move to history
        self.position_history.append(position)
        self.current_position = None
        
        self.logger.info(
            self.module_name,
            f"✅ Position {position.position_id} CLOSED: "
            f"P&L=₹{position.realized_pnl:.2f} ({position.realized_pnl_pct:+.2f}%), "
            f"reason: {exit_reason}, "
            f"held {position.get_days_held():.2f} days"
        )
        
        self.logger.info(
            self.module_name,
            f"Cumulative P&L: ₹{self.cumulative_realized_pnl:.2f} "
            f"(costs: ₹{self.cumulative_transaction_costs:.2f})"
        )
        
        return position
    
    def _generate_position_id(self) -> str:
        """Generate unique position ID."""
        self.position_counter += 1
        return f"POS_{datetime.now().strftime('%Y%m%d')}_{self.position_counter:04d}"
    
    def get_position_history(self) -> List[VirtualPosition]:
        """Get all closed positions."""
        return self.position_history
    
    def get_statistics(self) -> dict:
        """Get position and P&L statistics."""
        total_positions = len(self.position_history)
        
        if total_positions == 0:
            return {
                "total_positions": 0,
                "winning_positions": 0,
                "losing_positions": 0,
                "win_rate": 0.0,
                "cumulative_pnl": self.cumulative_realized_pnl,
                "cumulative_costs": self.cumulative_transaction_costs,
                "net_pnl": self.cumulative_realized_pnl,
                "average_pnl": 0.0,
                "max_profit": 0.0,
                "max_loss": 0.0,
                "has_open_position": self.has_open_position()
            }
        
        winning_positions = [p for p in self.position_history if p.realized_pnl is not None and p.realized_pnl > 0]
        losing_positions = [p for p in self.position_history if p.realized_pnl is not None and p.realized_pnl <= 0]
        
        pnls = [p.realized_pnl for p in self.position_history if p.realized_pnl is not None]
        
        return {
            "total_positions": total_positions,
            "winning_positions": len(winning_positions),
            "losing_positions": len(losing_positions),
            "win_rate": (len(winning_positions) / total_positions * 100) if total_positions > 0 else 0.0,
            "cumulative_pnl": self.cumulative_realized_pnl,
            "cumulative_costs": self.cumulative_transaction_costs,
            "net_pnl": self.cumulative_realized_pnl,
            "average_pnl": sum(pnls) / len(pnls) if pnls else 0.0,
            "max_profit": max(pnls) if pnls else 0.0,
            "max_loss": min(pnls) if pnls else 0.0,
            "has_open_position": self.has_open_position()
        }

# Made with Bob
