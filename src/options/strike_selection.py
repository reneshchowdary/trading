"""
Strike selection logic for NIFTY options spreads.

Implements simple, deterministic strike selection based on spot price
and fixed distance rules.
"""
from typing import List, Tuple, Optional
from datetime import datetime
from src.options.options_types import OptionType, OptionsContract
from src.utils.logger import StructuredLogger


class StrikeSelector:
    """
    Selects option strikes for spread construction.
    
    Uses simple fixed-distance approach:
    - Find ATM (at-the-money) strike
    - Select short strike slightly OTM (out-of-the-money)
    - Select long strike further OTM for hedge
    """
    
    # NIFTY standard strike intervals
    STRIKE_INTERVAL = 50  # NIFTY strikes are in 50-point intervals
    
    def __init__(
        self,
        hedge_distance: int = 100,  # Distance between short and long strikes
        otm_distance: int = 50,     # Distance from ATM to short strike
        logger: Optional[StructuredLogger] = None
    ):
        """
        Initialize strike selector.
        
        Args:
            hedge_distance: Points between short and hedge strike (default: 100)
            otm_distance: Points from ATM to short strike (default: 50)
            logger: Structured logger instance
        """
        self.hedge_distance = hedge_distance
        self.otm_distance = otm_distance
        self.logger = logger
        self.module_name = "StrikeSelector"
        
        if self.logger:
            self.logger.info(
                self.module_name,
                f"Initialized: hedge_distance={hedge_distance}, otm_distance={otm_distance}"
            )
    
    def find_atm_strike(self, spot_price: float) -> float:
        """
        Find nearest ATM (at-the-money) strike.
        
        Rounds spot price to nearest standard strike interval.
        
        Args:
            spot_price: Current NIFTY spot price
            
        Returns:
            ATM strike price
        """
        # Round to nearest strike interval
        atm = round(spot_price / self.STRIKE_INTERVAL) * self.STRIKE_INTERVAL
        
        if self.logger:
            self.logger.debug(
                self.module_name,
                f"ATM strike: {atm} (spot: {spot_price})"
            )
        
        return atm
    
    def select_bull_put_spread_strikes(
        self,
        spot_price: float
    ) -> Tuple[float, float]:
        """
        Select strikes for bull put spread.
        
        Bull put spread (bullish):
        - Sell put at higher strike (short leg)
        - Buy put at lower strike (long leg, hedge)
        
        Strategy:
        - Short strike: ATM - otm_distance (slightly OTM)
        - Long strike: Short strike - hedge_distance (further OTM)
        
        Args:
            spot_price: Current NIFTY spot price
            
        Returns:
            (short_strike, long_strike) tuple
        """
        atm = self.find_atm_strike(spot_price)
        
        # Short strike: slightly below ATM (OTM for puts)
        short_strike = atm - self.otm_distance
        
        # Long strike: further below short strike (hedge)
        long_strike = short_strike - self.hedge_distance
        
        if self.logger:
            self.logger.info(
                self.module_name,
                f"Bull put spread strikes: Short={short_strike}, Long={long_strike} "
                f"(ATM={atm}, Spot={spot_price})"
            )
        
        return short_strike, long_strike
    
    def select_bear_call_spread_strikes(
        self,
        spot_price: float
    ) -> Tuple[float, float]:
        """
        Select strikes for bear call spread.
        
        Bear call spread (bearish):
        - Sell call at lower strike (short leg)
        - Buy call at higher strike (long leg, hedge)
        
        Strategy:
        - Short strike: ATM + otm_distance (slightly OTM)
        - Long strike: Short strike + hedge_distance (further OTM)
        
        Args:
            spot_price: Current NIFTY spot price
            
        Returns:
            (short_strike, long_strike) tuple
        """
        atm = self.find_atm_strike(spot_price)
        
        # Short strike: slightly above ATM (OTM for calls)
        short_strike = atm + self.otm_distance
        
        # Long strike: further above short strike (hedge)
        long_strike = short_strike + self.hedge_distance
        
        if self.logger:
            self.logger.info(
                self.module_name,
                f"Bear call spread strikes: Short={short_strike}, Long={long_strike} "
                f"(ATM={atm}, Spot={spot_price})"
            )
        
        return short_strike, long_strike
    
    def validate_strikes(
        self,
        short_strike: float,
        long_strike: float,
        option_type: OptionType
    ) -> Tuple[bool, Optional[str]]:
        """
        Validate strike selection.
        
        Args:
            short_strike: Short leg strike
            long_strike: Long leg strike
            option_type: CALL or PUT
            
        Returns:
            (is_valid, error_message) tuple
        """
        # Check strikes are on standard intervals
        if short_strike % self.STRIKE_INTERVAL != 0:
            return False, f"Short strike {short_strike} not on standard interval"
        
        if long_strike % self.STRIKE_INTERVAL != 0:
            return False, f"Long strike {long_strike} not on standard interval"
        
        # Check strike relationship based on option type
        if option_type == OptionType.PUT:
            # For put spreads: short strike > long strike
            if short_strike <= long_strike:
                return False, "Put spread: short strike must be > long strike"
        
        elif option_type == OptionType.CALL:
            # For call spreads: short strike < long strike
            if short_strike >= long_strike:
                return False, "Call spread: short strike must be < long strike"
        
        # Check reasonable spread width
        spread_width = abs(short_strike - long_strike)
        if spread_width < self.STRIKE_INTERVAL:
            return False, f"Spread width {spread_width} too narrow"
        
        if spread_width > 500:  # Max 500 points for safety
            return False, f"Spread width {spread_width} too wide"
        
        return True, None
    
    def create_option_contract(
        self,
        strike: float,
        expiry: datetime,
        option_type: OptionType,
        lot_size: int = 50
    ) -> OptionsContract:
        """
        Create an options contract object.
        
        Args:
            strike: Strike price
            expiry: Expiry date
            option_type: CALL or PUT
            lot_size: Contract lot size (default: 50 for NIFTY)
            
        Returns:
            OptionsContract instance
        """
        return OptionsContract(
            symbol="NIFTY",
            strike=strike,
            expiry=expiry,
            option_type=option_type,
            lot_size=lot_size
        )


# Made with Bob