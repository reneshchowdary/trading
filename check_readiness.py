#!/usr/bin/env python3
"""
Pre-trade readiness check script.
Validates all systems before allowing live trading.
"""
import os
import sys
from datetime import datetime
from dotenv import load_dotenv

from src.utils.logger import StructuredLogger
from src.utils.config import Config
from src.broker_service.dhan_client import DhanClient
from src.execution.position_manager import PositionManager
from src.execution.order_tracker import OrderTracker
from src.execution.market_hours import MarketHoursChecker
from src.execution.safety_controls import SafetyControls, SafetyLimits


class ReadinessCheck:
    """Pre-trade readiness validation."""
    
    def __init__(self):
        """Initialize readiness checker."""
        # Load environment
        load_dotenv()
        
        # Initialize logger
        self.logger = StructuredLogger("ReadinessCheck", "logs/readiness.log")
        self.module_name = "ReadinessCheck"
        
        # Get credentials from environment
        self.client_id = os.getenv("DHAN_CLIENT_ID", "")
        self.access_token = os.getenv("DHAN_ACCESS_TOKEN", "")
        
        # Initialize components
        self.dhan_client = None
        self.position_manager = None
        self.order_tracker = None
        self.market_hours = MarketHoursChecker(self.logger)
        self.safety_controls = SafetyControls(
            SafetyLimits(
                max_daily_loss=10000.0,
                max_position_value=100000.0,
                max_order_value=50000.0,
                max_positions=10,
                max_orders_per_day=100
            ),
            self.logger
        )
        
        # Results
        self.checks = []
        self.passed = 0
        self.failed = 0
    
    def add_check(self, name: str, passed: bool, message: str):
        """Add check result."""
        self.checks.append({
            "name": name,
            "passed": passed,
            "message": message,
            "timestamp": datetime.now().isoformat()
        })
        
        if passed:
            self.passed += 1
            print(f"✅ {name}: {message}")
            self.logger.info(self.module_name, f"CHECK PASSED: {name} - {message}")
        else:
            self.failed += 1
            print(f"❌ {name}: {message}")
            self.logger.error(self.module_name, f"CHECK FAILED: {name} - {message}")
    
    def check_environment(self) -> bool:
        """Check environment variables."""
        print("\n" + "="*60)
        print("1. ENVIRONMENT CONFIGURATION")
        print("="*60)
        
        client_id = os.getenv("DHAN_CLIENT_ID")
        access_token = os.getenv("DHAN_ACCESS_TOKEN")
        
        if not client_id:
            self.add_check("Environment", False, "DHAN_CLIENT_ID not set")
            return False
        
        if not access_token:
            self.add_check("Environment", False, "DHAN_ACCESS_TOKEN not set")
            return False
        
        self.add_check("Environment", True, "All required variables set")
        return True
    
    def check_broker_connection(self) -> bool:
        """Check broker connectivity."""
        print("\n" + "="*60)
        print("2. BROKER CONNECTIVITY")
        print("="*60)
        
        try:
            self.dhan_client = DhanClient(
                client_id=self.client_id,
                access_token=self.access_token,
                logger=self.logger
            )
            
            self.dhan_client.connect()
            self.add_check("Broker Connection", True, "Connected to Dhan API")
            
            # Health check
            if self.dhan_client.health_check():
                self.add_check("Broker Health", True, "Health check passed")
                return True
            else:
                self.add_check("Broker Health", False, "Health check failed")
                return False
                
        except Exception as e:
            self.add_check("Broker Connection", False, f"Connection failed: {str(e)}")
            return False
    
    def check_account_access(self) -> bool:
        """Check account data access."""
        print("\n" + "="*60)
        print("3. ACCOUNT ACCESS")
        print("="*60)
        
        if not self.dhan_client:
            self.add_check("Account Access", False, "Broker not connected")
            return False
        
        try:
            # Check fund limits
            funds = self.dhan_client.get_fund_limits()
            if funds and funds.get("status") == "success":
                data = funds.get("data", {})
                available = data.get("availabelBalance", 0)
                self.add_check("Fund Limits", True, f"Available: ₹{available:,.2f}")
            else:
                self.add_check("Fund Limits", False, "Failed to fetch fund limits")
                return False
            
            # Check positions
            positions = self.dhan_client.get_positions()
            if positions and positions.get("status") == "success":
                pos_count = len(positions.get("data", []))
                self.add_check("Positions", True, f"Current positions: {pos_count}")
            else:
                self.add_check("Positions", False, "Failed to fetch positions")
                return False
            
            # Check orders
            orders = self.dhan_client.get_order_list()
            if orders and orders.get("status") == "success":
                order_count = len(orders.get("data", []))
                self.add_check("Orders", True, f"Today's orders: {order_count}")
            else:
                self.add_check("Orders", False, "Failed to fetch orders")
                return False
            
            return True
            
        except Exception as e:
            self.add_check("Account Access", False, f"Access failed: {str(e)}")
            return False
    
    def check_market_hours(self) -> bool:
        """Check market hours."""
        print("\n" + "="*60)
        print("4. MARKET HOURS")
        print("="*60)
        
        status = self.market_hours.get_market_status()
        
        is_open = status["is_open"]
        session = status["session"]
        can_place = status["can_place_orders"]
        reason = status["reason"]
        
        print(f"   Current time: {status['current_time']}")
        print(f"   Session: {session}")
        print(f"   Weekend: {status['is_weekend']}")
        
        if is_open:
            self.add_check("Market Hours", True, f"Market OPEN - {reason}")
            return True
        else:
            self.add_check("Market Hours", False, f"Market CLOSED - {reason}")
            return False
    
    def check_safety_controls(self) -> bool:
        """Check safety controls."""
        print("\n" + "="*60)
        print("5. SAFETY CONTROLS")
        print("="*60)
        
        # Check kill switch
        if self.safety_controls.is_kill_switch_engaged():
            info = self.safety_controls.get_kill_switch_info()
            self.add_check("Kill Switch", False, f"ENGAGED: {info['reason']}")
            return False
        else:
            self.add_check("Kill Switch", True, "Disengaged (trading allowed)")
        
        # Check limits
        limits = self.safety_controls.get_limits()
        print(f"   Max daily loss: ₹{limits.max_daily_loss:,.2f}")
        print(f"   Max order value: ₹{limits.max_order_value:,.2f}")
        print(f"   Max positions: {limits.max_positions}")
        
        self.add_check("Safety Limits", True, "All limits configured")
        return True
    
    def check_symbol_config(self, symbol: str = "HDFCBANK") -> bool:
        """Check symbol configuration."""
        print("\n" + "="*60)
        print("6. SYMBOL VALIDATION")
        print("="*60)
        
        # For now, just check if symbol is non-empty
        # In production, validate against instrument master
        if symbol and len(symbol) > 0:
            self.add_check("Symbol Config", True, f"Symbol: {symbol}")
            return True
        else:
            self.add_check("Symbol Config", False, "No symbol configured")
            return False
    
    def check_logging(self) -> bool:
        """Check logging system."""
        print("\n" + "="*60)
        print("7. LOGGING SYSTEM")
        print("="*60)
        
        try:
            # Test log write
            self.logger.info(self.module_name, "Readiness check logging test")
            self.add_check("Logging", True, "Log system operational")
            return True
        except Exception as e:
            self.add_check("Logging", False, f"Logging failed: {str(e)}")
            return False
    
    def run_all_checks(self) -> bool:
        """Run all readiness checks."""
        print("\n" + "="*80)
        print(" "*20 + "PRE-TRADE READINESS CHECK")
        print("="*80)
        print(f"Timestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # Run checks
        env_ok = self.check_environment()
        if not env_ok:
            return False
        
        broker_ok = self.check_broker_connection()
        if not broker_ok:
            return False
        
        account_ok = self.check_account_access()
        market_ok = self.check_market_hours()
        safety_ok = self.check_safety_controls()
        symbol_ok = self.check_symbol_config()
        logging_ok = self.check_logging()
        
        # Summary
        print("\n" + "="*80)
        print("READINESS SUMMARY")
        print("="*80)
        print(f"Total checks: {len(self.checks)}")
        print(f"Passed: {self.passed} ✅")
        print(f"Failed: {self.failed} ❌")
        print()
        
        all_passed = self.failed == 0
        
        if all_passed:
            print("🟢 SYSTEM READY FOR LIVE TRADING")
            print()
            print("⚠️  IMPORTANT REMINDERS:")
            print("   - Start with smallest quantity (1 share)")
            print("   - Use market orders for simplicity")
            print("   - Monitor order status continuously")
            print("   - Keep kill switch accessible")
            print("   - Review all logs after execution")
            self.logger.info(self.module_name, "READINESS CHECK PASSED - System ready for live trading")
        else:
            print("🔴 SYSTEM NOT READY - DO NOT TRADE")
            print()
            print("Fix all failed checks before attempting live trading.")
            self.logger.error(self.module_name, f"READINESS CHECK FAILED - {self.failed} checks failed")
        
        print("="*80)
        print()
        
        return all_passed


def main():
    """Main execution."""
    checker = ReadinessCheck()
    
    try:
        ready = checker.run_all_checks()
        sys.exit(0 if ready else 1)
    except KeyboardInterrupt:
        print("\n\nReadiness check interrupted by user")
        sys.exit(1)
    except Exception as e:
        print(f"\n\nReadiness check failed with error: {str(e)}")
        sys.exit(1)


if __name__ == "__main__":
    main()

# Made with Bob
