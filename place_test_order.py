#!/usr/bin/env python3
"""Place a single test order - SMALLEST QUANTITY ONLY."""
import os
import sys
from datetime import datetime
from dotenv import load_dotenv
from dhanhq import dhanhq, DhanContext

load_dotenv()

client_id = os.getenv("DHAN_CLIENT_ID")
access_token = os.getenv("DHAN_ACCESS_TOKEN")

if not client_id or not access_token:
    print("❌ Credentials not set")
    sys.exit(1)

# Initialize
dhan_context = DhanContext(client_id, access_token)
dhan = dhanhq(dhan_context)

# HARDCODED SAFETY: 1 share only, INTRADAY only
SYMBOL = "1333"  # HDFCBANK
EXCHANGE = "NSE_EQ"
QUANTITY = 1
ORDER_TYPE = "MARKET"
PRODUCT = "INTRADAY"

print(f"Placing order: BUY {QUANTITY} x HDFCBANK @ {ORDER_TYPE} ({PRODUCT})")
print("Confirm? (yes/no): ", end="")
confirm = input().strip().lower()

if confirm != "yes":
    print("❌ Cancelled")
    sys.exit(0)

try:
    response = dhan.place_order(
        security_id=SYMBOL,
        exchange_segment=EXCHANGE,
        transaction_type="BUY",
        quantity=QUANTITY,
        order_type=ORDER_TYPE,
        product_type=PRODUCT,
        price=0,
        validity="DAY",
        after_market_order=False
    )
    
    print(f"\n✅ Response: {response}")
    
    if response.get("status") == "success":
        order_id = response.get("data", {}).get("orderId")
        print(f"✅ Order placed: {order_id}")
        print(f"\nCheck status: python3 check_order.py {order_id}")
    else:
        print(f"❌ Failed: {response.get('remarks')}")
        
except Exception as e:
    print(f"❌ Error: {e}")
    sys.exit(1)

# Made with Bob
