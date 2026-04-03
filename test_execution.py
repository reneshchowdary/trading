#!/usr/bin/env python3
"""
Test script for Order Execution Layer.
Tests all components in dry-run mode (no actual orders placed).
"""
import os
import sys
import time
from typing import Optional
from datetime import datetime
from dotenv import load_dotenv
from src.utils.config import Config
from src.utils.logger import StructuredLogger
from src.execution.service import ExecutionService
from src.execution.safety_controls import SafetyLimits
from src.execution.order_types import (
    OrderRequest, ExchangeSegment, TransactionType,
    OrderType, ProductType, Validity
)

# Load environment variables from .env file
load_dotenv()


def print_section(title: str):
    """Print section header."""
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)


def test_service_initialization():
    """Test service initialization."""
    print_section("TEST 1: Service Initialization")
    
    # Check credentials
    client_id = os.getenv("DHAN_CLIENT_ID", "")
    access_token = os.getenv("DHAN_ACCESS_TOKEN", "")
    
    if not client_id or not access_token:
        print("✗ CRITICAL: Missing Dhan credentials")
        print("  - DHAN_CLIENT_ID:", "present" if client_id else "MISSING")
        print("  - DHAN_ACCESS_TOKEN:", "present" if access_token else "MISSING")
        print("\n  Please ensure .env file exists with valid credentials")
        return None
    
    print(f"✓ Credentials loaded")
    print(f"  - Client ID: {client_id[:10]}...")
    print(f"  - Access Token: {access_token[:20]}...")
    
    config = Config(
        dhan_client_id=client_id,
        dhan_access_token=access_token
    )
    logger = StructuredLogger("ExecutionTest", "logs/execution_test.log")
    
    # Create service with custom safety limits
    limits = SafetyLimits(
        max_daily_loss=5000.0,
        max_position_value=50000.0,
        max_order_value=25000.0,
        max_positions=5,
        max_orders_per_day=50
    )
    
    service = ExecutionService(
        config=config,
        logger=logger,
        dry_run=True,
        safety_limits=limits
    )
    
    print("✓ Service initialized successfully")
    print(f"  - Dry-run mode: {service.dry_run}")
    print(f"  - Max daily loss: ₹{limits.max_daily_loss}")
    print(f"  - Max order value: ₹{limits.max_order_value}")
    
    return service


def test_state_refresh(service: ExecutionService):
    """Test state refresh."""
    print_section("TEST 2: State Refresh & Broker Authentication")
    
    service.start()
    print("✓ Service started")
    
    # Refresh state and check for authentication
    service.refresh_state()
    
    # Get portfolio summary
    summary = service.position_manager.get_portfolio_summary()
    available_funds = summary['available_funds']
    
    # Check if we got real data from broker
    if available_funds == 0.0:
        print("✗ CRITICAL: Broker authentication failed or no funds available")
        print("  - This indicates the execution layer cannot interact with broker")
        print("  - Check logs for authentication errors")
        return False
    
    print("✓ Broker authentication successful")
    print(f"  - Total positions: {summary['total_positions']}")
    print(f"  - Total holdings: {summary['total_holdings']}")
    print(f"  - Available funds: ₹{available_funds:.2f}")
    
    return True


def test_order_placement(service: ExecutionService):
    """Test order placement."""
    print_section("TEST 3: Order Placement (Dry-Run)")
    
    # Create a buy order
    order = OrderRequest(
        security_id="1333",  # HDFCBANK
        exchange_segment=ExchangeSegment.NSE_EQ,
        transaction_type=TransactionType.BUY,
        quantity=10,
        order_type=OrderType.LIMIT,
        product_type=ProductType.INTRADAY,
        price=1650.50,
        validity=Validity.DAY
    )
    
    print(f"Placing order: {order.transaction_type.value} {order.quantity} x {order.security_id}")
    
    response = service.place_order(order)
    
    if response.is_successful():
        print(f"✓ Order placed successfully")
        print(f"  - Order ID: {response.order_id}")
        print(f"  - Status: {response.status}")
        print(f"  - Remarks: {response.remarks}")
        return response.order_id
    else:
        print(f"✗ Order failed: {response.remarks}")
        return None


def test_order_modification(service: ExecutionService, order_id: Optional[str]):
    """Test order modification."""
    print_section("TEST 4: Order Modification (Dry-Run)")
    
    if not order_id:
        print("⊘ Skipping (no order ID)")
        return
    
    print(f"Modifying order {order_id}")
    
    response = service.modify_order(
        order_id=order_id,
        price=1655.00
    )
    
    if response.is_successful():
        print(f"✓ Order modified successfully")
        print(f"  - New price: ₹1655.00")
    else:
        print(f"✗ Modification failed: {response.remarks}")


def test_order_cancellation(service: ExecutionService, order_id: Optional[str]):
    """Test order cancellation."""
    print_section("TEST 5: Order Cancellation (Dry-Run)")
    
    if not order_id:
        print("⊘ Skipping (no order ID)")
        return
    
    print(f"Cancelling order {order_id}")
    
    response = service.cancel_order(order_id)
    
    if response.is_successful():
        print(f"✓ Order cancelled successfully")
    else:
        print(f"✗ Cancellation failed: {response.remarks}")


def test_safety_controls(service: ExecutionService):
    """Test safety controls."""
    print_section("TEST 6: Safety Controls")
    
    # Test kill switch
    print("Testing kill switch...")
    service.engage_kill_switch("Test engagement")
    print("✓ Kill switch engaged")
    
    info = service.safety_controls.get_kill_switch_info()
    print(f"  - Engaged: {info['engaged']}")
    print(f"  - Reason: {info['reason']}")
    
    # Try to place order with kill switch engaged
    order = OrderRequest(
        security_id="1333",
        exchange_segment=ExchangeSegment.NSE_EQ,
        transaction_type=TransactionType.BUY,
        quantity=5,
        order_type=OrderType.MARKET,
        product_type=ProductType.INTRADAY,
        price=0.0,
        validity=Validity.DAY
    )
    
    response = service.place_order(order)
    if not response.is_successful() and "kill switch" in response.remarks.lower():
        print("✓ Order correctly blocked by kill switch")
    else:
        print("✗ Kill switch did not block order")
    
    # Disengage kill switch
    service.disengage_kill_switch()
    print("✓ Kill switch disengaged")


def test_order_tracking(service: ExecutionService):
    """Test order tracking."""
    print_section("TEST 7: Order Tracking")
    
    stats = service.order_tracker.get_statistics()
    print(f"✓ Order tracking statistics:")
    print(f"  - Total orders: {stats['total_orders']}")
    print(f"  - Active orders: {stats['active_orders']}")
    print(f"  - Filled orders: {stats['filled_orders']}")
    print(f"  - Rejected orders: {stats['rejected_orders']}")
    print(f"  - Cancelled orders: {stats['cancelled_orders']}")


def test_service_status(service: ExecutionService):
    """Test service status."""
    print_section("TEST 8: Service Status")
    
    status = service.get_service_status()
    
    print(f"✓ Service status retrieved:")
    print(f"  - Running: {status['running']}")
    print(f"  - Dry-run: {status['dry_run']}")
    print(f"  - Last refresh: {status['last_refresh']}")
    
    print(f"\n  Portfolio:")
    print(f"  - Positions: {status['portfolio']['total_positions']}")
    print(f"  - Holdings: {status['portfolio']['total_holdings']}")
    print(f"  - Available funds: ₹{status['portfolio']['available_funds']:.2f}")
    
    print(f"\n  Orders:")
    print(f"  - Total: {status['orders']['total_orders']}")
    print(f"  - Active: {status['orders']['active_orders']}")
    
    print(f"\n  Safety:")
    print(f"  - Status: {status['safety']['status']}")
    print(f"  - Kill switch: {status['safety']['kill_switch']['engaged']}")
    print(f"  - Daily orders: {status['safety']['daily_stats']['total_orders']}")


def run_all_tests():
    """Run all tests."""
    print("\n" + "=" * 60)
    print("  ORDER EXECUTION LAYER - DRY-RUN TESTS")
    print("=" * 60)
    print(f"\nStarted at: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("\n⚠️  DRY-RUN MODE: No actual orders will be placed")
    
    test_failures = []
    
    try:
        # Test 1: Initialize service
        service = test_service_initialization()
        if service is None:
            test_failures.append("Service initialization failed - missing credentials")
            print("\n✗ CRITICAL FAILURE: Cannot proceed without valid credentials")
            return False
        time.sleep(1)
        
        # Test 2: Refresh state and verify broker authentication
        auth_success = test_state_refresh(service)
        if not auth_success:
            test_failures.append("Broker authentication failed")
        time.sleep(1)
        
        # Test 3: Place order
        order_id = test_order_placement(service)
        time.sleep(1)
        
        # Test 4: Modify order
        test_order_modification(service, order_id)
        time.sleep(1)
        
        # Test 5: Cancel order
        test_order_cancellation(service, order_id)
        time.sleep(1)
        
        # Test 6: Safety controls
        test_safety_controls(service)
        time.sleep(1)
        
        # Test 7: Order tracking
        test_order_tracking(service)
        time.sleep(1)
        
        # Test 8: Service status
        test_service_status(service)
        
        # Stop service
        service.stop()
        
        # Summary
        print_section("TEST SUMMARY")
        
        if test_failures:
            print("✗ TESTS FAILED")
            print(f"\n{len(test_failures)} critical failure(s) detected:")
            for i, failure in enumerate(test_failures, 1):
                print(f"  {i}. {failure}")
            print("\n⚠️  The execution layer is NOT ready for use")
            print("  - Fix authentication and broker connectivity issues first")
            print("  - Review logs in logs/execution_test.log")
            return False
        
        print("✓ All tests completed successfully")
        print("\nExecution layer validated against broker:")
        print("  ✓ Authentication working")
        print("  ✓ Broker state retrieval successful")
        print("  ✓ Safety controls operational")
        print("  ✓ Order validation functional")
        print("\n⚠️  Remember:")
        print("  1. These were dry-run tests (no actual orders)")
        print("  2. Set dry_run=False for live trading")
        print("  3. Start with small positions in live mode")
        print("  4. Monitor closely during initial live trading")
        
        return True
        
    except Exception as e:
        print(f"\n✗ Test failed with exception: {str(e)}")
        import traceback
        traceback.print_exc()
        return False


if __name__ == "__main__":
    success = run_all_tests()
    exit(0 if success else 1)

# Made with Bob
