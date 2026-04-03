"""
Market hours validation for Indian stock exchanges.
Simple time-based checker for NSE/BSE trading hours.
"""
from datetime import datetime, time, timedelta
from enum import Enum
from typing import Optional, Tuple
from src.utils.logger import StructuredLogger


class MarketSession(Enum):
    """Market session types."""
    PRE_OPEN = "PRE_OPEN"
    REGULAR = "REGULAR"
    CLOSED = "CLOSED"
    POST_CLOSE = "POST_CLOSE"


class MarketHoursChecker:
    """
    Validates if market is open for trading.
    
    NSE/BSE Regular Trading Hours:
    - Pre-open: 09:00 - 09:15
    - Regular: 09:15 - 15:30
    - Post-close: 15:30 onwards
    
    Note: Does not check for holidays. Assumes weekdays are trading days.
    For production, integrate with holiday calendar API.
    """
    
    # NSE/BSE trading hours (IST)
    PRE_OPEN_START = time(9, 0)
    PRE_OPEN_END = time(9, 15)
    REGULAR_START = time(9, 15)
    REGULAR_END = time(15, 30)
    
    def __init__(self, logger: StructuredLogger):
        """
        Initialize market hours checker.
        
        Args:
            logger: Structured logger instance
        """
        self.logger = logger
        self.module_name = "MarketHours"
        
        self.logger.info(
            self.module_name,
            f"MarketHoursChecker initialized (Regular: {self.REGULAR_START} - {self.REGULAR_END})"
        )
    
    def is_market_open(self, check_time: Optional[datetime] = None) -> bool:
        """
        Check if market is currently open for regular trading.
        
        Args:
            check_time: Time to check (defaults to now)
            
        Returns:
            True if market is open
        """
        if check_time is None:
            check_time = datetime.now()
        
        session = self.get_market_session(check_time)
        is_open = session == MarketSession.REGULAR
        
        self.logger.info(
            self.module_name,
            f"Market status at {check_time.strftime('%H:%M:%S')}: "
            f"{'OPEN' if is_open else 'CLOSED'} (session: {session.value})"
        )
        
        return is_open
    
    def get_market_session(self, check_time: Optional[datetime] = None) -> MarketSession:
        """
        Get current market session.
        
        Args:
            check_time: Time to check (defaults to now)
            
        Returns:
            MarketSession enum
        """
        if check_time is None:
            check_time = datetime.now()
        
        # Check if weekend
        if check_time.weekday() >= 5:  # Saturday=5, Sunday=6
            return MarketSession.CLOSED
        
        current_time = check_time.time()
        
        # Check session
        if current_time < self.PRE_OPEN_START:
            return MarketSession.CLOSED
        elif self.PRE_OPEN_START <= current_time < self.PRE_OPEN_END:
            return MarketSession.PRE_OPEN
        elif self.REGULAR_START <= current_time < self.REGULAR_END:
            return MarketSession.REGULAR
        else:
            return MarketSession.POST_CLOSE
    
    def can_place_order(self, check_time: Optional[datetime] = None) -> Tuple[bool, str]:
        """
        Check if orders can be placed.
        
        Args:
            check_time: Time to check (defaults to now)
            
        Returns:
            (can_place, reason) tuple
        """
        if check_time is None:
            check_time = datetime.now()
        
        session = self.get_market_session(check_time)
        
        if session == MarketSession.REGULAR:
            return True, "Market is open"
        elif session == MarketSession.PRE_OPEN:
            return False, "Market in pre-open session (orders not accepted)"
        elif session == MarketSession.POST_CLOSE:
            return False, f"Market closed at {self.REGULAR_END.strftime('%H:%M')}"
        else:
            return False, "Market is closed"
    
    def time_until_open(self, check_time: Optional[datetime] = None) -> Optional[int]:
        """
        Get seconds until market opens.
        
        Args:
            check_time: Time to check (defaults to now)
            
        Returns:
            Seconds until open, or None if market is open
        """
        if check_time is None:
            check_time = datetime.now()
        
        if self.is_market_open(check_time):
            return None
        
        session = self.get_market_session(check_time)
        
        if session == MarketSession.PRE_OPEN:
            # Calculate seconds until regular session
            open_time = datetime.combine(check_time.date(), self.REGULAR_START)
            delta = open_time - check_time
            return int(delta.total_seconds())
        
        elif session == MarketSession.CLOSED:
            # Calculate seconds until pre-open tomorrow (if after hours)
            if check_time.time() >= self.REGULAR_END:
                # Market closed for today, open tomorrow
                next_day = check_time.date()
                # Skip to next weekday if weekend
                while True:
                    next_day = datetime.combine(
                        next_day,
                        time(0, 0)
                    ) + timedelta(days=1)
                    if next_day.weekday() < 5:  # Weekday
                        break
                    next_day = next_day.date()
                
                open_time = datetime.combine(next_day, self.REGULAR_START)
            else:
                # Before market open today
                open_time = datetime.combine(check_time.date(), self.REGULAR_START)
            
            delta = open_time - check_time
            return int(delta.total_seconds())
        
        return None
    
    def time_until_close(self, check_time: Optional[datetime] = None) -> Optional[int]:
        """
        Get seconds until market closes.
        
        Args:
            check_time: Time to check (defaults to now)
            
        Returns:
            Seconds until close, or None if market is closed
        """
        if check_time is None:
            check_time = datetime.now()
        
        if not self.is_market_open(check_time):
            return None
        
        close_time = datetime.combine(check_time.date(), self.REGULAR_END)
        delta = close_time - check_time
        return int(delta.total_seconds())
    
    def get_market_status(self, check_time: Optional[datetime] = None) -> dict:
        """
        Get comprehensive market status.
        
        Args:
            check_time: Time to check (defaults to now)
            
        Returns:
            Dictionary with market status information
        """
        if check_time is None:
            check_time = datetime.now()
        
        session = self.get_market_session(check_time)
        is_open = session == MarketSession.REGULAR
        can_place, reason = self.can_place_order(check_time)
        
        status = {
            "timestamp": check_time.isoformat(),
            "is_open": is_open,
            "session": session.value,
            "can_place_orders": can_place,
            "reason": reason,
            "current_time": check_time.strftime("%H:%M:%S"),
            "is_weekend": check_time.weekday() >= 5
        }
        
        if is_open:
            status["time_until_close_seconds"] = self.time_until_close(check_time)
        else:
            status["time_until_open_seconds"] = self.time_until_open(check_time)
        
        return status


# Made with Bob