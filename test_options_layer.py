"""
Test script for options trade-construction layer.

Tests signal-to-spread translation and position management.
"""
from datetime import datetime
from src.utils.logger import StructuredLogger
from src.strategy.signal_types import Signal, SignalAction, SignalStrength, SignalReason
from src.options import OptionsTradeService


def test_options_layer():
    """Test options trade-construction layer."""
    
    # Initialize logger
    logger = StructuredLogger("test_options", "logs/test_options.log")
    
    print("\n" + "="*80)
    print("OPTIONS TRADE-CONSTRUCTION LAYER TEST")
    print("="*80 + "\n")
    
    # Initialize options trade service
    print("1. Initializing OptionsTradeService...")
    service = OptionsTradeService(
        logger=logger,
        otm_distance=50,
        hedge_distance=100,
        min_days_to_expiry=2,
        profit_target_pct=0.5,
        stop_loss_pct=2.0
    )
    print("   ✓ Service initialized\n")
    
    # Test 1: Process bullish signal
    print("2. Testing bullish signal processing...")
    spot_price = 24000.0
    
    bullish_signal = Signal(
        security_id="NIFTY 50",
        action=SignalAction.BUY,
        current_price=24000.0,
        timestamp=datetime.now(),
        strategy_name="DEMA_EMA_Crossover",
        strength=SignalStrength.STRONG,
        reason=SignalReason.MOVING_AVERAGE_CROSS,
        confidence=0.75
    )
    
    instruction = service.process_signal(bullish_signal, spot_price)
    
    if instruction:
        print(f"   ✓ Instruction generated: {instruction['action']}")
        print(f"   - Direction: {instruction.get('direction')}")
        
        if instruction['action'] == 'ENTER':
            spread = instruction['spread']
            print(f"   - Spread type: {spread.spread_type.value}")
            print(f"   - Short strike: {spread.short_leg.strike}")
            print(f"   - Long strike: {spread.long_leg.strike}")
            print(f"   - Expiry: {spread.short_leg.expiry.strftime('%d-%b-%Y')}")
            print(f"   - Max loss: ₹{spread.max_loss:.2f}")
    else:
        print("   ✗ No instruction generated")
    
    print()
    
    # Test 2: Enter position
    if instruction and instruction['action'] == 'ENTER':
        print("3. Testing position entry...")
        entry_credit = 50.0  # Simulated credit received
        
        success = service.enter_position(instruction, entry_credit)
        
        if success:
            print(f"   ✓ Position entered successfully")
            print(f"   - Entry credit: ₹{entry_credit:.2f}")
            
            # Get position status
            status = service.get_position_status()
            print(f"   - Active: {status['has_position']}")
            print(f"   - Direction: {status.get('direction')}")
            print(f"   - Spread type: {status.get('spread_type')}")
        else:
            print("   ✗ Failed to enter position")
        
        print()
    
    # Test 3: Check duplicate prevention
    print("4. Testing duplicate prevention...")
    instruction2 = service.process_signal(bullish_signal, spot_price)
    
    if instruction2 is None:
        print("   ✓ Duplicate signal correctly blocked")
    else:
        print(f"   - Instruction: {instruction2['action']}")
    
    print()
    
    # Test 4: Update P&L
    if service.has_active_position():
        print("5. Testing P&L update...")
        current_spread_value = 30.0  # Spread value decreased (profit)
        
        service.update_position_pnl(current_spread_value)
        
        status = service.get_position_status()
        print(f"   ✓ P&L updated")
        print(f"   - Unrealized P&L: ₹{status.get('unrealized_pnl', 0):.2f}")
        
        print()
    
    # Test 5: Check exit conditions
    print("6. Testing exit condition check...")
    exit_reason = service.check_exit_conditions()
    
    if exit_reason:
        print(f"   ✓ Exit condition met: {exit_reason}")
    else:
        print("   - No exit conditions met")
    
    print()
    
    # Test 6: Exit position
    if service.has_active_position():
        print("7. Testing position exit...")
        exit_value = 30.0
        
        success = service.exit_position(exit_value, "Manual exit for test")
        
        if success:
            print("   ✓ Position exited successfully")
            
            # Get statistics
            stats = service.get_statistics()
            print(f"   - Total trades: {stats['total_trades']}")
            print(f"   - Total P&L: ₹{stats['total_pnl']:.2f}")
        else:
            print("   ✗ Failed to exit position")
        
        print()
    
    # Test 7: Test exit-before-entry logic
    print("8. Testing exit-before-entry logic...")
    
    # Re-enter bullish position
    instruction3 = service.process_signal(bullish_signal, spot_price)
    if instruction3 and instruction3['action'] == 'ENTER':
        service.enter_position(instruction3, 50.0)
        print("   - Bullish position entered")
    
    # Now try opposite signal (should trigger exit-before-entry)
    exit_signal = Signal(
        security_id="NIFTY 50",
        action=SignalAction.EXIT,
        current_price=24050.0,
        timestamp=datetime.now(),
        strategy_name="DEMA_EMA_Crossover",
        strength=SignalStrength.MODERATE,
        reason=SignalReason.REVERSAL_SIGNAL,
        confidence=0.70
    )
    
    instruction4 = service.process_signal(exit_signal, 24050.0)
    
    if instruction4:
        print(f"   ✓ Exit instruction generated: {instruction4['action']}")
        if instruction4['action'] == 'EXIT':
            print(f"   - Reason: {instruction4.get('exit_reason')}")
    
    print()
    
    # Final statistics
    print("9. Final statistics:")
    stats = service.get_statistics()
    print(f"   - Total trades: {stats['total_trades']}")
    print(f"   - Winning trades: {stats['winning_trades']}")
    print(f"   - Losing trades: {stats['losing_trades']}")
    print(f"   - Win rate: {stats['win_rate']:.1f}%")
    print(f"   - Total P&L: ₹{stats['total_pnl']:.2f}")
    print(f"   - Average P&L: ₹{stats['avg_pnl']:.2f}")
    
    print("\n" + "="*80)
    print("TEST COMPLETE")
    print("="*80 + "\n")


if __name__ == "__main__":
    test_options_layer()


# Made with Bob