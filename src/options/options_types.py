"""
Options type definitions for NIFTY options trading.

Defines structures for options contracts, spreads, and positions.
"""
from enum import Enum
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List


class OptionType(Enum):
    """Option contract type."""
    CALL = "CALL"
    PUT = "PUT"


class SpreadType(Enum):
    """Options spread type."""
    BULL_PUT_SPREAD = "BULL_PUT_SPREAD"      # Bullish: Sell put, buy lower put
    BEAR_CALL_SPREAD = "BEAR_CALL_SPREAD"    # Bearish: Sell call, buy higher call


class SpreadDirection(Enum):
    """Directional bias of spread."""
    BULLISH = "BULLISH"
    BEARISH = "BEARISH"
    NEUTRAL = "NEUTRAL"


@dataclass
class OptionsContract:
    """
    Represents a single options contract.
    
    For NIFTY options on NSE.
    """
    
    symbol: str              # e.g., "NIFTY"
    strike: float            # Strike price
    expiry: datetime         # Expiry date
    option_type: OptionType  # CALL or PUT
    
    # Market data
    ltp: Optional[float] = None
    bid: Optional[float] = None
    ask: Optional[float] = None
    
    # Contract details
    lot_size: int = 50       # NIFTY standard lot size
    
    def get_contract_symbol(self) -> str:
        """
        Generate contract symbol for trading.
        
        Format: NIFTY DDMMMYY STRIKE CE/PE
        Example: NIFTY 02APR26 24000 CE
        """
        expiry_str = self.expiry.strftime("%d%b%y").upper()
        option_code = "CE" if self.option_type == OptionType.CALL else "PE"
        return f"NIFTY {expiry_str} {int(self.strike)} {option_code}"
    
    def __str__(self) -> str:
        return self.get_contract_symbol()


@dataclass
class OptionsSpread:
    """
    Represents a defined-risk options spread.
    
    Always consists of:
    - Short leg (sold option)
    - Long leg (bought option, hedge)
    """
    
    spread_type: SpreadType
    direction: SpreadDirection
    
    # Legs
    short_leg: OptionsContract  # Sold option
    long_leg: OptionsContract   # Bought option (hedge)
    
    # Spread characteristics
    max_profit: float           # Maximum profit potential
    max_loss: float             # Maximum loss (risk)
    breakeven: float            # Breakeven price
    
    # Entry details
    entry_time: datetime
    entry_credit: Optional[float] = None  # Net credit received
    
    # Position tracking
    position_id: Optional[str] = None
    is_active: bool = True
    
    def get_spread_width(self) -> float:
        """Calculate spread width (distance between strikes)."""
        return abs(self.short_leg.strike - self.long_leg.strike)
    
    def get_risk_reward_ratio(self) -> float:
        """Calculate risk/reward ratio."""
        if self.max_profit > 0:
            return self.max_loss / self.max_profit
        return 0.0
    
    def validate_spread(self) -> tuple[bool, Optional[str]]:
        """
        Validate spread structure.
        
        Returns:
            (is_valid, error_message)
        """
        # Check same underlying
        if self.short_leg.symbol != self.long_leg.symbol:
            return False, "Legs must have same underlying"
        
        # Check same expiry
        if self.short_leg.expiry != self.long_leg.expiry:
            return False, "Legs must have same expiry"
        
        # Check same option type
        if self.short_leg.option_type != self.long_leg.option_type:
            return False, "Legs must be same option type"
        
        # Validate bull put spread structure
        if self.spread_type == SpreadType.BULL_PUT_SPREAD:
            if self.short_leg.option_type != OptionType.PUT:
                return False, "Bull put spread must use PUT options"
            if self.short_leg.strike <= self.long_leg.strike:
                return False, "Bull put spread: short strike must be > long strike"
        
        # Validate bear call spread structure
        elif self.spread_type == SpreadType.BEAR_CALL_SPREAD:
            if self.short_leg.option_type != OptionType.CALL:
                return False, "Bear call spread must use CALL options"
            if self.short_leg.strike >= self.long_leg.strike:
                return False, "Bear call spread: short strike must be < long strike"
        
        # Check hedge is present
        if self.long_leg is None:
            return False, "Hedge leg is required"
        
        return True, None
    
    def __str__(self) -> str:
        return (f"{self.spread_type.value}: "
                f"Short {self.short_leg.strike} / Long {self.long_leg.strike}")


@dataclass
class SpreadPosition:
    """
    Tracks an active options spread position.
    
    Maintains state for position management and exit logic.
    """
    
    spread: OptionsSpread
    entry_time: datetime
    
    # P&L tracking
    entry_credit: float
    current_value: Optional[float] = None
    unrealized_pnl: Optional[float] = None
    
    # Exit conditions
    profit_target: Optional[float] = None
    stop_loss: Optional[float] = None
    
    # State
    is_active: bool = True
    exit_time: Optional[datetime] = None
    exit_reason: Optional[str] = None
    
    def update_pnl(self, current_spread_value: float):
        """Update P&L based on current spread value."""
        self.current_value = current_spread_value
        # For credit spreads: profit when spread value decreases
        self.unrealized_pnl = self.entry_credit - current_spread_value
    
    def should_exit_profit_target(self) -> bool:
        """Check if profit target reached."""
        if self.profit_target is None or self.unrealized_pnl is None:
            return False
        return self.unrealized_pnl >= self.profit_target
    
    def should_exit_stop_loss(self) -> bool:
        """Check if stop loss hit."""
        if self.stop_loss is None or self.unrealized_pnl is None:
            return False
        return self.unrealized_pnl <= -self.stop_loss
    
    def close_position(self, reason: str, exit_time: datetime):
        """
        Mark position as closed.
        
        Args:
            reason: Reason for closing
            exit_time: Position exit time (REQUIRED - must be candle timestamp in backtesting)
        """
        self.is_active = False
        self.exit_time = exit_time  # CRITICAL: Use parameter, not datetime.now()
        self.exit_reason = reason


# Made with Bob