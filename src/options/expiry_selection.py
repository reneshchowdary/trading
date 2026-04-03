"""
Expiry selection logic for NIFTY options.

Implements simple nearest weekly expiry selection.
"""
from datetime import datetime, timedelta
from typing import Optional
from src.utils.logger import StructuredLogger


class ExpirySelector:
    """
    Selects option expiry dates for NIFTY options.
    
    Uses simple nearest weekly expiry approach.
    NIFTY weekly options expire every Thursday.
    """
    
    # NIFTY weekly options expire on Thursday
    EXPIRY_DAY = 3  # Thursday (0=Monday, 6=Sunday)
    
    def __init__(self, logger: Optional[StructuredLogger] = None):
        """
        Initialize expiry selector.
        
        Args:
            logger: Structured logger instance
        """
        self.logger = logger
        self.module_name = "ExpirySelector"
        
        if self.logger:
            self.logger.info(
                self.module_name,
                "Initialized (weekly expiry: Thursday)"
            )
    
    def get_next_weekly_expiry(self, current_date: datetime) -> datetime:
        """
        Get next weekly expiry date.
        
        NIFTY weekly options expire every Thursday.
        If today is Thursday and market is still open, use today.
        Otherwise, find next Thursday.
        
        Args:
            current_date: Reference date (REQUIRED - must be provided for historical correctness)
            
        Returns:
            Next expiry date (Thursday)
        """
        # CRITICAL: current_date must be provided by caller
        # In backtesting, this must be the candle timestamp
        # In live trading, this must be the current market time
        
        # Get current day of week (0=Monday, 6=Sunday)
        current_day = current_date.weekday()
        
        # Calculate days until next Thursday
        if current_day <= self.EXPIRY_DAY:
            # Thursday is this week or today
            days_ahead = self.EXPIRY_DAY - current_day
        else:
            # Thursday is next week
            days_ahead = 7 - current_day + self.EXPIRY_DAY
        
        # If today is Thursday and it's before 3:30 PM, use today
        if days_ahead == 0 and current_date.hour < 15:
            expiry_date = current_date
        else:
            expiry_date = current_date + timedelta(days=days_ahead)
        
        # Set time to 3:30 PM (market close)
        expiry_date = expiry_date.replace(hour=15, minute=30, second=0, microsecond=0)
        
        if self.logger:
            days_to_expiry = self.get_days_to_expiry(expiry_date, current_date)
            self.logger.info(
                self.module_name,
                f"Selected expiry: {expiry_date.strftime('%d-%b-%Y %H:%M')} "
                f"(current: {current_date.strftime('%d-%b-%Y %H:%M')}, "
                f"DTE: {days_to_expiry:.2f} days)"
            )
        
        return expiry_date
    
    def get_days_to_expiry(self, expiry_date: datetime, current_date: datetime) -> float:
        """
        Calculate precise days remaining to expiry using total_seconds().
        
        This ensures accurate time-based calculations without truncation.
        
        Args:
            expiry_date: Expiry date
            current_date: Reference date (REQUIRED - must be candle timestamp in backtesting)
            
        Returns:
            Precise days to expiry (float)
        """
        # Use total_seconds() for precise calculation
        time_diff_seconds = (expiry_date - current_date).total_seconds()
        days = time_diff_seconds / 86400.0  # 86400 seconds in a day
        
        if self.logger:
            self.logger.debug(
                self.module_name,
                f"Days to expiry: {days:.2f} (expiry: {expiry_date.strftime('%d-%b-%Y %H:%M')})"
            )
        
        return days
    
    def is_expiry_too_close(
        self,
        expiry_date: datetime,
        current_date: datetime,
        min_days: int = 1
    ) -> bool:
        """
        Check if expiry is too close for new positions.
        
        Args:
            expiry_date: Expiry date to check
            current_date: Reference date (REQUIRED - must be candle timestamp in backtesting)
            min_days: Minimum days required (default: 1)
            
        Returns:
            True if expiry is too close
        """
        days_remaining = self.get_days_to_expiry(expiry_date, current_date)
        
        is_too_close = days_remaining < min_days
        
        if is_too_close and self.logger:
            self.logger.warning(
                self.module_name,
                f"Expiry too close: {days_remaining} days remaining "
                f"(minimum: {min_days})"
            )
        
        return is_too_close
    
    def should_roll_position(
        self,
        current_expiry: datetime,
        current_date: datetime,
        roll_days_before: int = 2
    ) -> bool:
        """
        Check if position should be rolled to next expiry.
        
        Args:
            current_expiry: Current position expiry
            current_date: Reference date (REQUIRED - must be candle timestamp in backtesting)
            roll_days_before: Days before expiry to roll (default: 2)
            
        Returns:
            True if position should be rolled
        """
        days_remaining = self.get_days_to_expiry(current_expiry, current_date)
        
        should_roll = days_remaining <= roll_days_before
        
        if should_roll and self.logger:
            self.logger.info(
                self.module_name,
                f"Position should be rolled: {days_remaining} days remaining "
                f"(threshold: {roll_days_before})"
            )
        
        return should_roll


# Made with Bob