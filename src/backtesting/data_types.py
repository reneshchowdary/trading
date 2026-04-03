"""
Historical data structures for backtesting.

Defines data types for loading, validating, and normalizing historical market data.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List
from enum import Enum


class TimeFrame(Enum):
    """Supported timeframes for historical data."""
    TICK = "tick"
    MINUTE_1 = "1min"
    MINUTE_5 = "5min"
    MINUTE_15 = "15min"
    HOUR_1 = "1hour"
    DAY = "day"


@dataclass
class HistoricalCandle:
    """
    Single candle/bar of historical data.
    
    Represents OHLCV data for a specific time period.
    """
    security_id: str
    timestamp: datetime
    open: float
    high: float
    low: float
    close: float
    volume: int
    timeframe: TimeFrame
    
    # Optional fields
    oi: Optional[int] = None  # Open interest (for derivatives)
    trades: Optional[int] = None  # Number of trades
    
    def is_valid(self) -> bool:
        """
        Validate candle data.
        
        Returns:
            True if candle data is valid
        """
        # Price validation
        if self.open <= 0 or self.high <= 0 or self.low <= 0 or self.close <= 0:
            return False
        
        # High/Low validation
        if self.high < self.low:
            return False
        
        # OHLC consistency
        if self.high < max(self.open, self.close):
            return False
        
        if self.low > min(self.open, self.close):
            return False
        
        # Volume validation
        if self.volume < 0:
            return False
        
        return True
    
    def to_market_data_dict(self) -> dict:
        """
        Convert to format compatible with strategy MarketData.
        
        Returns:
            Dictionary with market data fields
        """
        return {
            "security_id": self.security_id,
            "timestamp": self.timestamp.isoformat(),
            "LTP": self.close,
            "open": self.open,
            "high": self.high,
            "low": self.low,
            "close": self.close,
            "prev_close": self.open,  # Approximation for backtesting
            "volume": self.volume,
            "OI": self.oi or 0
        }


@dataclass
class DataQuality:
    """
    Data quality metrics for historical data.
    
    Tracks issues found during data loading and validation.
    """
    total_candles: int = 0
    valid_candles: int = 0
    invalid_candles: int = 0
    missing_data_points: int = 0
    duplicate_timestamps: int = 0
    out_of_sequence: int = 0
    
    @property
    def validity_rate(self) -> float:
        """Calculate percentage of valid candles."""
        if self.total_candles == 0:
            return 0.0
        return (self.valid_candles / self.total_candles) * 100
    
    @property
    def has_issues(self) -> bool:
        """Check if any data quality issues exist."""
        return (
            self.invalid_candles > 0 or
            self.missing_data_points > 0 or
            self.duplicate_timestamps > 0 or
            self.out_of_sequence > 0
        )
    
    def to_dict(self) -> dict:
        """Convert to dictionary for logging."""
        return {
            "total_candles": self.total_candles,
            "valid_candles": self.valid_candles,
            "invalid_candles": self.invalid_candles,
            "missing_data_points": self.missing_data_points,
            "duplicate_timestamps": self.duplicate_timestamps,
            "out_of_sequence": self.out_of_sequence,
            "validity_rate": f"{self.validity_rate:.2f}%"
        }


@dataclass
class HistoricalDataset:
    """
    Complete historical dataset for backtesting.
    
    Contains validated and normalized candles for one or more securities.
    """
    security_id: str
    timeframe: TimeFrame
    candles: List[HistoricalCandle]
    start_date: datetime
    end_date: datetime
    quality: DataQuality
    validation_metadata: Optional[dict] = None  # Metadata from strict 15-minute validation
    
    def __len__(self) -> int:
        """Return number of candles."""
        return len(self.candles)
    
    def get_date_range(self) -> tuple[datetime, datetime]:
        """Get actual date range of data."""
        if not self.candles:
            return self.start_date, self.end_date
        return self.candles[0].timestamp, self.candles[-1].timestamp
    
    def get_candle_at_index(self, index: int) -> Optional[HistoricalCandle]:
        """
        Get candle at specific index.
        
        Args:
            index: Index in candles list
            
        Returns:
            Candle or None if index out of range
        """
        if 0 <= index < len(self.candles):
            return self.candles[index]
        return None
    
    def get_summary(self) -> dict:
        """
        Get dataset summary.
        
        Returns:
            Dictionary with dataset information
        """
        actual_start, actual_end = self.get_date_range()
        
        return {
            "security_id": self.security_id,
            "timeframe": self.timeframe.value,
            "total_candles": len(self.candles),
            "requested_range": {
                "start": self.start_date.isoformat(),
                "end": self.end_date.isoformat()
            },
            "actual_range": {
                "start": actual_start.isoformat(),
                "end": actual_end.isoformat()
            },
            "quality": self.quality.to_dict()
        }


@dataclass
class DataLoadConfig:
    """
    Configuration for loading historical data.
    
    Defines what data to load and how to validate it.
    """
    security_id: str
    start_date: datetime
    end_date: datetime
    timeframe: TimeFrame
    
    # Validation settings
    validate_ohlc: bool = True
    validate_sequence: bool = True
    remove_invalid: bool = True
    fill_missing: bool = False
    
    # Data source settings
    source_file: Optional[str] = None
    source_format: str = "csv"  # csv, json, parquet
    
    def to_dict(self) -> dict:
        """Convert to dictionary for logging."""
        return {
            "security_id": self.security_id,
            "start_date": self.start_date.isoformat(),
            "end_date": self.end_date.isoformat(),
            "timeframe": self.timeframe.value,
            "validate_ohlc": self.validate_ohlc,
            "validate_sequence": self.validate_sequence,
            "remove_invalid": self.remove_invalid,
            "fill_missing": self.fill_missing,
            "source_file": self.source_file,
            "source_format": self.source_format
        }

# Made with Bob
