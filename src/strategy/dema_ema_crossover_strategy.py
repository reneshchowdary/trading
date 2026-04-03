"""
DEMA/EMA Crossover Strategy.

A crossover strategy using Double Exponential Moving Average (DEMA)
and Exponential Moving Average (EMA) for signal generation.

Strategy Logic:
- Fast Signal: DEMA (default: 10 periods) - low-lag responsive indicator
- Slow Signal: EMA (default: 21 periods) - trend confirmation

Entry Rules:
- Bullish Crossover: DEMA crosses above EMA → SELL PUT SPREAD
- Bearish Crossover: DEMA crosses below EMA → SELL CALL SPREAD

Exit Rules:
- Opposite crossover triggers immediate reversal (exit old, enter new)

This strategy does NOT place orders directly. It generates structured signals
for the execution layer to process.
"""
from typing import Optional, List, Deque
from collections import deque
from datetime import datetime
from src.strategy.base_strategy import BaseStrategy, MarketData, StrategyConfig
from src.strategy.signal_types import (
    Signal, SignalAction, SignalStrength, SignalReason, SignalState
)
from src.utils.logger import StructuredLogger


class PriceHistory:
    """Maintains price history for indicator calculation."""
    
    def __init__(self, max_length: int = 100):
        """
        Initialize price history buffer.
        
        Args:
            max_length: Maximum number of prices to retain
        """
        self.prices: Deque[float] = deque(maxlen=max_length)
        self.timestamps: Deque[datetime] = deque(maxlen=max_length)
    
    def add(self, price: float, timestamp: datetime):
        """Add new price to history."""
        self.prices.append(price)
        self.timestamps.append(timestamp)
    
    def get_prices(self) -> List[float]:
        """Get all prices as list."""
        return list(self.prices)
    
    def length(self) -> int:
        """Get number of prices in history."""
        return len(self.prices)
    
    def is_sufficient(self, required: int) -> bool:
        """Check if we have enough data for calculation."""
        return len(self.prices) >= required


class IndicatorCalculator:
    """Calculates technical indicators from price data."""
    
    @staticmethod
    def calculate_ema(prices: List[float], period: int) -> Optional[float]:
        """
        Calculate Exponential Moving Average.
        
        Args:
            prices: List of prices (oldest to newest)
            period: EMA period
            
        Returns:
            EMA value or None if insufficient data
        """
        if len(prices) < period:
            return None
        
        # Use simple moving average as initial EMA
        sma = sum(prices[:period]) / period
        
        # Calculate EMA using smoothing factor
        multiplier = 2 / (period + 1)
        ema = sma
        
        # Apply EMA formula to remaining prices
        for price in prices[period:]:
            ema = (price * multiplier) + (ema * (1 - multiplier))
        
        return ema
    
    @staticmethod
    def calculate_dema(prices: List[float], period: int) -> Optional[float]:
        """
        Calculate Double Exponential Moving Average.
        
        DEMA = 2 * EMA - EMA(EMA)
        
        This reduces lag compared to standard EMA while maintaining smoothness.
        
        Args:
            prices: List of prices (oldest to newest)
            period: DEMA period
            
        Returns:
            DEMA value or None if insufficient data
        """
        if len(prices) < period * 2:
            return None
        
        # Calculate first EMA
        ema1 = IndicatorCalculator.calculate_ema(prices, period)
        if ema1 is None:
            return None
        
        # Calculate EMA of EMA (need to build EMA series)
        ema_series = []
        multiplier = 2 / (period + 1)
        
        # Initialize with SMA
        sma = sum(prices[:period]) / period
        ema_series.append(sma)
        
        # Build EMA series
        for price in prices[period:]:
            ema_val = (price * multiplier) + (ema_series[-1] * (1 - multiplier))
            ema_series.append(ema_val)
        
        # Calculate EMA of the EMA series
        ema2 = IndicatorCalculator.calculate_ema(ema_series, period)
        if ema2 is None:
            return None
        
        # DEMA formula
        dema = (2 * ema1) - ema2
        return dema


class DEMACrossoverStrategy(BaseStrategy):
    """
    DEMA/EMA Crossover Strategy.
    
    Generates signals based on DEMA crossing EMA.
    
    Configuration Parameters:
    - dema_period: DEMA period (default: 10)
    - ema_period: EMA period (default: 21)
    - min_crossover_strength: Minimum % difference for crossover (default: 0.05)
    """
    
    def __init__(
        self,
        security_ids: List[str],
        config: StrategyConfig,
        logger: StructuredLogger
    ):
        """
        Initialize DEMA/EMA crossover strategy.
        
        Args:
            security_ids: List of securities to trade
            config: Strategy configuration
            logger: Structured logger instance
        """
        super().__init__(
            strategy_name="DEMACrossover",
            security_ids=security_ids,
            config=config,
            logger=logger
        )
        
        # Strategy parameters - CORRECT DEFAULTS
        self.dema_period = config.get("dema_period", 10)  # Default: 10
        self.ema_period = config.get("ema_period", 21)    # Default: 21
        self.min_crossover_strength = config.get("min_crossover_strength", 0.05)
        
        # Price history for each security
        self._price_history: dict[str, PriceHistory] = {}
        
        # Previous indicator values for crossover detection
        self._prev_dema: dict[str, Optional[float]] = {}
        self._prev_ema: dict[str, Optional[float]] = {}
        
        # Calculate required data points
        self._min_required_data = max(
            self.dema_period * 2,  # DEMA needs 2x period
            self.ema_period
        ) + 5  # Add buffer for stability
        
        # Log active parameters clearly
        self.logger.info(
            self.module_name,
            f"Strategy initialized for {len(security_ids)} securities"
        )
        self.logger.info(
            self.module_name,
            f"Active Parameters: DEMA={self.dema_period}, EMA={self.ema_period}, "
            f"Min Crossover Strength={self.min_crossover_strength*100:.2f}%, "
            f"Min Required Data={self._min_required_data}"
        )
    
    def evaluate(self, market_data: MarketData) -> Optional[Signal]:
        """
        Evaluate strategy and generate signal.
        
        Args:
            market_data: Current market data snapshot
            
        Returns:
            Signal if conditions met, None otherwise
        """
        # Validate market data
        is_valid, error = self.validate_market_data(market_data)
        if not is_valid:
            self.logger.warning(self.module_name, f"Invalid data: {error}")
            return self._create_no_action_signal(
                market_data,
                SignalReason.INSUFFICIENT_DATA,
                f"Invalid market data: {error}"
            )
        
        # Record evaluation
        self.record_evaluation(market_data.security_id)
        
        # Initialize price history if needed
        if market_data.security_id not in self._price_history:
            self._price_history[market_data.security_id] = PriceHistory(
                max_length=self._min_required_data + 20
            )
        
        # Add current price to history
        price_history = self._price_history[market_data.security_id]
        price_history.add(market_data.ltp, market_data.timestamp)
        
        # Check if we have sufficient data
        if not price_history.is_sufficient(self._min_required_data):
            self.logger.debug(
                self.module_name,
                f"{market_data.security_id}: Insufficient data "
                f"({price_history.length()}/{self._min_required_data})"
            )
            return self._create_no_action_signal(
                market_data,
                SignalReason.INSUFFICIENT_DATA,
                f"Building history: {price_history.length()}/{self._min_required_data}"
            )
        
        # Calculate indicators
        prices = price_history.get_prices()
        
        dema = IndicatorCalculator.calculate_dema(prices, self.dema_period)
        ema = IndicatorCalculator.calculate_ema(prices, self.ema_period)
        
        # Validate indicator calculation
        if dema is None or ema is None:
            self.logger.warning(
                self.module_name,
                f"{market_data.security_id}: Indicator calculation failed"
            )
            return self._create_no_action_signal(
                market_data,
                SignalReason.INSUFFICIENT_DATA,
                "Indicator calculation failed"
            )
        
        # Log indicator values
        self.logger.debug(
            self.module_name,
            f"{market_data.security_id}: Price={market_data.ltp:.2f}, "
            f"DEMA={dema:.2f}, EMA={ema:.2f}"
        )
        
        # Detect crossover and generate signal
        signal = self._detect_crossover_and_generate_signal(
            market_data, dema, ema
        )
        
        # Update previous values for next evaluation
        self._prev_dema[market_data.security_id] = dema
        self._prev_ema[market_data.security_id] = ema
        
        # Log signal
        self.log_signal(signal, market_data)
        
        return signal
    
    def _detect_crossover_and_generate_signal(
        self,
        market_data: MarketData,
        dema: float,
        ema: float
    ) -> Optional[Signal]:
        """
        Detect crossover and generate appropriate signal.
        
        Args:
            market_data: Current market data
            dema: Current DEMA value
            ema: Current EMA value
            
        Returns:
            Signal or None
        """
        security_id = market_data.security_id
        prev_dema = self._prev_dema.get(security_id)
        prev_ema = self._prev_ema.get(security_id)
        
        # Need previous values to detect crossover
        if prev_dema is None or prev_ema is None:
            self.logger.debug(
                self.module_name,
                f"{security_id}: First evaluation, storing initial values"
            )
            return self._create_no_action_signal(
                market_data,
                SignalReason.WAITING_CONFIRMATION,
                "Initializing crossover detection"
            )
        
        # Calculate crossover strength (% difference)
        crossover_strength = abs((dema - ema) / ema) * 100
        
        # Check for bullish crossover (DEMA crosses above EMA)
        bullish_crossover = (prev_dema <= prev_ema) and (dema > ema)
        
        # Check for bearish crossover (DEMA crosses below EMA)
        bearish_crossover = (prev_dema >= prev_ema) and (dema < ema)
        
        # Generate BULLISH signal on bullish crossover (options layer will create PUT spread)
        if bullish_crossover and crossover_strength >= self.min_crossover_strength:
            signal = self._create_bullish_signal(
                market_data, dema, ema, crossover_strength
            )
            
            self.logger.info(
                self.module_name,
                f"{security_id}: BULLISH CROSSOVER - DEMA({dema:.2f}) crossed above EMA({ema:.2f}), "
                f"Strength={crossover_strength:.2f}%"
            )
            
            return signal
        
        # Generate BEARISH signal on bearish crossover (options layer will create CALL spread)
        elif bearish_crossover and crossover_strength >= self.min_crossover_strength:
            signal = self._create_bearish_signal(
                market_data, dema, ema, crossover_strength
            )
            
            self.logger.info(
                self.module_name,
                f"{security_id}: BEARISH CROSSOVER - DEMA({dema:.2f}) crossed below EMA({ema:.2f}), "
                f"Strength={crossover_strength:.2f}%"
            )
            
            return signal
        
        # No crossover detected
        return self._create_no_action_signal(
            market_data,
            SignalReason.NO_SETUP,
            f"No crossover (DEMA={dema:.2f}, EMA={ema:.2f}, Strength={crossover_strength:.2f}%)"
        )
    
    def _create_bullish_signal(
        self,
        market_data: MarketData,
        dema: float,
        ema: float,
        crossover_strength: float
    ) -> Signal:
        """Create BULLISH signal for bullish crossover."""
        
        # Calculate confidence based on crossover strength
        confidence = min(crossover_strength / 1.0, 1.0)  # Scale to 0-1
        
        # Determine signal strength
        if crossover_strength >= 0.5:
            strength = SignalStrength.STRONG
        elif crossover_strength >= 0.2:
            strength = SignalStrength.MODERATE
        else:
            strength = SignalStrength.WEAK
        
        # Build indicator metadata
        indicators = {
            "dema": dema,
            "ema": ema,
            "crossover_strength": crossover_strength,
            "dema_period": self.dema_period,
            "ema_period": self.ema_period
        }
        
        # Build condition flags
        conditions = {
            "bullish_crossover": True,
            "sufficient_strength": crossover_strength >= self.min_crossover_strength
        }
        
        return Signal(
            security_id=market_data.security_id,
            action=SignalAction.BULLISH,
            strategy_name=self.strategy_name,
            timestamp=market_data.timestamp,
            strength=strength,
            reason=SignalReason.MOVING_AVERAGE_CROSS,
            confidence=confidence,
            current_price=market_data.ltp,
            target_price=None,
            stop_loss=None,
            suggested_quantity=1,
            indicators=indicators,
            conditions=conditions,
            notes=f"Bullish crossover: DEMA({dema:.2f}) > EMA({ema:.2f}), strength {crossover_strength:.2f}%"
        )
    
    def _create_bearish_signal(
        self,
        market_data: MarketData,
        dema: float,
        ema: float,
        crossover_strength: float
    ) -> Signal:
        """Create BEARISH signal for bearish crossover."""
        
        # Calculate confidence based on crossover strength
        confidence = min(crossover_strength / 1.0, 1.0)
        
        # Determine signal strength
        if crossover_strength >= 0.5:
            strength = SignalStrength.STRONG
        elif crossover_strength >= 0.2:
            strength = SignalStrength.MODERATE
        else:
            strength = SignalStrength.WEAK
        
        # Build indicator metadata
        indicators = {
            "dema": dema,
            "ema": ema,
            "crossover_strength": crossover_strength,
            "dema_period": self.dema_period,
            "ema_period": self.ema_period
        }
        
        # Build condition flags
        conditions = {
            "bearish_crossover": True,
            "sufficient_strength": crossover_strength >= self.min_crossover_strength
        }
        
        return Signal(
            security_id=market_data.security_id,
            action=SignalAction.BEARISH,
            strategy_name=self.strategy_name,
            timestamp=market_data.timestamp,
            strength=strength,
            reason=SignalReason.MOVING_AVERAGE_CROSS,
            confidence=confidence,
            current_price=market_data.ltp,
            target_price=None,
            stop_loss=None,
            suggested_quantity=1,
            indicators=indicators,
            conditions=conditions,
            notes=f"Bearish crossover: DEMA({dema:.2f}) < EMA({ema:.2f}), strength {crossover_strength:.2f}%"
        )
    
    def _create_no_action_signal(
        self,
        market_data: MarketData,
        reason: SignalReason,
        notes: str
    ) -> Signal:
        """Create NO_ACTION signal."""
        return Signal(
            security_id=market_data.security_id,
            action=SignalAction.NO_ACTION,
            strategy_name=self.strategy_name,
            timestamp=market_data.timestamp,
            strength=SignalStrength.WEAK,
            reason=reason,
            confidence=0.0,
            current_price=market_data.ltp,
            notes=notes
        )

# Made with Bob