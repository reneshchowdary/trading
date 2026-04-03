"""
Health monitoring service for the broker connectivity.
Performs periodic health checks and maintains service status.
"""
import time
import threading
from typing import Callable, Optional
from src.utils.logger import StructuredLogger


class HealthMonitor:
    """
    Monitors broker connectivity health at regular intervals.
    Runs health checks in a separate thread to avoid blocking main operations.
    """
    
    def __init__(
        self,
        health_check_func: Callable[[], bool],
        logger: StructuredLogger,
        check_interval: int = 60
    ):
        """
        Initialize the health monitor.
        
        Args:
            health_check_func: Function to call for health checks
            logger: Structured logger instance
            check_interval: Interval between health checks in seconds
        """
        self.health_check_func = health_check_func
        self.logger = logger
        self.check_interval = check_interval
        self.module_name = "HealthMonitor"
        
        self._running = False
        self._thread: Optional[threading.Thread] = None
        self._stop_event = threading.Event()
        
        self.total_checks = 0
        self.successful_checks = 0
        self.failed_checks = 0
    
    def start(self) -> None:
        """
        Start the health monitoring service.
        Runs health checks in a background thread.
        """
        if self._running:
            self.logger.warning(self.module_name, "Health monitor already running")
            return
        
        self.logger.info(
            self.module_name,
            f"Starting health monitor with {self.check_interval}s interval"
        )
        
        self._running = True
        self._stop_event.clear()
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()
        
        self.logger.info(self.module_name, "Health monitor started successfully")
    
    def stop(self) -> None:
        """
        Stop the health monitoring service.
        Waits for the monitoring thread to complete.
        """
        if not self._running:
            self.logger.warning(self.module_name, "Health monitor not running")
            return
        
        self.logger.info(self.module_name, "Stopping health monitor")
        
        self._running = False
        self._stop_event.set()
        
        if self._thread and self._thread.is_alive():
            self._thread.join(timeout=5)
        
        self.logger.info(self.module_name, "Health monitor stopped")
        self._log_statistics()
    
    def _monitor_loop(self) -> None:
        """
        Main monitoring loop that runs in a separate thread.
        Performs health checks at regular intervals.
        """
        self.logger.info(self.module_name, "Health monitoring loop started")
        
        while self._running and not self._stop_event.is_set():
            try:
                self._perform_health_check()
            except Exception as e:
                self.logger.error(
                    self.module_name,
                    "Unexpected error in health monitoring loop",
                    e
                )
            
            # Wait for next check interval or stop signal
            self._stop_event.wait(timeout=self.check_interval)
        
        self.logger.info(self.module_name, "Health monitoring loop ended")
    
    def _perform_health_check(self) -> None:
        """
        Perform a single health check and update statistics.
        """
        self.total_checks += 1
        
        self.logger.info(
            self.module_name,
            f"Performing health check #{self.total_checks}"
        )
        
        try:
            is_healthy = self.health_check_func()
            
            if is_healthy:
                self.successful_checks += 1
                self.logger.info(
                    self.module_name,
                    f"Health check #{self.total_checks} passed"
                )
            else:
                self.failed_checks += 1
                self.logger.warning(
                    self.module_name,
                    f"Health check #{self.total_checks} failed"
                )
        
        except Exception as e:
            self.failed_checks += 1
            self.logger.error(
                self.module_name,
                f"Health check #{self.total_checks} raised exception",
                e
            )
    
    def _log_statistics(self) -> None:
        """Log health check statistics."""
        success_rate = (
            (self.successful_checks / self.total_checks * 100)
            if self.total_checks > 0
            else 0
        )
        
        self.logger.info(
            self.module_name,
            f"Health check statistics: Total={self.total_checks}, "
            f"Successful={self.successful_checks}, "
            f"Failed={self.failed_checks}, "
            f"Success Rate={success_rate:.2f}%"
        )
    
    def get_statistics(self) -> dict:
        """
        Get current health check statistics.
        
        Returns:
            dict: Statistics including total, successful, and failed checks
        """
        success_rate = (
            (self.successful_checks / self.total_checks * 100)
            if self.total_checks > 0
            else 0
        )
        
        return {
            "total_checks": self.total_checks,
            "successful_checks": self.successful_checks,
            "failed_checks": self.failed_checks,
            "success_rate": round(success_rate, 2),
            "is_running": self._running
        }
    
    def is_running(self) -> bool:
        """
        Check if the health monitor is currently running.
        
        Returns:
            bool: True if running, False otherwise
        """
        return self._running

# Made with Bob
