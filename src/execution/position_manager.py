"""
Position and portfolio state management.
Tracks positions, holdings, and account state.
"""
from typing import Dict, List, Optional
from dataclasses import dataclass
from datetime import datetime
from dhanhq import dhanhq, DhanContext
from src.utils.logger import StructuredLogger


@dataclass
class Position:
    """Position information."""
    
    security_id: str
    exchange_segment: str
    product_type: str
    quantity: int
    buy_quantity: int
    sell_quantity: int
    buy_average: float
    sell_average: float
    realized_profit: float
    unrealized_profit: float
    day_buy_quantity: int
    day_sell_quantity: int
    day_buy_average: float
    day_sell_average: float
    raw_data: dict
    
    @classmethod
    def from_dhan_response(cls, data: dict) -> "Position":
        """Create Position from Dhan API response."""
        return cls(
            security_id=data.get("securityId", ""),
            exchange_segment=data.get("exchangeSegment", ""),
            product_type=data.get("productType", ""),
            quantity=int(data.get("netQty", 0)),
            buy_quantity=int(data.get("buyQty", 0)),
            sell_quantity=int(data.get("sellQty", 0)),
            buy_average=float(data.get("buyAvg", 0)),
            sell_average=float(data.get("sellAvg", 0)),
            realized_profit=float(data.get("realizedProfit", 0)),
            unrealized_profit=float(data.get("unrealizedProfit", 0)),
            day_buy_quantity=int(data.get("dayBuyQty", 0)),
            day_sell_quantity=int(data.get("daySellQty", 0)),
            day_buy_average=float(data.get("dayBuyAvg", 0)),
            day_sell_average=float(data.get("daySellAvg", 0)),
            raw_data=data
        )
    
    def is_long(self) -> bool:
        """Check if position is long."""
        return self.quantity > 0
    
    def is_short(self) -> bool:
        """Check if position is short."""
        return self.quantity < 0
    
    def is_flat(self) -> bool:
        """Check if position is flat."""
        return self.quantity == 0


@dataclass
class Holding:
    """Holding information."""
    
    security_id: str
    exchange_segment: str
    isin: str
    quantity: int
    average_price: float
    current_price: float
    pnl: float
    pnl_percentage: float
    raw_data: dict
    
    @classmethod
    def from_dhan_response(cls, data: dict) -> "Holding":
        """Create Holding from Dhan API response."""
        return cls(
            security_id=data.get("securityId", ""),
            exchange_segment=data.get("exchangeSegment", ""),
            isin=data.get("isin", ""),
            quantity=int(data.get("totalQty", 0)),
            average_price=float(data.get("avgCostPrice", 0)),
            current_price=float(data.get("lastTradedPrice", 0)),
            pnl=float(data.get("profitLoss", 0)),
            pnl_percentage=float(data.get("profitLossPercentage", 0)),
            raw_data=data
        )


@dataclass
class FundLimits:
    """Fund limits information."""
    
    available_balance: float
    sod_limit: float
    collateral_amount: float
    receivable_amount: float
    utilized_amount: float
    blocked_payout_amount: float
    withdrawable_balance: float
    raw_data: dict
    
    @classmethod
    def from_dhan_response(cls, data: dict) -> "FundLimits":
        """Create FundLimits from Dhan API response."""
        return cls(
            available_balance=float(data.get("availabelBalance", 0)),
            sod_limit=float(data.get("sodLimit", 0)),
            collateral_amount=float(data.get("collateralAmount", 0)),
            receivable_amount=float(data.get("receiveableAmount", 0)),
            utilized_amount=float(data.get("utilizedAmount", 0)),
            blocked_payout_amount=float(data.get("blockedPayoutAmount", 0)),
            withdrawable_balance=float(data.get("withdrawableBalance", 0)),
            raw_data=data
        )


class PositionManager:
    """
    Manages positions, holdings, and account state.
    Provides real-time portfolio information.
    """
    
    def __init__(
        self,
        client_id: str,
        access_token: str,
        logger: StructuredLogger
    ):
        """
        Initialize position manager.
        
        Args:
            client_id: Dhan client ID
            access_token: Dhan access token
            logger: Structured logger instance
        """
        self.client_id = client_id
        self.access_token = access_token
        self.logger = logger
        self.module_name = "PositionManager"
        
        # Initialize Dhan client
        self.dhan_context = DhanContext(client_id, access_token)
        self.client = dhanhq(self.dhan_context)
        
        # Cache
        self._positions: Dict[str, Position] = {}
        self._holdings: Dict[str, Holding] = {}
        self._fund_limits: Optional[FundLimits] = None
        self._last_update: Optional[datetime] = None
        
        self.logger.info(self.module_name, "PositionManager initialized")
    
    def refresh_positions(self) -> Dict[str, Position]:
        """
        Refresh positions from broker.
        
        Returns:
            Dictionary of positions keyed by security_id
        """
        try:
            self.logger.debug(self.module_name, "Refreshing positions")
            
            response = self.client.get_positions()
            
            if response.get("status") == "success":
                data = response.get("data")
                if data:
                    self._positions = {
                        pos_data.get("securityId", ""): Position.from_dhan_response(pos_data)
                        for pos_data in data
                    }
                    self._last_update = datetime.now()
                    
                    self.logger.info(
                        self.module_name,
                        f"Refreshed {len(self._positions)} positions"
                    )
                else:
                    # Success but no positions - this is normal
                    self._positions = {}
                    self._last_update = datetime.now()
                    self.logger.info(
                        self.module_name,
                        "No positions found (empty portfolio)"
                    )
            else:
                self.logger.warning(
                    self.module_name,
                    f"Failed to refresh positions: status={response.get('status')}, "
                    f"remarks={response.get('remarks', 'N/A')}, "
                    f"error={response.get('error_code', 'N/A')}"
                )
            
            return self._positions
            
        except Exception as e:
            self.logger.error(
                self.module_name,
                "Failed to refresh positions",
                e
            )
            return {}
    
    def refresh_holdings(self) -> Dict[str, Holding]:
        """
        Refresh holdings from broker.
        
        Returns:
            Dictionary of holdings keyed by security_id
        """
        try:
            self.logger.debug(self.module_name, "Refreshing holdings")
            
            response = self.client.get_holdings()
            
            if response.get("status") == "success" and response.get("data"):
                self._holdings = {
                    hold_data.get("securityId", ""): Holding.from_dhan_response(hold_data)
                    for hold_data in response["data"]
                }
                
                self.logger.info(
                    self.module_name,
                    f"Refreshed {len(self._holdings)} holdings"
                )
            else:
                self.logger.warning(
                    self.module_name,
                    f"Failed to refresh holdings: {response.get('remarks', '')}"
                )
            
            return self._holdings
            
        except Exception as e:
            self.logger.error(
                self.module_name,
                "Failed to refresh holdings",
                e
            )
            return {}
    
    def refresh_fund_limits(self) -> Optional[FundLimits]:
        """
        Refresh fund limits from broker.
        
        Returns:
            FundLimits or None
        """
        try:
            self.logger.debug(self.module_name, "Refreshing fund limits")
            
            response = self.client.get_fund_limits()
            
            if response.get("status") == "success" and response.get("data"):
                self._fund_limits = FundLimits.from_dhan_response(response["data"])
                
                self.logger.info(
                    self.module_name,
                    f"Refreshed fund limits: available={self._fund_limits.available_balance:.2f}"
                )
            else:
                self.logger.error(
                    self.module_name,
                    f"Failed to refresh fund limits: status={response.get('status')}, "
                    f"remarks={response.get('remarks', 'N/A')}, "
                    f"error={response.get('error_code', 'N/A')}"
                )
            
            return self._fund_limits
            
        except Exception as e:
            self.logger.error(
                self.module_name,
                "Failed to refresh fund limits",
                e
            )
            return None
    
    def get_position(self, security_id: str) -> Optional[Position]:
        """
        Get position for a security.
        
        Args:
            security_id: Security ID
            
        Returns:
            Position or None
        """
        return self._positions.get(security_id)
    
    def get_holding(self, security_id: str) -> Optional[Holding]:
        """
        Get holding for a security.
        
        Args:
            security_id: Security ID
            
        Returns:
            Holding or None
        """
        return self._holdings.get(security_id)
    
    def get_all_positions(self) -> List[Position]:
        """Get all positions."""
        return list(self._positions.values())
    
    def get_all_holdings(self) -> List[Holding]:
        """Get all holdings."""
        return list(self._holdings.values())
    
    def get_fund_limits(self) -> Optional[FundLimits]:
        """Get current fund limits."""
        return self._fund_limits
    
    def get_available_funds(self) -> float:
        """
        Get available funds for trading.
        
        Returns:
            Available balance or 0.0
        """
        if self._fund_limits:
            return self._fund_limits.available_balance
        return 0.0
    
    def has_position(self, security_id: str) -> bool:
        """
        Check if position exists for security.
        
        Args:
            security_id: Security ID
            
        Returns:
            True if position exists
        """
        position = self._positions.get(security_id)
        return position is not None and not position.is_flat()
    
    def get_net_quantity(self, security_id: str) -> int:
        """
        Get net quantity for a security.
        
        Args:
            security_id: Security ID
            
        Returns:
            Net quantity (positive for long, negative for short)
        """
        position = self._positions.get(security_id)
        return position.quantity if position else 0
    
    def get_portfolio_summary(self) -> dict:
        """
        Get portfolio summary statistics.
        
        Returns:
            Dictionary with portfolio statistics
        """
        total_positions = len([p for p in self._positions.values() if not p.is_flat()])
        total_holdings = len(self._holdings)
        
        total_realized_pnl = sum(p.realized_profit for p in self._positions.values())
        total_unrealized_pnl = sum(p.unrealized_profit for p in self._positions.values())
        
        holdings_pnl = sum(h.pnl for h in self._holdings.values())
        
        return {
            "total_positions": total_positions,
            "total_holdings": total_holdings,
            "available_funds": self.get_available_funds(),
            "total_realized_pnl": total_realized_pnl,
            "total_unrealized_pnl": total_unrealized_pnl,
            "holdings_pnl": holdings_pnl,
            "last_update": self._last_update
        }

# Made with Bob
