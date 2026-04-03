#!/usr/bin/env python3
"""Check order status."""
import os
import sys
from dotenv import load_dotenv
from dhanhq import dhanhq, DhanContext

load_dotenv()

if len(sys.argv) < 2:
    print("Usage: python3 check_order.py <order_id>")
    sys.exit(1)

order_id = sys.argv[1]

client_id = os.getenv("DHAN_CLIENT_ID")
access_token = os.getenv("DHAN_ACCESS_TOKEN")

dhan_context = DhanContext(client_id, access_token)
dhan = dhanhq(dhan_context)

try:
    response = dhan.get_order_by_id(order_id)
    
    print(f"\n📋 Order: {order_id}")
    
    # Response is a dict with status and data
    if isinstance(response, dict):
        if response.get("status") == "success":
            data = response.get("data", [])
            # Data is a list of orders
            if isinstance(data, list) and len(data) > 0:
                order = data[0]
                print(f"Status: {order.get('orderStatus')}")
                print(f"Symbol: {order.get('tradingSymbol')}")
                print(f"Quantity: {order.get('quantity')}")
                print(f"Filled: {order.get('tradedQuantity')}")
                print(f"Price: {order.get('price')}")
                print(f"Avg Price: {order.get('averagePrice')}")
            else:
                print(f"❌ No order data found")
        else:
            print(f"❌ Failed: {response.get('remarks')}")
    else:
        print(f"Full response: {response}")
        
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()

# Made with Bob
