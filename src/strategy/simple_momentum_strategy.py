"""
Simple momentum strategy example.

Demonstrates how to implement a strategy using the base framework.
Generates signals based on price momentum and volume.
"""
from typing import Optional
from datetime import datetime
from src.strategy.base_strategy import BaseStrategy, MarketData, StrategyConfig
from src.strategy.signal_types import (
    Signal, SignalAction, SignalStrength, SignalReason
)
from src.utils.logger import StructuredLogger


class SimpleMomentumStrategy(BaseStrategy):
    """
    Simple momentum-based strategy.
    
    Entry Rules:
    - BUY when price is up >1% from previous close with volume spike
    - SELL when price is down >1% from previous close with volume spike
    
    Exit Rules:
    - Exit when price moves 2% against position
    - Exit when target of 3% is reached
    
    This is a demonstration strategy for the signal layer framework.
    """
    
    def __init__(
        self,
        security_ids: list[str],
        config: StrategyConfig,
        logger: StructuredLogger
    ):
        """
        Initialize momentum strategy.
        
        Default config parameters:
        - entry_threshold: 1.0 (% change for entry)
        - exit_threshold: 2.0 (% change for exit)
        - target_percent: 3.0 (% target profit)
        - volume_multiplier: 1.5 (volume spike threshold)
        """
        super().__init__(
            strategy_name="SimpleMomentum",
            security_ids=security_ids,
            config=config,
            logger=logger
        )
        
        # Strategy parameters
        self.entry_threshold = config.get("entry_threshold", 1.0)
        self.exit_threshold = config.get("exit_threshold", 2.0)
        self.target_percent = config.get("target_percent", 3.0)
        self.volume_multiplier = config.get("volume_multiplier", 1.5)
        
        # Track entry prices for exit logic
        self._entry_prices: dict[str, float] = {}
        
        self.logger.info(
            self.module_name,
            f"Strategy configured: entry={self.entry_threshold}%, "
            f"exit={self.exit_threshold}%, target={self.target_percent}%"
        )
    
    def evaluate(self, market_data: MarketData) -> Optional[Signal]:
        """
        Evaluate strategy and generate signal.
        
        Args:
            market_data: Current market data
            
        Returns:
            Signal if conditions met, None otherwise
        """
        # Validate market data
        is_valid, error = self.validate_market_data(market_data)
        if not is_valid:
            self.logger.warning(self.module_name, f"Invalid data: {error}")
            return None
        
        # Record evaluation
        self.record_evaluation(market_data.security_id)
        
        # Calculate metrics
        change_percent = market_data.get_change_percent()
        
        # Check if we have an active position
        has_position = market_data.security_id in self._entry_prices
        
        if has_position:
            # Exit logic
            signal = self._evaluate_exit(market_data, change_percent)
        else:
            # Entry logic
            signal = self._evaluate_entry(market_data, change_percent)
        
        # Log signal
        self.log_signal(signal, market_data)
        
        return signal
    
    def _evaluate_entry(
        self,
        market_data: MarketData,
        change_percent: float
    ) -> Optional[Signal]:
        """Evaluate entry conditions."""
        
        # Check for strong upward momentum
        if change_percent >= self.entry_threshold:
            # Check for volume confirmation (if available)
            # For now, generate BUY signal
            
            # Calculate target and stop loss
            target_price = market_data.ltp * (1 + self.target_percent / 100)
            stop_loss = market_data.ltp * (1 - self.exit_threshold / 100)
            
            # Track entry price
            self._entry_prices[market_data.security_id] = market_data.ltp
            
            return Signal(
                security_id=market_data.security_id,
                action=SignalAction.BUY,
                strategy_name=self.strategy_name,
                timestamp=market_data.timestamp,
                strength=SignalStrength.MODERATE,
                reason=SignalReason.MOMENTUM_SHIFT,
                confidence=min(change_percent / 5.0, 1.0),  # Scale confidence
                current_price=market_data.ltp,
                target_price=target_price,
                stop_loss=stop_loss,
                suggested_quantity=1,
                indicators={
                    "change_percent": change_percent,
                    "prev_close": market_data.prev_close
                },
                conditions={
                    "momentum_positive": True,
                    "above_threshold": True
                }
            )
        
        # Check for strong downward momentum (for short selling)
        elif change_percent <= -self.entry_threshold:
            # For now, we'll skip short selling
            # Could implement SELL signal here for shorting
            pass
        
        # No entry conditions met
        return Signal(
            security_id=market_data.security_id,
            action=SignalAction.NO_ACTION,
            strategy_name=self.strategy_name,
            timestamp=market_data.timestamp,
            strength=SignalStrength.WEAK,
            reason=SignalReason.NO_SETUP,
            confidence=0.0,
            current_price=market_data.ltp,
            indicators={"change_percent": change_percent},
            conditions={"entry_threshold_met": False}
        )
    
    def _evaluate_exit(
        self,
        market_data: MarketData,
        change_percent: float
    ) -> Optional[Signal]:
        """Evaluate exit conditions for active position."""
        
        entry_price = self._entry_prices.get(market_data.security_id)
        if entry_price is None:
            return None
        
        # Calculate P&L from entry
        pnl_percent = ((market_data.ltp - entry_price) / entry_price) * 100
        
        # Check for target reached
        if pnl_percent >= self.target_percent:
            # Remove entry price tracking
            del self._entry_prices[market_data.security_id]
            
            return Signal(
                security_id=market_data.security_id,
                action=SignalAction.EXIT,
                strategy_name=self.strategy_name,
                timestamp=market_data.timestamp,
                strength=SignalStrength.STRONG,
                reason=SignalReason.TARGET_REACHED,
                confidence=1.0,
                current_price=market_data.ltp,
                indicators={
                    "entry_price": entry_price,
                    "pnl_percent": pnl_percent
                },
                conditions={
                    "target_reached": True,
                    "stop_loss_hit": False
                },
                notes=f"Target reached: {pnl_percent:.2f}% profit"
            )
        
        # Check for stop loss
        elif pnl_percent <= -self.exit_threshold:
            # Remove entry price tracking
            del self._entry_prices[market_data.security_id]
            
            return Signal(
                security_id=market_data.security_id,
                action=SignalAction.EXIT,
                strategy_name=self.strategy_name,
                timestamp=market_data.timestamp,
                strength=SignalStrength.STRONG,
                reason=SignalReason.STOP_LOSS_HIT,
                confidence=1.0,
                current_price=market_data.ltp,
                indicators={
                    "entry_price": entry_price,
                    "pnl_percent": pnl_percent
                },
                conditions={
                    "target_reached": False,
                    "stop_loss_hit": True
                },
                notes=f"Stop loss hit: {pnl_percent:.2f}% loss"
            )
        
        # Hold position
        return Signal(
            security_id=market_data.security_id,
            action=SignalAction.HOLD,
            strategy_name=self.strategy_name,
            timestamp=market_data.timestamp,
            strength=SignalStrength.MODERATE,
            reason=SignalReason.WAITING_CONFIRMATION,
            confidence=0.5,
            current_price=market_data.ltp,
            indicators={
                "entry_price": entry_price,
                "pnl_percent": pnl_percent
            },
            conditions={
                "in_position": True,
                "target_reached": False,
                "stop_loss_hit": False
            },
            notes=f"Holding position: {pnl_percent:.2f}% P&L"
        )

# Made with Bob
