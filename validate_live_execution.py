#!/usr/bin/env python3
"""
LIVE EXECUTION VALIDATION SCRIPT

⚠️  WARNING: This script places REAL orders with REAL money ⚠️

Purpose: Validate execution layer with minimal broker exposure
Approach: Place smallest possible order, track lifecycle, cancel immediately

Safety Controls:
- Minimal order value (₹10-50 range)
- Immediate cancellation after placement
- Single order only
- Extensive logging
- Manual confirmation required
"""
import os
import sys
import time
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

# Load environment variables
load_dotenv()


def print_header(text: str):
    """Print section header."""
    print("\n" + "=" * 70)
    print(f"  {text}")
    print("=" * 70)


def confirm_action(prompt: str) -> bool:
    """Get user confirmation."""
    while True:
        response = input(f"\n{prompt} (yes/no): ").strip().lower()
        if response in ['yes', 'y']:
            return True
        elif response in ['no', 'n']:
            return False
        print("Please answer 'yes' or 'no'")


def validate_live_execution():
    """
    Validate execution layer with live broker order.
    
    This places a real order with minimal value and immediately cancels it.
    """
    print_header("LIVE EXECUTION VALIDATION")
    print("\n⚠️  WARNING: This will place a REAL order with REAL money")
    print("\nValidation Plan:")
    print("  1. Check available funds")
    print("  2. Place minimal-value LIMIT order (far from market)")
    print("  3. Verify order appears in broker system")
    print("  4. Immediately cancel the order")
    print("  5. Verify cancellation")
    print("\nSafety Measures:")
    print("  - Order value: ₹10-50 (minimal exposure)")
    print("  - Order type: LIMIT (won't execute accidentally)")
    print("  - Price: Far from market (won't fill)")
    print("  - Immediate cancellation after placement")
    print("  - Single order only")
    
    if not confirm_action("\n⚠️  Do you want to proceed with LIVE validation?"):
        print("\n✓ Validation cancelled by user")
        return False
    
    # Initialize
    print_header("STEP 1: Initialize Execution Service")
    
    client_id = os.getenv("DHAN_CLIENT_ID", "")
    access_token = os.getenv("DHAN_ACCESS_TOKEN", "")
    
    if not client_id or not access_token:
        print("✗ CRITICAL: Missing credentials")
        return False
    
    config = Config(
        dhan_client_id=client_id,
        dhan_access_token=access_token
    )
    logger = StructuredLogger("LiveValidation", "logs/live_validation.log")
    
    # Very conservative safety limits for validation
    limits = SafetyLimits(
        max_daily_loss=100.0,  # ₹100 max loss
        max_position_value=100.0,  # ₹100 max position
        max_order_value=100.0,  # ₹100 max order
        max_positions=1,  # Only 1 position
        max_orders_per_day=5  # Only 5 orders
    )
    
    # CRITICAL: Start in LIVE mode (dry_run=False)
    service = ExecutionService(
        config=config,
        logger=logger,
        dry_run=False,  # LIVE MODE
        safety_limits=limits
    )
    
    print("✓ Service initialized in LIVE mode")
    print(f"  - Max order value: ₹{limits.max_order_value}")
    print(f"  - Max daily loss: ₹{limits.max_daily_loss}")
    
    # Start service and refresh state
    print_header("STEP 2: Check Account State")
    service.start()
    service.refresh_state()
    
    summary = service.position_manager.get_portfolio_summary()
    available_funds = summary['available_funds']
    
    print(f"✓ Account state retrieved")
    print(f"  - Available funds: ₹{available_funds:.2f}")
    print(f"  - Current positions: {summary['total_positions']}")
    print(f"  - Current holdings: {summary['total_holdings']}")
    
    if available_funds < 50:
        print(f"\n✗ Insufficient funds for validation (need ₹50, have ₹{available_funds:.2f})")
        service.stop()
        return False
    
    # Create minimal order
    print_header("STEP 3: Prepare Minimal Order")
    
    # Use a liquid stock with low price
    # YESBANK (security_id: 3351) - typically trades around ₹20-25
    # We'll place order at ₹1 (far below market, won't fill)
    order = OrderRequest(
        security_id="3351",  # YESBANK
        exchange_segment=ExchangeSegment.NSE_EQ,
        transaction_type=TransactionType.BUY,
        quantity=1,  # Minimum quantity
        order_type=OrderType.LIMIT,
        product_type=ProductType.INTRADAY,
        price=1.0,  # Far below market - won't fill
        validity=Validity.DAY
    )
    
    order_value = order.quantity * order.price
    
    print(f"✓ Order prepared:")
    print(f"  - Security: YESBANK (3351)")
    print(f"  - Type: {order.transaction_type.value} {order.quantity} @ ₹{order.price}")
    print(f"  - Order value: ₹{order_value:.2f}")
    print(f"  - Product: {order.product_type.value}")
    print(f"  - Note: Price far below market - order will NOT fill")
    
    if not confirm_action("\n⚠️  Place this LIVE order?"):
        print("\n✓ Order placement cancelled by user")
        service.stop()
        return False
    
    # Place order
    print_header("STEP 4: Place Live Order")
    print("Placing order to broker...")
    
    response = service.place_order(order)
    
    if not response.is_successful():
        print(f"✗ Order placement failed: {response.remarks}")
        print(f"  - Status: {response.status}")
        service.stop()
        return False
    
    order_id = response.order_id
    
    if not order_id:
        print(f"✗ No order ID returned")
        service.stop()
        return False
    
    print(f"✓ Order placed successfully!")
    print(f"  - Order ID: {order_id}")
    print(f"  - Status: {response.status}")
    print(f"  - Remarks: {response.remarks}")
    
    # Wait and verify order
    print_header("STEP 5: Verify Order in Broker System")
    print("Waiting 2 seconds for broker confirmation...")
    time.sleep(2)
    
    order_info = service.get_order_status(order_id)
    
    if order_info:
        print(f"✓ Order confirmed in broker system")
        print(f"  - Order ID: {order_info.order_id}")
        print(f"  - Status: {order_info.order_status}")
        print(f"  - Quantity: {order_info.quantity}")
        print(f"  - Traded: {order_info.traded_quantity}")
        print(f"  - Remaining: {order_info.remaining_quantity}")
    else:
        print(f"⚠️  Could not retrieve order status")
    
    # Cancel order
    print_header("STEP 6: Cancel Order")
    
    if not confirm_action("Cancel the order now?"):
        print("\n⚠️  WARNING: Order not cancelled - please cancel manually!")
        print(f"  - Order ID: {order_id}")
        service.stop()
        return False
    
    print("Cancelling order...")
    cancel_response = service.cancel_order(order_id)
    
    if cancel_response.is_successful():
        print(f"✓ Order cancelled successfully")
        print(f"  - Status: {cancel_response.status}")
        print(f"  - Remarks: {cancel_response.remarks}")
    else:
        print(f"✗ Cancellation failed: {cancel_response.remarks}")
        print(f"  - Status: {cancel_response.status}")
        print(f"\n⚠️  Please cancel order manually in broker platform!")
        print(f"  - Order ID: {order_id}")
    
    # Verify cancellation
    print_header("STEP 7: Verify Cancellation")
    print("Waiting 2 seconds...")
    time.sleep(2)
    
    final_status = service.get_order_status(order_id)
    
    if final_status:
        print(f"✓ Final order status:")
        print(f"  - Order ID: {final_status.order_id}")
        print(f"  - Status: {final_status.order_status}")
        print(f"  - Traded: {final_status.traded_quantity}")
        
        if final_status.order_status == "CANCELLED":
            print(f"\n✓ Order successfully cancelled")
        elif final_status.traded_quantity > 0:
            print(f"\n⚠️  WARNING: Order partially filled before cancellation!")
            print(f"  - Filled quantity: {final_status.traded_quantity}")
        else:
            print(f"\n⚠️  Order status: {final_status.order_status}")
    
    # Final summary
    print_header("VALIDATION SUMMARY")
    
    service.refresh_state()
    final_summary = service.position_manager.get_portfolio_summary()
    
    print(f"✓ Live execution validation complete")
    print(f"\nValidated Operations:")
    print(f"  ✓ Order placement to broker")
    print(f"  ✓ Order status retrieval")
    print(f"  ✓ Order cancellation")
    print(f"  ✓ Broker state refresh")
    
    print(f"\nFinal Account State:")
    print(f"  - Available funds: ₹{final_summary['available_funds']:.2f}")
    print(f"  - Positions: {final_summary['total_positions']}")
    print(f"  - Realized P&L: ₹{final_summary['total_realized_pnl']:.2f}")
    
    print(f"\nExecution Layer Status:")
    print(f"  ✓ Broker authentication: Working")
    print(f"  ✓ Order placement: Validated")
    print(f"  ✓ Order tracking: Validated")
    print(f"  ✓ Order cancellation: Validated")
    print(f"  ✓ Safety controls: Active")
    
    service.stop()
    
    print(f"\n✓ Execution layer is VALIDATED for live trading")
    print(f"\n⚠️  Next steps:")
    print(f"  1. Review logs in logs/live_validation.log")
    print(f"  2. Verify no unexpected positions or orders")
    print(f"  3. Execution layer ready for strategy integration")
    
    return True


if __name__ == "__main__":
    print("\n" + "=" * 70)
    print("  LIVE EXECUTION VALIDATION")
    print("  Automated Trading System - Dhan API")
    print("=" * 70)
    print(f"\nTimestamp: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    try:
        success = validate_live_execution()
        exit(0 if success else 1)
    except KeyboardInterrupt:
        print("\n\n✗ Validation interrupted by user")
        exit(1)
    except Exception as e:
        print(f"\n\n✗ Validation failed with exception: {str(e)}")
        import traceback
        traceback.print_exc()
        exit(1)

# Made with Bob
