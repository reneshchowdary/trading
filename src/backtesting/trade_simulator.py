"""
Trade simulator for backtesting.

Simulates order execution and position management based on strategy signals.
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional, List
from enum import Enum

from src.strategy.signal_types import Signal, SignalAction
from src.utils.logger import StructuredLogger


class TradeStatus(Enum):
    """Trade execution status."""
    OPEN = "open"
    CLOSED = "closed"


class TradeDirection(Enum):
    """Trade direction."""
    LONG = "long"
    SHORT = "short"


@dataclass
class SimulatedTrade:
    """
    Represents a simulated trade.
    
    Tracks entry, exit, and P&L for a single trade.
    """
    trade_id: int
    security_id: str
    direction: TradeDirection
    
    # Entry details
    entry_signal: Signal
    entry_price: float
    entry_time: datetime
    quantity: int
    
    # Exit details
    exit_signal: Optional[Signal] = None
    exit_price: Optional[float] = None
    exit_time: Optional[datetime] = None
    
    # P&L
    pnl: float = 0.0
    pnl_percent: float = 0.0
    
    # Status
    status: TradeStatus = TradeStatus.OPEN
    
    # Metadata
    entry_reason: str = ""
    exit_reason: str = ""
    
    def close_trade(
        self,
        exit_signal: Signal,
        exit_price: float,
        exit_time: datetime
    ) -> None:
        """
        Close the trade and calculate P&L.
        
        Args:
            exit_signal: Signal that triggered exit
            exit_price: Exit price
            exit_time: Exit timestamp
        """
        self.exit_signal = exit_signal
        self.exit_price = exit_price
        self.exit_time = exit_time
        self.status = TradeStatus.CLOSED
        self.exit_reason = exit_signal.reason.value
        
        # Calculate P&L
        if self.direction == TradeDirection.LONG:
            self.pnl = (exit_price - self.entry_price) * self.quantity
        else:  # SHORT
            self.pnl = (self.entry_price - exit_price) * self.quantity
        
        # Calculate P&L percentage
        self.pnl_percent = (self.pnl / (self.entry_price * self.quantity)) * 100
    
    def get_duration_seconds(self) -> Optional[float]:
        """Get trade duration in seconds."""
        if self.exit_time:
            return (self.exit_time - self.entry_time).total_seconds()
        return None
    
    def to_dict(self) -> dict:
        """Convert to dictionary for logging/reporting."""
        return {
            "trade_id": self.trade_id,
            "security_id": self.security_id,
            "direction": self.direction.value,
            "entry_time": self.entry_time.isoformat(),
            "entry_price": self.entry_price,
            "entry_reason": self.entry_reason,
            "exit_time": self.exit_time.isoformat() if self.exit_time else None,
            "exit_price": self.exit_price,
            "exit_reason": self.exit_reason,
            "quantity": self.quantity,
            "pnl": self.pnl,
            "pnl_percent": self.pnl_percent,
            "duration_seconds": self.get_duration_seconds(),
            "status": self.status.value
        }


@dataclass
class Position:
    """
    Current position in a security.
    
    Tracks active position details.
    """
    security_id: str
    direction: TradeDirection
    quantity: int
    entry_price: float
    entry_time: datetime
    current_price: float
    
    def update_price(self, price: float) -> None:
        """Update current price."""
        self.current_price = price
    
    def get_unrealized_pnl(self) -> float:
        """Calculate unrealized P&L."""
        if self.direction == TradeDirection.LONG:
            return (self.current_price - self.entry_price) * self.quantity
        else:  # SHORT
            return (self.entry_price - self.current_price) * self.quantity
    
    def get_unrealized_pnl_percent(self) -> float:
        """Calculate unrealized P&L percentage."""
        pnl = self.get_unrealized_pnl()
        return (pnl / (self.entry_price * self.quantity)) * 100


class TradeSimulator:
    """
    Simulates trade execution for backtesting.
    
    Converts signals into simulated trades and tracks positions.
    """
    
    def __init__(
        self,
        initial_capital: float,
        logger: StructuredLogger,
        position_size: int = 1,
        slippage_percent: float = 0.0
    ):
        """
        Initialize trade simulator.
        
        Args:
            initial_capital: Starting capital
            logger: Structured logger
            position_size: Default position size (quantity)
            slippage_percent: Simulated slippage percentage
        """
        self.initial_capital = initial_capital
        self.logger = logger
        self.module_name = "TradeSimulator"
        self.position_size = position_size
        self.slippage_percent = slippage_percent
        
        # State
        self.current_capital = initial_capital
        self.positions: dict[str, Position] = {}
        self.trades: List[SimulatedTrade] = []
        self._next_trade_id = 1
        
        # Statistics
        self.total_trades = 0
        self.winning_trades = 0
        self.losing_trades = 0
        self.total_pnl = 0.0
        
        self.logger.info(
            self.module_name,
            f"Trade simulator initialized with capital: ₹{initial_capital:,.2f}"
        )
    
    def process_signal(self, signal: Signal, current_price: float) -> Optional[SimulatedTrade]:
        """
        Process a signal and simulate trade execution.
        
        Args:
            signal: Strategy signal
            current_price: Current market price
            
        Returns:
            Simulated trade if executed, None otherwise
        """
        security_id = signal.security_id
        
        # Update position price if exists
        if security_id in self.positions:
            self.positions[security_id].update_price(current_price)
        
        # Handle different signal actions
        if signal.action == SignalAction.BUY:
            return self._handle_buy_signal(signal, current_price)
        
        elif signal.action == SignalAction.SELL:
            return self._handle_sell_signal(signal, current_price)
        
        elif signal.action == SignalAction.EXIT:
            return self._handle_exit_signal(signal, current_price)
        
        # HOLD or NO_ACTION - no trade
        return None
    
    def _handle_buy_signal(
        self,
        signal: Signal,
        current_price: float
    ) -> Optional[SimulatedTrade]:
        """Handle BUY signal."""
        security_id = signal.security_id
        
        # Check if already in position
        if security_id in self.positions:
            self.logger.debug(
                self.module_name,
                f"Ignoring BUY signal for {security_id} - already in position"
            )
            return None
        
        # Apply slippage
        entry_price = current_price * (1 + self.slippage_percent / 100)
        
        # Determine quantity
        quantity = signal.suggested_quantity or self.position_size
        
        # Check capital
        required_capital = entry_price * quantity
        if required_capital > self.current_capital:
            self.logger.warning(
                self.module_name,
                f"Insufficient capital for BUY: required ₹{required_capital:,.2f}, "
                f"available ₹{self.current_capital:,.2f}"
            )
            return None
        
        # Create trade
        trade = SimulatedTrade(
            trade_id=self._next_trade_id,
            security_id=security_id,
            direction=TradeDirection.LONG,
            entry_signal=signal,
            entry_price=entry_price,
            entry_time=signal.timestamp,
            quantity=quantity,
            entry_reason=signal.reason.value
        )
        
        self._next_trade_id += 1
        self.trades.append(trade)
        self.total_trades += 1
        
        # Create position
        self.positions[security_id] = Position(
            security_id=security_id,
            direction=TradeDirection.LONG,
            quantity=quantity,
            entry_price=entry_price,
            entry_time=signal.timestamp,
            current_price=current_price
        )
        
        # Update capital
        self.current_capital -= required_capital
        
        self.logger.info(
            self.module_name,
            f"BUY executed: {security_id} @ ₹{entry_price:.2f} x {quantity} "
            f"(reason: {signal.reason.value})"
        )
        
        return trade
    
    def _handle_sell_signal(
        self,
        signal: Signal,
        current_price: float
    ) -> Optional[SimulatedTrade]:
        """Handle SELL signal (short selling - not implemented for now)."""
        self.logger.debug(
            self.module_name,
            f"SELL signal ignored - short selling not implemented"
        )
        return None
    
    def _handle_exit_signal(
        self,
        signal: Signal,
        current_price: float
    ) -> Optional[SimulatedTrade]:
        """Handle EXIT signal."""
        security_id = signal.security_id
        
        # Check if in position
        if security_id not in self.positions:
            self.logger.debug(
                self.module_name,
                f"Ignoring EXIT signal for {security_id} - no position"
            )
            return None
        
        position = self.positions[security_id]
        
        # Apply slippage
        exit_price = current_price * (1 - self.slippage_percent / 100)
        
        # Find open trade
        open_trade = None
        for trade in reversed(self.trades):
            if (trade.security_id == security_id and 
                trade.status == TradeStatus.OPEN):
                open_trade = trade
                break
        
        if not open_trade:
            self.logger.warning(
                self.module_name,
                f"No open trade found for {security_id}"
            )
            return None
        
        # Close trade
        open_trade.close_trade(signal, exit_price, signal.timestamp)
        
        # Update statistics
        if open_trade.pnl > 0:
            self.winning_trades += 1
        elif open_trade.pnl < 0:
            self.losing_trades += 1
        
        self.total_pnl += open_trade.pnl
        
        # Update capital
        proceeds = exit_price * position.quantity
        self.current_capital += proceeds
        
        # Remove position
        del self.positions[security_id]
        
        self.logger.info(
            self.module_name,
            f"EXIT executed: {security_id} @ ₹{exit_price:.2f} x {position.quantity} "
            f"| P&L: ₹{open_trade.pnl:.2f} ({open_trade.pnl_percent:.2f}%) "
            f"(reason: {signal.reason.value})"
        )
        
        return open_trade
    
    def close_all_positions(self, current_prices: dict[str, float], timestamp: datetime) -> List[SimulatedTrade]:
        """
        Close all open positions (end of backtest).
        
        Args:
            current_prices: Current prices for all securities
            timestamp: Closing timestamp
            
        Returns:
            List of closed trades
        """
        closed_trades = []
        
        for security_id in list(self.positions.keys()):
            if security_id not in current_prices:
                self.logger.warning(
                    self.module_name,
                    f"No price available to close position in {security_id}"
                )
                continue
            
            # Find open trade
            open_trade = None
            for trade in reversed(self.trades):
                if (trade.security_id == security_id and 
                    trade.status == TradeStatus.OPEN):
                    open_trade = trade
                    break
            
            if open_trade:
                exit_price = current_prices[security_id]
                
                # Create synthetic exit signal
                from src.strategy.signal_types import SignalStrength, SignalReason
                exit_signal = Signal(
                    security_id=security_id,
                    action=SignalAction.EXIT,
                    strategy_name="BacktestEnd",
                    timestamp=timestamp,
                    strength=SignalStrength.MODERATE,
                    reason=SignalReason.TIME_EXIT,
                    confidence=1.0,
                    current_price=exit_price
                )
                
                open_trade.close_trade(exit_signal, exit_price, timestamp)
                
                # Update statistics
                if open_trade.pnl > 0:
                    self.winning_trades += 1
                elif open_trade.pnl < 0:
                    self.losing_trades += 1
                
                self.total_pnl += open_trade.pnl
                
                # Update capital
                position = self.positions[security_id]
                proceeds = exit_price * position.quantity
                self.current_capital += proceeds
                
                closed_trades.append(open_trade)
                
                self.logger.info(
                    self.module_name,
                    f"Position closed at backtest end: {security_id} @ ₹{exit_price:.2f} "
                    f"| P&L: ₹{open_trade.pnl:.2f}"
                )
        
        # Clear positions
        self.positions.clear()
        
        return closed_trades
    
    def get_statistics(self) -> dict:
        """
        Get simulator statistics.
        
        Returns:
            Dictionary with statistics
        """
        win_rate = (
            (self.winning_trades / self.total_trades * 100)
            if self.total_trades > 0 else 0.0
        )
        
        return {
            "initial_capital": self.initial_capital,
            "current_capital": self.current_capital,
            "total_pnl": self.total_pnl,
            "total_pnl_percent": (self.total_pnl / self.initial_capital * 100),
            "total_trades": self.total_trades,
            "winning_trades": self.winning_trades,
            "losing_trades": self.losing_trades,
            "win_rate": win_rate,
            "open_positions": len(self.positions)
        }

# Made with Bob
