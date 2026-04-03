"""
Options spread constructor.

Translates directional signals into defined-risk NIFTY options spreads.
"""
from typing import Optional
from datetime import datetime
from src.strategy.signal_types import Signal, SignalAction
from src.options.options_types import (
    OptionsSpread, SpreadType, SpreadDirection, OptionType
)
from src.options.strike_selection import StrikeSelector
from src.options.expiry_selection import ExpirySelector
from src.options.position_state import PositionStateManager
from src.utils.logger import StructuredLogger


class SpreadConstructor:
    """
    Constructs options spreads from directional signals.
    
    Responsibilities:
    - Translate BULLISH/BEARISH/EXIT signals to spread instructions
    - Select appropriate strikes and expiry
    - Enforce position discipline
    - Handle exit-before-entry logic
    
    Signal Translation:
    - BULLISH → Bull Put Spread
    - BEARISH → Bear Call Spread
    - EXIT → Close current position
    """
    
    def __init__(
        self,
        strike_selector: StrikeSelector,
        expiry_selector: ExpirySelector,
        position_manager: PositionStateManager,
        logger: StructuredLogger
    ):
        """
        Initialize spread constructor.
        
        Args:
            strike_selector: Strike selection logic
            expiry_selector: Expiry selection logic
            position_manager: Position state manager
            logger: Structured logger
        """
        self.strike_selector = strike_selector
        self.expiry_selector = expiry_selector
        self.position_manager = position_manager
        self.logger = logger
        self.module_name = "SpreadConstructor"
        
        self.logger.info(
            self.module_name,
            "Spread constructor initialized"
        )
    
    def process_signal(
        self,
        signal: Signal,
        spot_price: float,
        current_time: datetime
    ) -> Optional[dict]:
        """
        Process directional signal and construct spread if appropriate.
        
        Args:
            signal: Directional signal from strategy
            spot_price: Current NIFTY spot price
            current_time: Current simulation/market time (REQUIRED - must be signal.timestamp in backtesting)
            
        Returns:
            Spread construction instruction dict or None
        """
        self.logger.info(
            self.module_name,
            f"Processing signal: {signal.action.value} for {signal.security_id} "
            f"@ ₹{signal.current_price:.2f}"
        )
        
        # Handle different signal actions
        if signal.action == SignalAction.BULLISH:
            return self._handle_bullish_signal(signal, spot_price, current_time)
        
        elif signal.action == SignalAction.BEARISH:
            return self._handle_bearish_signal(signal, spot_price, current_time)
        
        elif signal.action == SignalAction.EXIT:
            return self._handle_exit_signal(signal)
        
        elif signal.action == SignalAction.NO_ACTION:
            self.logger.debug(
                self.module_name,
                f"No action required: {signal.action.value}"
            )
            return None
        
        else:
            self.logger.warning(
                self.module_name,
                f"Unsupported signal action: {signal.action.value}"
            )
            return None
    
    def _handle_bullish_signal(
        self,
        signal: Signal,
        spot_price: float,
        current_time: datetime
    ) -> Optional[dict]:
        """
        Handle bullish signal - construct bull put spread.
        
        Args:
            signal: Bullish signal
            spot_price: Current NIFTY spot price
            current_time: Current simulation/market time (REQUIRED)
            
        Returns:
            Spread instruction dict or None
        """
        self.logger.info(
            self.module_name,
            f"Handling bullish signal (spot: ₹{spot_price:.2f})"
        )
        
        # Check if opposite position exists (must exit first)
        if self.position_manager.must_exit_before_entry(SpreadDirection.BULLISH):
            active_dir = self.position_manager.get_active_direction()
            active_dir_str = active_dir.value if active_dir else "UNKNOWN"
            self.logger.info(
                self.module_name,
                f"Must exit {active_dir_str} position before entering BULLISH"
            )
            
            # Return exit instruction
            return {
                "action": "EXIT_THEN_ENTER",
                "exit_reason": "Opposite signal received",
                "new_direction": SpreadDirection.BULLISH,
                "spot_price": spot_price,
                "signal": signal
            }
        
        # Check if can enter new position
        can_enter, reason = self.position_manager.can_enter_position(
            SpreadDirection.BULLISH,
            current_time=current_time
        )
        
        if not can_enter:
            self.logger.info(
                self.module_name,
                f"Cannot enter BULLISH position: {reason}"
            )
            return None
        
        # Construct bull put spread
        spread = self._construct_bull_put_spread(spot_price, current_time)
        
        if spread is None:
            return None
        
        return {
            "action": "ENTER",
            "spread": spread,
            "direction": SpreadDirection.BULLISH,
            "spot_price": spot_price,
            "signal": signal
        }
    
    def _handle_bearish_signal(
        self,
        signal: Signal,
        spot_price: float,
        current_time: datetime
    ) -> Optional[dict]:
        """
        Handle bearish signal - construct bear call spread.
        
        Args:
            signal: Bearish signal
            spot_price: Current NIFTY spot price
            current_time: Current simulation/market time (REQUIRED)
            
        Returns:
            Spread instruction dict or None
        """
        self.logger.info(
            self.module_name,
            f"Handling bearish signal (spot: ₹{spot_price:.2f})"
        )
        
        # Check if opposite position exists (must exit first)
        if self.position_manager.must_exit_before_entry(SpreadDirection.BEARISH):
            active_dir = self.position_manager.get_active_direction()
            active_dir_str = active_dir.value if active_dir else "UNKNOWN"
            self.logger.info(
                self.module_name,
                f"Must exit {active_dir_str} position before entering BEARISH"
            )
            
            # Return exit instruction
            return {
                "action": "EXIT_THEN_ENTER",
                "exit_reason": "Opposite signal received",
                "new_direction": SpreadDirection.BEARISH,
                "spot_price": spot_price,
                "signal": signal
            }
        
        # Check if can enter new position
        can_enter, reason = self.position_manager.can_enter_position(
            SpreadDirection.BEARISH,
            current_time=current_time
        )
        
        if not can_enter:
            self.logger.info(
                self.module_name,
                f"Cannot enter BEARISH position: {reason}"
            )
            return None
        
        # Construct bear call spread
        spread = self._construct_bear_call_spread(spot_price, current_time)
        
        if spread is None:
            return None
        
        return {
            "action": "ENTER",
            "spread": spread,
            "direction": SpreadDirection.BEARISH,
            "spot_price": spot_price,
            "signal": signal
        }
    
    def _handle_exit_signal(self, signal: Signal) -> Optional[dict]:
        """
        Handle exit signal - close active position.
        
        Args:
            signal: Exit signal
            
        Returns:
            Exit instruction dict or None
        """
        self.logger.info(
            self.module_name,
            "Handling exit signal"
        )
        
        # Check if position exists to exit
        if not self.position_manager.has_active_position():
            self.logger.info(
                self.module_name,
                "No active position to exit"
            )
            return None
        
        return {
            "action": "EXIT",
            "exit_reason": "Exit signal received",
            "signal": signal
        }
    
    def _construct_bull_put_spread(
        self,
        spot_price: float,
        current_time: datetime
    ) -> Optional[OptionsSpread]:
        """
        Construct bull put spread.
        
        Bull put spread (bullish, credit spread):
        - Sell put at higher strike (short leg)
        - Buy put at lower strike (long leg, hedge)
        
        Args:
            spot_price: Current NIFTY spot price
            current_time: Current simulation/market time (REQUIRED - used for expiry selection)
            
        Returns:
            OptionsSpread or None
        """
        # Select strikes
        short_strike, long_strike = self.strike_selector.select_bull_put_spread_strikes(
            spot_price
        )
        
        # Validate strikes
        is_valid, error = self.strike_selector.validate_strikes(
            short_strike, long_strike, OptionType.PUT
        )
        
        if not is_valid:
            self.logger.error(
                self.module_name,
                f"Invalid strikes for bull put spread: {error}"
            )
            return None
        
        # Select expiry - CRITICAL: Use current_time, not datetime.now()
        expiry = self.expiry_selector.get_next_weekly_expiry(current_time)
        
        # Check if expiry is too close
        if self.expiry_selector.is_expiry_too_close(expiry, current_time):
            self.logger.warning(
                self.module_name,
                "Expiry too close, skipping spread construction"
            )
            return None
        
        # Create option contracts
        short_leg = self.strike_selector.create_option_contract(
            strike=short_strike,
            expiry=expiry,
            option_type=OptionType.PUT
        )
        
        long_leg = self.strike_selector.create_option_contract(
            strike=long_strike,
            expiry=expiry,
            option_type=OptionType.PUT
        )
        
        # Calculate spread characteristics
        spread_width = short_strike - long_strike
        max_loss = spread_width  # Maximum loss is spread width
        max_profit = 0.0  # Will be set based on actual credit received
        breakeven = short_strike  # Approximate breakeven
        
        # Create spread - CRITICAL: Use current_time, not datetime.now()
        spread = OptionsSpread(
            spread_type=SpreadType.BULL_PUT_SPREAD,
            direction=SpreadDirection.BULLISH,
            short_leg=short_leg,
            long_leg=long_leg,
            max_profit=max_profit,
            max_loss=max_loss,
            breakeven=breakeven,
            entry_time=current_time
        )
        
        # Validate spread structure
        is_valid, error = spread.validate_spread()
        
        if not is_valid:
            self.logger.error(
                self.module_name,
                f"Invalid spread structure: {error}"
            )
            return None
        
        days_to_expiry = self.expiry_selector.get_days_to_expiry(expiry, current_time)
        self.logger.info(
            self.module_name,
            f"✅ Bull Put Spread constructed: "
            f"Short PUT {short_strike} / Long PUT {long_strike} "
            f"(width: ₹{spread_width:.0f}, expiry: {expiry.strftime('%d-%b-%Y')}, "
            f"DTE: {days_to_expiry:.2f} days, spot: ₹{spot_price:.2f})"
        )
        
        return spread
    
    def _construct_bear_call_spread(
        self,
        spot_price: float,
        current_time: datetime
    ) -> Optional[OptionsSpread]:
        """
        Construct bear call spread.
        
        Bear call spread (bearish, credit spread):
        - Sell call at lower strike (short leg)
        - Buy call at higher strike (long leg, hedge)
        
        Args:
            spot_price: Current NIFTY spot price
            current_time: Current simulation/market time (REQUIRED - used for expiry selection)
            
        Returns:
            OptionsSpread or None
        """
        # Select strikes
        short_strike, long_strike = self.strike_selector.select_bear_call_spread_strikes(
            spot_price
        )
        
        # Validate strikes
        is_valid, error = self.strike_selector.validate_strikes(
            short_strike, long_strike, OptionType.CALL
        )
        
        if not is_valid:
            self.logger.error(
                self.module_name,
                f"Invalid strikes for bear call spread: {error}"
            )
            return None
        
        # Select expiry - CRITICAL: Use current_time, not datetime.now()
        expiry = self.expiry_selector.get_next_weekly_expiry(current_time)
        
        # Check if expiry is too close
        if self.expiry_selector.is_expiry_too_close(expiry, current_time):
            self.logger.warning(
                self.module_name,
                "Expiry too close, skipping spread construction"
            )
            return None
        
        # Create option contracts
        short_leg = self.strike_selector.create_option_contract(
            strike=short_strike,
            expiry=expiry,
            option_type=OptionType.CALL
        )
        
        long_leg = self.strike_selector.create_option_contract(
            strike=long_strike,
            expiry=expiry,
            option_type=OptionType.CALL
        )
        
        # Calculate spread characteristics
        spread_width = long_strike - short_strike
        max_loss = spread_width  # Maximum loss is spread width
        max_profit = 0.0  # Will be set based on actual credit received
        breakeven = short_strike  # Approximate breakeven
        
        # Create spread - CRITICAL: Use current_time, not datetime.now()
        spread = OptionsSpread(
            spread_type=SpreadType.BEAR_CALL_SPREAD,
            direction=SpreadDirection.BEARISH,
            short_leg=short_leg,
            long_leg=long_leg,
            max_profit=max_profit,
            max_loss=max_loss,
            breakeven=breakeven,
            entry_time=current_time
        )
        
        # Validate spread structure
        is_valid, error = spread.validate_spread()
        
        if not is_valid:
            self.logger.error(
                self.module_name,
                f"Invalid spread structure: {error}"
            )
            return None
        
        days_to_expiry = self.expiry_selector.get_days_to_expiry(expiry, current_time)
        self.logger.info(
            self.module_name,
            f"✅ Bear Call Spread constructed: "
            f"Short CALL {short_strike} / Long CALL {long_strike} "
            f"(width: ₹{spread_width:.0f}, expiry: {expiry.strftime('%d-%b-%Y')}, "
            f"DTE: {days_to_expiry:.2f} days, spot: ₹{spot_price:.2f})"
        )
        
        return spread


# Made with Bob