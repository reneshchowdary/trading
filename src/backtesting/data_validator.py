"""
Strict data validator for 15-minute NIFTY candles.

Enforces that only real 15-minute historical data is used for backtesting.
Rejects synthetic, daily, or incorrectly formatted data.
"""
from typing import Tuple, Optional
from datetime import datetime, timedelta
import pandas as pd
from src.utils.logger import StructuredLogger


class DataValidator:
    """
    Validates that historical data meets strict requirements for production backtesting.
    
    Requirements:
    - Must be 15-minute candles
    - Must be chronologically ordered
    - Must have consistent intervals
    - Must be real data (not synthetic placeholders)
    """
    
    REQUIRED_TIMEFRAME_MINUTES = 15
    ALLOWED_TOLERANCE_SECONDS = 60  # Allow 1 minute tolerance for market gaps
    
    def __init__(self, logger: StructuredLogger):
        """
        Initialize data validator.
        
        Args:
            logger: Structured logger
        """
        self.logger = logger
        self.module_name = "DataValidator"
        
        self.logger.info(
            self.module_name,
            f"Initialized: Required timeframe = {self.REQUIRED_TIMEFRAME_MINUTES} minutes"
        )
    
    def validate_dataset(
        self,
        df: pd.DataFrame,
        file_path: str
    ) -> Tuple[bool, str, dict]:
        """
        Validate that dataset meets all requirements.
        
        Args:
            df: DataFrame with historical data
            file_path: Path to data file
            
        Returns:
            Tuple of (is_valid, error_message, metadata)
        """
        self.logger.info(
            self.module_name,
            f"Validating dataset: {file_path}"
        )
        
        metadata = {
            'file_path': file_path,
            'total_rows': len(df),
            'timeframe': None,
            'is_synthetic': None,
            'date_range': None,
            'validation_passed': False
        }
        
        # Check required columns
        required_cols = ['timestamp', 'open', 'high', 'low', 'close']
        missing_cols = [col for col in required_cols if col not in df.columns]
        if missing_cols:
            error = f"Missing required columns: {missing_cols}"
            self.logger.error(self.module_name, error)
            return False, error, metadata
        
        # Parse timestamps
        try:
            df['timestamp'] = pd.to_datetime(df['timestamp'])
        except Exception as e:
            error = f"Failed to parse timestamps: {e}"
            self.logger.error(self.module_name, error)
            return False, error, metadata
        
        # Check chronological order
        if not df['timestamp'].is_monotonic_increasing:
            error = "Data is not in chronological order"
            self.logger.error(self.module_name, error)
            return False, error, metadata
        
        # Detect timeframe
        timeframe_minutes, is_consistent = self._detect_timeframe(df)
        metadata['timeframe'] = f"{timeframe_minutes} minutes" if timeframe_minutes else "Unknown"
        
        if not is_consistent:
            error = "Inconsistent time intervals detected"
            self.logger.error(self.module_name, error)
            return False, error, metadata
        
        # Enforce 15-minute requirement
        if timeframe_minutes != self.REQUIRED_TIMEFRAME_MINUTES:
            error = (
                f"Invalid timeframe: {timeframe_minutes} minutes. "
                f"This system requires {self.REQUIRED_TIMEFRAME_MINUTES}-minute candles only."
            )
            self.logger.error(self.module_name, error)
            return False, error, metadata
        
        # Check if data appears synthetic
        is_synthetic = self._detect_synthetic_data(df, file_path)
        metadata['is_synthetic'] = is_synthetic
        
        if is_synthetic:
            error = (
                "Dataset appears to be synthetic or placeholder data. "
                "Production backtesting requires real historical NIFTY data."
            )
            self.logger.warning(self.module_name, error)
            return False, error, metadata
        
        # Get date range
        metadata['date_range'] = {
            'start': df['timestamp'].min().isoformat(),
            'end': df['timestamp'].max().isoformat(),
            'days': (df['timestamp'].max() - df['timestamp'].min()).days
        }
        
        # All validations passed
        metadata['validation_passed'] = True
        
        self.logger.info(
            self.module_name,
            f"✅ Validation passed: {len(df)} candles, "
            f"{timeframe_minutes}-minute intervals, "
            f"Real data from {metadata['date_range']['start']} to {metadata['date_range']['end']}"
        )
        
        return True, "", metadata
    
    def _detect_timeframe(self, df: pd.DataFrame) -> Tuple[Optional[int], bool]:
        """
        Detect timeframe by analyzing intervals between candles.
        
        Args:
            df: DataFrame with timestamp column
            
        Returns:
            Tuple of (timeframe_minutes, is_consistent)
        """
        if len(df) < 2:
            return None, False
        
        # Calculate intervals
        intervals = df['timestamp'].diff().dropna()
        
        # Get most common interval
        most_common_interval = intervals.mode()
        if len(most_common_interval) == 0:
            return None, False
        
        most_common_minutes = int(most_common_interval.iloc[0].total_seconds() / 60)
        
        # Check consistency (allow some gaps for market hours)
        tolerance = timedelta(seconds=self.ALLOWED_TOLERANCE_SECONDS)
        expected_interval = timedelta(minutes=most_common_minutes)
        
        # Count intervals that match expected (within tolerance)
        matching = sum(
            abs((interval - expected_interval).total_seconds()) <= self.ALLOWED_TOLERANCE_SECONDS
            for interval in intervals
        )
        
        consistency_ratio = matching / len(intervals)
        is_consistent = consistency_ratio >= 0.80  # 80% of intervals should match
        
        self.logger.info(
            self.module_name,
            f"Detected timeframe: {most_common_minutes} minutes "
            f"(consistency: {consistency_ratio*100:.1f}%)"
        )
        
        return most_common_minutes, is_consistent
    
    def _detect_synthetic_data(self, df: pd.DataFrame, file_path: str) -> bool:
        """
        Detect if data appears to be synthetic or placeholder.
        
        Args:
            df: DataFrame with data
            file_path: Path to data file
            
        Returns:
            True if data appears synthetic
        """
        # Check filename for synthetic indicators
        file_path_lower = file_path.lower()
        synthetic_keywords = ['synthetic', 'sample', 'test', 'dummy', 'placeholder', 'generated']
        
        if any(keyword in file_path_lower for keyword in synthetic_keywords):
            self.logger.warning(
                self.module_name,
                f"Filename contains synthetic indicator: {file_path}"
            )
            return True
        
        # Check for suspiciously round numbers (common in synthetic data)
        if 'volume' in df.columns:
            # Real volume data is rarely perfectly round
            volume_values = df['volume'].values
            round_volumes = sum(v % 100000 == 0 for v in volume_values if v > 0)
            if round_volumes / len(volume_values) > 0.5:
                self.logger.warning(
                    self.module_name,
                    f"Suspiciously round volume values: {round_volumes}/{len(volume_values)}"
                )
                return True
        
        # Check for unrealistic price patterns
        price_changes = df['close'].pct_change().abs()
        if price_changes.max() > 0.10:  # 10% single-candle move is suspicious for 15-min
            self.logger.warning(
                self.module_name,
                f"Unrealistic price movement detected: {price_changes.max()*100:.1f}% in single candle"
            )
            return True
        
        # Check for too-perfect OHLC relationships (synthetic data often has this)
        if len(df) > 10:
            # In real data, close is rarely exactly at high or low
            close_at_high = (df['close'] == df['high']).sum()
            close_at_low = (df['close'] == df['low']).sum()
            extreme_closes = (close_at_high + close_at_low) / len(df)
            
            if extreme_closes > 0.3:  # More than 30% is suspicious
                self.logger.warning(
                    self.module_name,
                    f"Suspicious OHLC pattern: {extreme_closes*100:.1f}% closes at extremes"
                )
                return True
        
        return False
    
    def get_validation_summary(self, metadata: dict) -> str:
        """
        Generate human-readable validation summary.
        
        Args:
            metadata: Validation metadata
            
        Returns:
            Formatted summary string
        """
        lines = [
            "="*70,
            "DATA VALIDATION SUMMARY",
            "="*70,
            f"File: {metadata.get('file_path', 'N/A')}",
            f"Total Candles: {metadata.get('total_rows', 0)}",
            f"Timeframe: {metadata.get('timeframe', 'Unknown')}",
            f"Data Source: {'SYNTHETIC' if metadata.get('is_synthetic') else 'REAL'}",
        ]
        
        if metadata.get('date_range'):
            dr = metadata['date_range']
            lines.extend([
                f"Date Range: {dr['start']} to {dr['end']}",
                f"Duration: {dr['days']} days"
            ])
        
        lines.append(
            f"Validation: {'✅ PASSED' if metadata.get('validation_passed') else '❌ FAILED'}"
        )
        lines.append("="*70)
        
        return "\n".join(lines)


# Made with Bob