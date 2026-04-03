#!/usr/bin/env python3
"""Close all open positions."""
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

print("=" * 60)
print("CLOSE ALL OPEN POSITIONS")
print("=" * 60)

try:
    # Get current positions
    print("\n📊 Fetching current positions...")
    positions_response = dhan.get_positions()
    
    if positions_response.get("status") != "success":
        print(f"❌ Failed to fetch positions: {positions_response.get('remarks')}")
        sys.exit(1)
    
    positions = positions_response.get("data", [])
    
    if not positions:
        print("✅ No open positions found")
        sys.exit(0)
    
    print(f"\n📋 Found {len(positions)} position(s):\n")
    
    # Display positions
    for i, pos in enumerate(positions, 1):
        security_id = pos.get("securityId", "N/A")
        trading_symbol = pos.get("tradingSymbol", "N/A")
        net_qty = pos.get("netQty", 0)
        avg_price = pos.get("avgPrice", 0)
        ltp = pos.get("lastPrice", 0)
        pnl = pos.get("realizedProfit", 0) + pos.get("unrealizedProfit", 0)
        product = pos.get("productType", "N/A")
        exchange = pos.get("exchangeSegment", "N/A")
        
        print(f"{i}. {trading_symbol} ({security_id})")
        print(f"   Exchange: {exchange}")
        print(f"   Product: {product}")
        print(f"   Net Qty: {net_qty}")
        print(f"   Avg Price: ₹{avg_price:.2f}")
        print(f"   LTP: ₹{ltp:.2f}")
        print(f"   P&L: ₹{pnl:.2f}")
        print()
    
    # Confirm closure
    print("⚠️  This will close ALL open positions")
    print("Confirm? (yes/no): ", end="")
    confirm = input().strip().lower()
    
    if confirm != "yes":
        print("❌ Cancelled")
        sys.exit(0)
    
    print("\n🔄 Closing positions...\n")
    
    # Close each position
    closed_count = 0
    failed_count = 0
    
    for pos in positions:
        security_id = pos.get("securityId")
        trading_symbol = pos.get("tradingSymbol")
        net_qty = pos.get("netQty", 0)
        product = pos.get("productType")
        exchange = pos.get("exchangeSegment")
        
        # Skip if no position
        if net_qty == 0:
            continue
        
        # Determine transaction type (opposite of current position)
        transaction_type = "SELL" if net_qty > 0 else "BUY"
        quantity = abs(net_qty)
        
        print(f"Closing {trading_symbol}: {transaction_type} {quantity} @ MARKET")
        
        try:
            response = dhan.place_order(
                security_id=security_id,
                exchange_segment=exchange,
                transaction_type=transaction_type,
                quantity=quantity,
                order_type="MARKET",
                product_type=product,
                price=0,
                validity="DAY",
                after_market_order=False
            )
            
            if response.get("status") == "success":
                order_id = response.get("data", {}).get("orderId")
                print(f"  ✅ Order placed: {order_id}")
                closed_count += 1
            else:
                print(f"  ❌ Failed: {response.get('remarks')}")
                failed_count += 1
                
        except Exception as e:
            print(f"  ❌ Error: {e}")
            failed_count += 1
        
        print()
    
    # Summary
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    print(f"✅ Successfully closed: {closed_count}")
    if failed_count > 0:
        print(f"❌ Failed to close: {failed_count}")
    print()
    
    if closed_count > 0:
        print("⏳ Orders are being processed...")
        print("   Check order status with: python3 check_order.py <order_id>")
        print("   Or view positions with: python3 -c \"from dhanhq import dhanhq, DhanContext; import os; from dotenv import load_dotenv; load_dotenv(); ctx = DhanContext(os.getenv('DHAN_CLIENT_ID'), os.getenv('DHAN_ACCESS_TOKEN')); print(dhanhq(ctx).get_positions())\"")
    
except Exception as e:
    print(f"❌ Error: {e}")
    import traceback
    traceback.print_exc()
    sys.exit(1)

# Made with Bob