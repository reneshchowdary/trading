"""
Simplified option pricing model for backtesting.

Provides deterministic option premium estimation based on underlying price movement.
Not intended for production pricing - use for backtesting simulation only.
"""
from typing import Tuple, Optional
from datetime import datetime, timedelta
from src.options.options_types import OptionType, OptionsSpread
from src.utils.logger import StructuredLogger


class SimplifiedOptionPricer:
    """
    Simplified option pricing for backtesting.
    
    Uses a linear approximation based on:
    - Distance from strike (moneyness)
    - Time to expiry
    - Underlying price movement
    
    This is NOT a real pricing model. It's designed to provide
    consistent, deterministic spread value estimates for backtesting.
    """
    
    def __init__(
        self,
        base_premium_per_point: float = 1.0,
        time_decay_per_day: float = 0.15,
        implied_volatility: float = 0.15,
        logger: Optional[StructuredLogger] = None
    ):
        """
        Initialize simplified pricer.
        
        Args:
            base_premium_per_point: Base premium per point ITM (default: 1.0)
            time_decay_per_day: Daily time decay rate (default: 0.15)
            implied_volatility: Implied volatility for pricing (default: 15%)
            logger: Structured logger
        """
        self.base_premium_per_point = base_premium_per_point
        self.time_decay_per_day = time_decay_per_day
        self.implied_volatility = implied_volatility
        self.logger = logger
        self.module_name = "OptionsPricer"
        
        if self.logger:
            self.logger.debug(
                self.module_name,
                f"Initialized: base_premium={base_premium_per_point}, "
                f"time_decay={time_decay_per_day}, IV={implied_volatility}"
            )
    
    def estimate_option_premium(
        self,
        spot_price: float,
        strike: float,
        option_type: OptionType,
        days_to_expiry: float
    ) -> float:
        """
        Estimate single option premium using simplified model.
        
        Premium = Intrinsic Value + Time Value
        Time Value = f(volatility, time, moneyness)
        
        Args:
            spot_price: Current underlying price
            strike: Option strike price
            option_type: CALL or PUT
            days_to_expiry: Precise days until expiry (float for accuracy)
            
        Returns:
            Estimated premium
        """
        # Calculate moneyness (how far ITM/OTM)
        if option_type == OptionType.CALL:
            moneyness = spot_price - strike  # Positive if ITM
        else:  # PUT
            moneyness = strike - spot_price  # Positive if ITM
        
        # Intrinsic value (cannot be negative)
        intrinsic_value = max(0, moneyness)
        
        # Time value calculation - improved model
        # Base time value depends on days to expiry and volatility
        years_to_expiry = days_to_expiry / 365.0
        
        # Volatility component (higher for ATM, lower for deep OTM/ITM)
        distance_from_atm = abs(moneyness)
        atm_factor = max(0.1, 1.0 - (distance_from_atm / (spot_price * 0.1)))  # Decay with distance
        
        # Time value formula: spot * IV * sqrt(time) * ATM_factor
        time_value = spot_price * self.implied_volatility * (years_to_expiry ** 0.5) * atm_factor
        
        # Scale for weekly options (typically 3-7 days)
        if days_to_expiry <= 7:
            # Weekly options have higher time value per day
            time_value *= 1.5
        
        # Minimum time value for OTM options
        if moneyness <= 0:  # OTM
            time_value = max(time_value, 10.0 * (days_to_expiry / 7.0))
        
        # Total premium
        premium = intrinsic_value + time_value
        
        # Minimum premium (bid-ask spread floor)
        return max(5.0, premium)
    
    def estimate_spread_value(
        self,
        spread: OptionsSpread,
        spot_price: float,
        current_date: datetime
    ) -> float:
        """
        Estimate current value of an options spread.
        
        For credit spreads:
        - Entry: receive credit (positive)
        - Exit: pay debit to close (positive)
        - P&L = entry_credit - exit_debit
        
        Args:
            spread: Options spread
            spot_price: Current underlying price
            current_date: Current date for time calculation
            
        Returns:
            Current spread value (debit to close)
        """
        # Calculate precise days to expiry using total_seconds()
        time_to_expiry_seconds = (spread.short_leg.expiry - current_date).total_seconds()
        days_to_expiry = max(0.0, time_to_expiry_seconds / 86400.0)
        
        # Estimate premium for each leg
        short_premium = self.estimate_option_premium(
            spot_price=spot_price,
            strike=spread.short_leg.strike,
            option_type=spread.short_leg.option_type,
            days_to_expiry=days_to_expiry
        )
        
        long_premium = self.estimate_option_premium(
            spot_price=spot_price,
            strike=spread.long_leg.strike,
            option_type=spread.long_leg.option_type,
            days_to_expiry=days_to_expiry
        )
        
        # Spread value = short premium - long premium
        # (This is what you'd pay to close the spread)
        spread_value = short_premium - long_premium
        
        if self.logger:
            self.logger.debug(
                self.module_name,
                f"Spread value: short={short_premium:.2f}, long={long_premium:.2f}, "
                f"net={spread_value:.2f} (spot={spot_price:.2f}, DTE={days_to_expiry})"
            )
        
        return max(0, spread_value)
    
    def estimate_entry_credit(
        self,
        spread: OptionsSpread,
        spot_price: float,
        entry_date: datetime
    ) -> float:
        """
        Estimate credit received when entering spread.
        
        Args:
            spread: Options spread
            spot_price: Spot price at entry
            entry_date: Entry date
            
        Returns:
            Estimated entry credit
        """
        # Entry credit is the initial spread value
        entry_credit = self.estimate_spread_value(spread, spot_price, entry_date)
        
        # Add a small premium for selling (bid-ask spread simulation)
        entry_credit *= 1.05  # 5% better fill on entry
        
        # FIX 5: Validate option credit sanity
        spread_width = abs(spread.short_leg.strike - spread.long_leg.strike)
        
        # Credit must be positive
        if entry_credit <= 0:
            if self.logger:
                self.logger.warning(
                    self.module_name,
                    f"Invalid entry credit: ₹{entry_credit:.2f} <= 0 "
                    f"(spot={spot_price:.2f}, short={spread.short_leg.strike}, long={spread.long_leg.strike})"
                )
            return 0.0
        
        # Credit should not exceed spread width (sanity check)
        if entry_credit >= spread_width:
            if self.logger:
                self.logger.warning(
                    self.module_name,
                    f"Entry credit ₹{entry_credit:.2f} >= spread width ₹{spread_width:.2f} "
                    f"(spot={spot_price:.2f}). Capping to 90% of width."
                )
            entry_credit = spread_width * 0.9
        
        # Optional: Minimum credit threshold (e.g., 10% of spread width)
        min_credit = spread_width * 0.10
        if entry_credit < min_credit:
            if self.logger:
                self.logger.warning(
                    self.module_name,
                    f"Entry credit ₹{entry_credit:.2f} < minimum ₹{min_credit:.2f} "
                    f"(10% of spread width ₹{spread_width:.2f}). Trade may not be viable."
                )
        
        if self.logger:
            self.logger.info(
                self.module_name,
                f"Entry credit estimated: ₹{entry_credit:.2f} "
                f"(spot={spot_price:.2f}, spread_width=₹{spread_width:.2f})"
            )
        
        return entry_credit
    
    def calculate_spread_pnl(
        self,
        entry_credit: float,
        current_spread_value: float
    ) -> float:
        """
        Calculate P&L for credit spread.
        
        Args:
            entry_credit: Credit received at entry
            current_spread_value: Current value to close
            
        Returns:
            Unrealized P&L (positive = profit)
        """
        # P&L = credit received - debit to close
        pnl = entry_credit - current_spread_value
        return pnl
    
    def estimate_max_loss(self, spread: OptionsSpread) -> float:
        """
        Calculate maximum possible loss for spread.
        
        Args:
            spread: Options spread
            
        Returns:
            Maximum loss amount
        """
        # Max loss = spread width
        spread_width = abs(spread.short_leg.strike - spread.long_leg.strike)
        return spread_width


# Made with Bob