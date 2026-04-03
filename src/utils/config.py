"""
Configuration management module.
Loads and validates environment variables for the broker connectivity service.
"""
import os
from typing import Optional
from dataclasses import dataclass


@dataclass
class Config:
    """Configuration container for the broker service."""
    
    dhan_client_id: str
    dhan_access_token: str
    health_check_interval: int = 60  # seconds
    max_retries: int = 3
    retry_delay: int = 2  # seconds
    log_file: str = "logs/system.log"
    
    @classmethod
    def from_env(cls) -> "Config":
        """
        Load configuration from environment variables.
        
        Returns:
            Config: Configuration object
            
        Raises:
            ValueError: If required environment variables are missing
        """
        client_id = os.getenv("DHAN_CLIENT_ID")
        access_token = os.getenv("DHAN_ACCESS_TOKEN")
        
        if not client_id:
            raise ValueError("DHAN_CLIENT_ID environment variable is required")
        if not access_token:
            raise ValueError("DHAN_ACCESS_TOKEN environment variable is required")
        
        return cls(
            dhan_client_id=client_id,
            dhan_access_token=access_token,
            health_check_interval=int(os.getenv("HEALTH_CHECK_INTERVAL", "60")),
            max_retries=int(os.getenv("MAX_RETRIES", "3")),
            retry_delay=int(os.getenv("RETRY_DELAY", "2")),
            log_file=os.getenv("LOG_FILE", "logs/system.log")
        )
    
    def validate(self) -> None:
        """
        Validate configuration values.
        
        Raises:
            ValueError: If configuration values are invalid
        """
        if self.health_check_interval < 1:
            raise ValueError("health_check_interval must be at least 1 second")
        if self.max_retries < 0:
            raise ValueError("max_retries must be non-negative")
        if self.retry_delay < 0:
            raise ValueError("retry_delay must be non-negative")

# Made with Bob
