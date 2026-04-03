"""
Structured logging module for the broker connectivity service.
Provides consistent, production-ready logging with proper formatting.
"""
import logging
import sys
from pathlib import Path
from typing import Optional
from datetime import datetime


class StructuredLogger:
    """
    Structured logger that outputs logs with consistent formatting.
    Includes timestamp, service name, module name, level, and message.
    """
    
    def __init__(
        self,
        service_name: str,
        log_file: str,
        level: int = logging.INFO
    ):
        """
        Initialize the structured logger.
        
        Args:
            service_name: Name of the service for log identification
            log_file: Path to the log file
            level: Logging level (default: INFO)
        """
        self.service_name = service_name
        self.log_file = log_file
        self.logger = logging.getLogger(service_name)
        self.logger.setLevel(level)
        
        # Prevent duplicate handlers
        if self.logger.handlers:
            self.logger.handlers.clear()
        
        # Create log directory if it doesn't exist
        log_path = Path(log_file)
        log_path.parent.mkdir(parents=True, exist_ok=True)
        
        # Create formatter
        formatter = logging.Formatter(
            fmt='%(asctime)s | %(service_name)s | %(module_name)s | %(levelname)s | %(message)s',
            datefmt='%Y-%m-%d %H:%M:%S'
        )
        
        # File handler
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(level)
        file_handler.setFormatter(formatter)
        self.logger.addHandler(file_handler)
        
        # Console handler
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_handler.setFormatter(formatter)
        self.logger.addHandler(console_handler)
    
    def _log(
        self,
        level: int,
        module_name: str,
        message: str,
        error: Optional[Exception] = None
    ) -> None:
        """
        Internal logging method with structured format.
        
        Args:
            level: Logging level
            module_name: Name of the module generating the log
            message: Log message
            error: Optional exception object
        """
        extra = {
            'service_name': self.service_name,
            'module_name': module_name
        }
        
        if error:
            message = f"{message} | Error: {type(error).__name__}: {str(error)}"
        
        self.logger.log(level, message, extra=extra)
    
    def info(self, module_name: str, message: str) -> None:
        """Log an info message."""
        self._log(logging.INFO, module_name, message)
    
    def warning(self, module_name: str, message: str, error: Optional[Exception] = None) -> None:
        """Log a warning message."""
        self._log(logging.WARNING, module_name, message, error)
    
    def error(self, module_name: str, message: str, error: Optional[Exception] = None) -> None:
        """Log an error message."""
        self._log(logging.ERROR, module_name, message, error)
    
    def critical(self, module_name: str, message: str, error: Optional[Exception] = None) -> None:
        """Log a critical message."""
        self._log(logging.CRITICAL, module_name, message, error)
    
    def debug(self, module_name: str, message: str) -> None:
        """Log a debug message."""
        self._log(logging.DEBUG, module_name, message)


def create_logger(service_name: str, log_file: str) -> StructuredLogger:
    """
    Factory function to create a structured logger.
    
    Args:
        service_name: Name of the service
        log_file: Path to the log file
        
    Returns:
        StructuredLogger: Configured logger instance
    """
    return StructuredLogger(service_name, log_file)

# Made with Bob
