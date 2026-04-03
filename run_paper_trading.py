#!/usr/bin/env python3
"""
Paper trading runner.

Runs the full strategy pipeline on live market data with simulated execution.
"""
import sys
import time
from pathlib import Path
from datetime import datetime

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.utils.logger import StructuredLogger
from src.utils.config import Config
from src.strategy.dema_ema_crossover_strategy import DEMACrossoverStrategy
from src.strategy.base_strategy import StrategyConfig, MarketData
from src.options.trade_service import OptionsTradeService
from src.paper_trading.paper_trading_service import PaperTradingService
from src.execution.market_hours import MarketHoursChecker


def main():
    """Run paper trading."""
    
    # Initialize logger
    logger = StructuredLogger("PaperTrading", "logs/paper_trading.log")
    logger.info("PaperTrading", "Starting paper trading system")
    
    print("\n" + "="*70)
    print("PAPER TRADING SYSTEM")
    print("="*70)
    print("\nStrategy: DEMA(10)/EMA(21) Crossover")
    print("  - BULLISH Signal → SELL PUT SPREAD")
    print("  - BEARISH Signal → SELL CALL SPREAD")
    print("  - EXIT Signal → Close position")
    print("\nUnderlying: NIFTY 50")
    print("Mode: PAPER TRADING (No real money)")
    print("="*70 + "\n")
    
    # Create strategy configuration
    config = StrategyConfig()
    config.set("min_crossover_strength", 0.05)
    
    # Create strategy
    strategy = DEMACrossoverStrategy(
        security_ids=["NIFTY 50"],
        config=config,
        logger=logger
    )
    
    # Initialize options service
    options_service = OptionsTradeService(
        logger=logger,
        otm_distance=50,          # Short strike 50 points OTM
        hedge_distance=100,       # 100 point spread width
        profit_target_pct=0.5,    # Exit at 50% profit
        stop_loss_pct=2.0         # Exit at 200% loss
    )
    
    # Initialize paper trading service
    paper_trading = PaperTradingService(
        strategy=strategy,
        options_service=options_service,
        logger=logger,
        transaction_cost_per_trade=100.0,  # ₹100 per trade
        slippage_pct=0.5,                  # 0.5% slippage
        profit_target_pct=50.0,            # 50% profit target
        stop_loss_pct=200.0                # 200% stop loss
    )
    
    # Market hours checker
    market_hours = MarketHoursChecker(logger)
    
    print("✅ Paper trading system initialized\n")
    print("⚠️  This is PAPER TRADING - no real orders will be placed")
    print("⚠️  Market data integration required for live operation\n")
    
    # Check market status
    market_status = market_hours.get_market_status()
    print(f"Market Status: {market_status['session']}")
    print(f"Can Place Orders: {market_status['can_place_orders']}")
    print(f"Reason: {market_status['reason']}\n")
    
    if not market_status['is_open']:
        if market_status.get('time_until_open_seconds'):
            hours = market_status['time_until_open_seconds'] / 3600
            print(f"Market opens in {hours:.1f} hours")
        print("\n⚠️  Market is currently closed. Paper trading will wait for market hours.")
        print("Press Ctrl+C to exit\n")
    
    # Simulation mode: Generate sample market data for demonstration
    print("="*70)
    print("SIMULATION MODE")
    print("="*70)
    print("Generating sample market data for demonstration...")
    print("In production, connect to live market data feed.\n")
    
    try:
        # Simulate market data updates
        spot_price = 21500.0
        tick_count = 0
        
        while True:
            tick_count += 1
            current_time = datetime.now()
            
            # Simulate price movement (random walk)
            import random
            price_change = random.uniform(-50, 50)
            spot_price += price_change
            spot_price = max(20000, min(23000, spot_price))  # Keep in range
            
            # Create market data
            market_data = MarketData(
                security_id="NIFTY 50",
                timestamp=current_time,
                ltp=spot_price,
                volume=1000000,
                open_price=21500.0,
                high_price=spot_price + 50,
                low_price=spot_price - 50,
                close_price=spot_price,
                prev_close=21500.0
            )
            
            # Process through paper trading pipeline
            result = paper_trading.process_market_data(market_data)
            
            # Log significant events
            if result.get("signal_generated"):
                print(f"\n[{current_time.strftime('%H:%M:%S')}] 📊 Signal: {result['signal_action']}")
            
            if result.get("trade_executed"):
                print(f"[{current_time.strftime('%H:%M:%S')}] ✅ Trade: {result['message']}")
            
            if result.get("exit_triggered"):
                print(f"[{current_time.strftime('%H:%M:%S')}] 🔔 Exit: {result['message']}")
            
            # Print status every 10 ticks
            if tick_count % 10 == 0:
                paper_trading.print_status()
            
            # Sleep to simulate real-time (1 second per tick)
            time.sleep(1)
            
    except KeyboardInterrupt:
        print("\n\n" + "="*70)
        print("SHUTTING DOWN")
        print("="*70)
        
        # Print final status
        paper_trading.print_status()
        
        # Print final statistics
        status = paper_trading.get_status()
        stats = status["statistics"]["positions"]
        
        print("\n📊 FINAL STATISTICS:")
        print(f"  Total Positions: {stats['total_positions']}")
        print(f"  Winning Positions: {stats['winning_positions']}")
        print(f"  Losing Positions: {stats['losing_positions']}")
        print(f"  Win Rate: {stats['win_rate']:.1f}%")
        print(f"  Cumulative P&L: ₹{stats['cumulative_pnl']:.2f}")
        print(f"  Transaction Costs: ₹{stats['cumulative_costs']:.2f}")
        print(f"  Net P&L: ₹{stats['net_pnl']:.2f}")
        print(f"  Average P&L: ₹{stats['average_pnl']:.2f}")
        print(f"  Max Profit: ₹{stats['max_profit']:.2f}")
        print(f"  Max Loss: ₹{stats['max_loss']:.2f}")
        
        print("\n✅ Paper trading session ended")
        print("="*70 + "\n")
        
        logger.info("PaperTrading", "Paper trading session ended")


if __name__ == "__main__":
    main()

# Made with Bob
