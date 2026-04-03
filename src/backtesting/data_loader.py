"""
Historical data loader.

Loads, validates, and normalizes historical market data from various sources.

STRICT REQUIREMENT: Only 15-minute NIFTY candles are supported for production backtesting.
"""
import csv
import json
import pandas as pd
from pathlib import Path
from datetime import datetime
from typing import List, Optional

from src.backtesting.data_types import (
    HistoricalCandle,
    HistoricalDataset,
    DataQuality,
    DataLoadConfig,
    TimeFrame
)
from src.backtesting.data_validator import DataValidator
from src.utils.logger import StructuredLogger


class DataLoader:
    """
    Loads and validates historical market data.
    
    Supports multiple data formats and performs comprehensive validation.
    """
    
    def __init__(self, logger: StructuredLogger):
        """
        Initialize data loader.
        
        Args:
            logger: Structured logger instance
        """
        self.logger = logger
        self.module_name = "DataLoader"
        self.validator = DataValidator(logger)
    
    def load_data(self, config: DataLoadConfig) -> HistoricalDataset:
        """
        Load historical data according to configuration.
        
        STRICT REQUIREMENT: Only 15-minute NIFTY candles are supported.
        
        Args:
            config: Data load configuration
            
        Returns:
            Historical dataset with validated candles
            
        Raises:
            ValueError: If data does not meet 15-minute requirement
        """
        self.logger.info(
            self.module_name,
            f"Loading historical data: {config.security_id} "
            f"from {config.start_date.date()} to {config.end_date.date()}"
        )
        
        # Load raw data based on format
        if config.source_format == "csv":
            raw_candles = self._load_csv(config)
        elif config.source_format == "json":
            raw_candles = self._load_json(config)
        else:
            raise ValueError(f"Unsupported format: {config.source_format}")
        
        self.logger.info(
            self.module_name,
            f"Loaded {len(raw_candles)} raw candles"
        )
        
        # STRICT VALIDATION: Enforce 15-minute requirement
        df = self._candles_to_dataframe(raw_candles)
        is_valid, error_msg, validation_metadata = self.validator.validate_dataset(
            df,
            config.source_file or "unknown"
        )
        
        if not is_valid:
            self.logger.error(
                self.module_name,
                f"Data validation failed: {error_msg}"
            )
            self.logger.error(
                self.module_name,
                f"Validation metadata: {validation_metadata}"
            )
            raise ValueError(
                f"Data validation failed: {error_msg}\n\n"
                f"REQUIREMENT: Only 15-minute NIFTY candles are supported for production backtesting.\n"
                f"Please provide real historical data with exactly 15-minute intervals.\n\n"
                f"Validation details:\n"
                f"  Timeframe detected: {validation_metadata.get('timeframe', 'unknown')}\n"
                f"  Data source: {validation_metadata.get('data_source', 'unknown')}\n"
                f"  Is synthetic: {validation_metadata.get('is_synthetic', 'unknown')}\n\n"
                f"See DATA_PREPARATION_GUIDE.md for instructions on obtaining real data."
            )
        
        self.logger.info(
            self.module_name,
            f"Data validation passed: {validation_metadata.get('timeframe')} timeframe, "
            f"{'SYNTHETIC' if validation_metadata.get('is_synthetic') else 'REAL'} data"
        )
        
        # Validate and normalize
        validated_candles, quality = self._validate_candles(
            raw_candles,
            config
        )
        
        # Create dataset with validation metadata
        dataset = HistoricalDataset(
            security_id=config.security_id,
            timeframe=config.timeframe,
            candles=validated_candles,
            start_date=config.start_date,
            end_date=config.end_date,
            quality=quality
        )
        
        # Store validation metadata for reporting
        dataset.validation_metadata = validation_metadata
        
        # Log quality metrics
        self.logger.info(
            self.module_name,
            f"Data quality: {quality.valid_candles}/{quality.total_candles} valid "
            f"({quality.validity_rate:.2f}%)"
        )
        
        if quality.has_issues:
            self.logger.warning(
                self.module_name,
                f"Data quality issues detected: {quality.to_dict()}"
            )
        
        return dataset
    
    def _load_csv(self, config: DataLoadConfig) -> List[HistoricalCandle]:
        """
        Load data from CSV file.
        
        Expected CSV format:
        timestamp,open,high,low,close,volume
        
        Args:
            config: Data load configuration
            
        Returns:
            List of historical candles
        """
        if not config.source_file:
            raise ValueError("source_file required for CSV format")
        
        file_path = Path(config.source_file)
        if not file_path.exists():
            raise FileNotFoundError(f"Data file not found: {config.source_file}")
        
        candles = []
        
        with open(file_path, 'r') as f:
            reader = csv.DictReader(f)
            
            for row in reader:
                try:
                    candle = self._parse_csv_row(row, config)
                    if candle:
                        candles.append(candle)
                except Exception as e:
                    self.logger.warning(
                        self.module_name,
                        f"Failed to parse row: {e}"
                    )
        
        return candles
    
    def _parse_csv_row(
        self,
        row: dict,
        config: DataLoadConfig
    ) -> Optional[HistoricalCandle]:
        """
        Parse a single CSV row into a candle.
        
        Args:
            row: CSV row as dictionary
            config: Data load configuration
            
        Returns:
            Historical candle or None if parsing fails
        """
        try:
            # Parse timestamp (support multiple formats)
            timestamp_str = row.get('timestamp') or row.get('date') or row.get('datetime')
            if not timestamp_str:
                return None
            
            # Try different timestamp formats
            timestamp = None
            for fmt in [
                "%Y-%m-%d %H:%M:%S",
                "%Y-%m-%d",
                "%d-%m-%Y %H:%M:%S",
                "%d-%m-%Y"
            ]:
                try:
                    timestamp = datetime.strptime(timestamp_str, fmt)
                    break
                except ValueError:
                    continue
            
            if not timestamp:
                return None
            
            # Filter by date range
            if timestamp < config.start_date or timestamp > config.end_date:
                return None
            
            # Parse OHLCV
            candle = HistoricalCandle(
                security_id=config.security_id,
                timestamp=timestamp,
                open=float(row['open']),
                high=float(row['high']),
                low=float(row['low']),
                close=float(row['close']),
                volume=int(float(row.get('volume', 0))),
                timeframe=config.timeframe,
                oi=int(float(row['oi'])) if 'oi' in row else None,
                trades=int(float(row['trades'])) if 'trades' in row else None
            )
            
            return candle
            
        except (KeyError, ValueError) as e:
            self.logger.debug(
                self.module_name,
                f"Row parse error: {e}"
            )
            return None
    
    def _load_json(self, config: DataLoadConfig) -> List[HistoricalCandle]:
        """
        Load data from JSON file.
        
        Args:
            config: Data load configuration
            
        Returns:
            List of historical candles
        """
        if not config.source_file:
            raise ValueError("source_file required for JSON format")
        
        file_path = Path(config.source_file)
        if not file_path.exists():
            raise FileNotFoundError(f"Data file not found: {config.source_file}")
        
        with open(file_path, 'r') as f:
            data = json.load(f)
        
        candles = []
        
        # Expect array of candle objects
        for item in data:
            try:
                timestamp = datetime.fromisoformat(item['timestamp'])
                
                # Filter by date range
                if timestamp < config.start_date or timestamp > config.end_date:
                    continue
                
                candle = HistoricalCandle(
                    security_id=config.security_id,
                    timestamp=timestamp,
                    open=float(item['open']),
                    high=float(item['high']),
                    low=float(item['low']),
                    close=float(item['close']),
                    volume=int(item.get('volume', 0)),
                    timeframe=config.timeframe,
                    oi=int(item['oi']) if 'oi' in item else None,
                    trades=int(item['trades']) if 'trades' in item else None
                )
                
                candles.append(candle)
                
            except (KeyError, ValueError) as e:
                self.logger.warning(
                    self.module_name,
                    f"Failed to parse JSON item: {e}"
                )
        
        return candles
    
    def _validate_candles(
        self,
        candles: List[HistoricalCandle],
        config: DataLoadConfig
    ) -> tuple[List[HistoricalCandle], DataQuality]:
        """
        Validate and normalize candles.
        
        Args:
            candles: Raw candles to validate
            config: Data load configuration
            
        Returns:
            Tuple of (validated_candles, quality_metrics)
        """
        quality = DataQuality()
        quality.total_candles = len(candles)
        
        validated = []
        prev_timestamp = None
        
        for candle in candles:
            # OHLC validation
            if config.validate_ohlc:
                if not candle.is_valid():
                    quality.invalid_candles += 1
                    if not config.remove_invalid:
                        validated.append(candle)
                    continue
            
            # Sequence validation
            if config.validate_sequence and prev_timestamp:
                if candle.timestamp <= prev_timestamp:
                    quality.out_of_sequence += 1
                    if not config.remove_invalid:
                        validated.append(candle)
                    continue
                
                # Check for duplicate timestamps
                if candle.timestamp == prev_timestamp:
                    quality.duplicate_timestamps += 1
                    continue
            
            # Candle is valid
            quality.valid_candles += 1
            validated.append(candle)
            prev_timestamp = candle.timestamp
        
        # Sort by timestamp to ensure correct order
        validated.sort(key=lambda c: c.timestamp)
        
        return validated, quality
    
    def _candles_to_dataframe(self, candles: List[HistoricalCandle]) -> pd.DataFrame:
        """
        Convert candles to DataFrame for validation.
        
        Args:
            candles: List of historical candles
            
        Returns:
            DataFrame with timestamp, open, high, low, close, volume
        """
        data = {
            'timestamp': [c.timestamp for c in candles],
            'open': [c.open for c in candles],
            'high': [c.high for c in candles],
            'low': [c.low for c in candles],
            'close': [c.close for c in candles],
            'volume': [c.volume for c in candles]
        }
        return pd.DataFrame(data)

# Made with Bob
