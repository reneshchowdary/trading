#!/usr/bin/env python3
"""Check current positions."""
import os
from dotenv import load_dotenv
from dhanhq import dhanhq, DhanContext

load_dotenv()

client_id = os.getenv("DHAN_CLIENT_ID")
access_token = os.getenv("DHAN_ACCESS_TOKEN")

dhan_context = DhanContext(client_id, access_token)
dhan = dhanhq(dhan_context)

try:
    response = dhan.get_positions()
    
    if response.get("status") == "success":
        positions = response.get("data", [])
        
        if not positions:
            print("✅ No open positions")
        else:
            print(f"\n📊 Positions: {len(positions)}")
            for pos in positions:
                print(f"\n{pos.get('tradingSymbol')}")
                print(f"  Qty: {pos.get('netQty')}")
                print(f"  Avg: ₹{pos.get('buyAvg', 0):.2f}")
                print(f"  P&L: ₹{pos.get('realizedProfit', 0) + pos.get('unrealizedProfit', 0):.2f}")
    else:
        print(f"❌ Failed: {response.get('remarks')}")
        
except Exception as e:
    print(f"❌ Error: {e}")

# Made with Bob
