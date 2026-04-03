#!/usr/bin/env python3
"""
Live paper trading runner.

Integrates live market data with paper trading system.
Runs the full pipeline on real market sessions.
"""
import sys
import time
from pathlib import Path
from datetime import datetime
from typing import Optional

# Load environment variables from .env file
from dotenv import load_dotenv
load_dotenv()

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.utils.logger import StructuredLogger
from src.utils.config import Config
from src.strategy.dema_ema_crossover_strategy import DEMACrossoverStrategy
from src.strategy.base_strategy import StrategyConfig, MarketData
from src.options.trade_service import OptionsTradeService
from src.paper_trading.paper_trading_service import PaperTradingService
from src.paper_trading.candle_aggregator import CandleAggregator, Candle
from src.market_data.service import MarketDataService
from src.market_data.subscription_manager import Instrument
from src.execution.market_hours import MarketHoursChecker


class LivePaperTradingRunner:
    """
    Orchestrates live paper trading with market data integration.
    
    Pipeline:
    Live Ticks → Candle Aggregation → Strategy Evaluation → 
    Signal Generation → Options Construction → Paper Execution → P&L Tracking
    """
    
    def __init__(self, config: Config, logger: StructuredLogger):
        """
        Initialize live paper trading runner.
        
        Args:
            config: Configuration
            logger: Structured logger
        """
        self.config = config
        self.logger = logger
        self.module_name = "LivePaperTrading"
        
        # Initialize strategy
        strategy_config = StrategyConfig()
        strategy_config.set("min_crossover_strength", 0.05)
        
        self.strategy = DEMACrossoverStrategy(
            security_ids=["NIFTY 50"],
            config=strategy_config,
            logger=logger
        )
        
        # Initialize options service
        self.options_service = OptionsTradeService(
            logger=logger,
            otm_distance=50,
            hedge_distance=100,
            profit_target_pct=0.5,
            stop_loss_pct=2.0
        )
        
        # Initialize paper trading service
        self.paper_trading = PaperTradingService(
            strategy=self.strategy,
            options_service=self.options_service,
            logger=logger,
            transaction_cost_per_trade=100.0,
            slippage_pct=0.5,
            profit_target_pct=50.0,
            stop_loss_pct=200.0
        )
        
        # Initialize candle aggregator
        self.candle_aggregator = CandleAggregator(
            security_id="13",  # NIFTY 50 security ID
            logger=logger,
            on_candle_complete=self._on_candle_complete
        )
        
        # Initialize market hours checker
        self.market_hours = MarketHoursChecker(logger)
        
        # Initialize market data service
        instruments = [
            Instrument(
                exchange_segment="NSE_FO",
                security_id="13",  # NIFTY 50
                symbol="NIFTY 50"
            )
        ]
        
        self.market_data_service = MarketDataService(config, instruments)
        
        # State tracking
        self.last_candle_time: Optional[datetime] = None
        self.candle_count = 0
        self.tick_count = 0
        self.last_status_print = datetime.now()
        
        self.logger.info(
            self.module_name,
            "Live paper trading runner initialized"
        )
    
    def _on_tick(self, tick_data: dict):
        """
        Process incoming tick from market data service.
        
        Args:
            tick_data: Tick data dictionary
        """
        try:
            self.tick_count += 1
            
            # Extract tick information
            security_id = str(tick_data.get('security_id') or tick_data.get('securityId', ''))
            ltp = float(tick_data.get('LTP', 0))
            volume = int(tick_data.get('volume', 0))
            tick_time = datetime.now()  # Use current time if not provided
            
            if 'timestamp' in tick_data:
                tick_time = tick_data['timestamp']
            
            # Log tick (debug level to avoid spam)
            self.logger.debug(
                self.module_name,
                f"Tick: {security_id} @ ₹{ltp:.2f} (volume: {volume})"
            )
            
            # Process tick through candle aggregator
            self.candle_aggregator.process_tick(
                price=ltp,
                volume=volume,
                tick_time=tick_time
            )
            
            # Print status every 60 seconds
            if (datetime.now() - self.last_status_print).total_seconds() >= 60:
                self._print_status()
                self.last_status_print = datetime.now()
        
        except Exception as e:
            self.logger.error(
                self.module_name,
                f"Error processing tick: {e}"
            )
    
    def _on_candle_complete(self, candle: Candle):
        """
        Process completed candle through strategy pipeline.
        
        Args:
            candle: Completed 15-minute candle
        """
        try:
            self.candle_count += 1
            self.last_candle_time = candle.timestamp
            
            self.logger.info(
                self.module_name,
                f"📊 Candle #{self.candle_count} completed: "
                f"{candle.timestamp.strftime('%Y-%m-%d %H:%M')} | "
                f"O:{candle.open:.2f} H:{candle.high:.2f} L:{candle.low:.2f} C:{candle.close:.2f}"
            )
            
            # Get previous candle for prev_close
            prev_candles = self.candle_aggregator.get_completed_candles()
            prev_close = prev_candles[-2].close if len(prev_candles) >= 2 else candle.open
            
            # Create market data for strategy
            market_data = MarketData(
                security_id="NIFTY 50",
                timestamp=candle.timestamp,
                ltp=candle.close,
                volume=candle.volume,
                open_price=candle.open,
                high_price=candle.high,
                low_price=candle.low,
                close_price=candle.close,
                prev_close=prev_close
            )
            
            # Process through paper trading pipeline
            result = self.paper_trading.process_market_data(market_data)
            
            # Log significant events
            if result.get("signal_generated"):
                self.logger.info(
                    self.module_name,
                    f"📊 Signal: {result['signal_action']}"
                )
            
            if result.get("trade_executed"):
                self.logger.info(
                    self.module_name,
                    f"✅ Trade: {result['message']}"
                )
            
            if result.get("exit_triggered"):
                self.logger.info(
                    self.module_name,
                    f"🔔 Exit: {result['message']}"
                )
            
            # Print status after candle processing
            self._print_status()
        
        except Exception as e:
            self.logger.error(
                self.module_name,
                f"Error processing completed candle: {e}"
            )
    
    def _print_status(self):
        """Print current status to console."""
        print("\n" + "="*70)
        print("LIVE PAPER TRADING STATUS")
        print("="*70)
        print(f"Time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
        
        # Market status
        market_status = self.market_hours.get_market_status()
        print(f"Market: {market_status['session']} ({'OPEN' if market_status['is_open'] else 'CLOSED'})")
        
        # Data status
        print(f"\n📊 DATA STATUS:")
        print(f"  Ticks Received: {self.tick_count}")
        print(f"  Candles Completed: {self.candle_count}")
        if self.last_candle_time:
            print(f"  Last Candle: {self.last_candle_time.strftime('%H:%M')}")
        
        # Current candle info
        current_candle_info = self.candle_aggregator.get_current_candle_info()
        if current_candle_info:
            print(f"\n📈 CURRENT CANDLE (Building):")
            print(f"  Period: {datetime.fromisoformat(current_candle_info['start_time']).strftime('%H:%M')} - "
                  f"{datetime.fromisoformat(current_candle_info['end_time']).strftime('%H:%M')}")
            if current_candle_info['close']:
                print(f"  Price: ₹{current_candle_info['close']:.2f}")
            print(f"  Ticks: {current_candle_info['tick_count']}")
        
        # Paper trading status
        self.paper_trading.print_status()
    
    def start(self):
        """Start live paper trading."""
        self.logger.info(
            self.module_name,
            "Starting live paper trading"
        )
        
        print("\n" + "="*70)
        print("LIVE PAPER TRADING SYSTEM")
        print("="*70)
        print("\nStrategy: DEMA(10)/EMA(21) Crossover")
        print("  - BULLISH Signal → SELL PUT SPREAD")
        print("  - BEARISH Signal → SELL CALL SPREAD")
        print("  - EXIT Signal → Close position")
        print("\nUnderlying: NIFTY 50")
        print("Data Source: Live Market Data (Dhan WebSocket)")
        print("Candle Interval: 15 minutes")
        print("Mode: PAPER TRADING (No real money)")
        print("="*70 + "\n")
        
        # Check market status
        market_status = self.market_hours.get_market_status()
        print(f"Market Status: {market_status['session']}")
        print(f"Can Trade: {market_status['can_place_orders']}")
        print(f"Reason: {market_status['reason']}\n")
        
        if not market_status['is_open']:
            if market_status.get('time_until_open_seconds'):
                hours = market_status['time_until_open_seconds'] / 3600
                print(f"⏰ Market opens in {hours:.1f} hours")
            print("\n⚠️  Market is currently closed. Waiting for market hours...")
            print("Press Ctrl+C to exit\n")
        
        print("🚀 Starting market data connection...")
        print("⚠️  This is LIVE PAPER TRADING - no real orders will be placed\n")
        
        # Override market data service tick callback
        original_on_tick = self.market_data_service._on_tick
        
        def combined_on_tick(tick_data):
            # Call original handler (for buffer updates)
            original_on_tick(tick_data)
            # Call our handler (for candle aggregation)
            self._on_tick(tick_data)
        
        self.market_data_service._on_tick = combined_on_tick
        
        # Start market data service
        try:
            self.market_data_service.start()
            
            # Keep-alive loop - prevents script from exiting
            # Print status every 60 seconds and check if service is still running
            self.logger.info(
                self.module_name,
                "Entering keep-alive loop (Ctrl+C to exit)"
            )
            
            while True:
                time.sleep(60)
                
                # Print periodic status
                self._print_status()
                
                # Check if market data service is still running
                if not self.market_data_service._running:
                    self.logger.warning(
                        self.module_name,
                        "Market data service stopped unexpectedly"
                    )
                    break
                
                # Log heartbeat
                self.logger.debug(
                    self.module_name,
                    f"Heartbeat: {self.tick_count} ticks, {self.candle_count} candles"
                )
        
        except KeyboardInterrupt:
            self.logger.info(self.module_name, "Keyboard interrupt received")
            self.stop()
        except Exception as e:
            self.logger.error(self.module_name, f"Fatal error: {e}")
            import traceback
            traceback.print_exc()
            self.stop()
    
    def stop(self):
        """Stop live paper trading."""
        self.logger.info(
            self.module_name,
            "Stopping live paper trading"
        )
        
        print("\n\n" + "="*70)
        print("SHUTTING DOWN")
        print("="*70)
        
        # Force complete current candle if any
        if self.candle_aggregator.current_candle:
            self.candle_aggregator.force_complete_current_candle(datetime.now())
        
        # Print final status
        self._print_status()
        
        # Stop market data service
        self.market_data_service.stop()
        
        # Print final statistics
        print("\n📊 SESSION SUMMARY:")
        print(f"  Total Ticks: {self.tick_count}")
        print(f"  Total Candles: {self.candle_count}")
        
        status = self.paper_trading.get_status()
        stats = status["statistics"]["positions"]
        
        print(f"\n💰 TRADING STATISTICS:")
        print(f"  Total Positions: {stats['total_positions']}")
        print(f"  Win Rate: {stats['win_rate']:.1f}%")
        print(f"  Net P&L: ₹{stats['net_pnl']:.2f}")
        print(f"  Average P&L: ₹{stats['average_pnl']:.2f}")
        
        print("\n✅ Live paper trading session ended")
        print("="*70 + "\n")
        
        self.logger.info(
            self.module_name,
            "Live paper trading stopped"
        )


def main():
    """Main entry point."""
    try:
        # Load configuration
        config = Config.from_env()
        config.validate()
        
        # Initialize logger
        logger = StructuredLogger("LivePaperTrading", "logs/live_paper_trading.log")
        logger.info("LivePaperTrading", "Starting live paper trading system")
        
        # Create and start runner
        runner = LivePaperTradingRunner(config, logger)
        runner.start()
    
    except ValueError as e:
        print(f"❌ Configuration error: {e}", file=sys.stderr)
        print("\nPlease ensure .env file is configured with:")
        print("  - DHAN_CLIENT_ID")
        print("  - DHAN_ACCESS_TOKEN")
        sys.exit(1)
    
    except Exception as e:
        print(f"❌ Fatal error: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()

# Made with Bob
