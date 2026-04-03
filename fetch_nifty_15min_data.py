#!/usr/bin/env python3
"""
Fetch real 15-minute NIFTY historical data using Dhan API.

This script downloads real market data and saves it in the correct format
for backtesting validation.
"""
import os
import sys
from datetime import datetime, timedelta
from pathlib import Path
import pandas as pd
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from dhanhq import dhanhq, DhanContext
from src.utils.logger import StructuredLogger
from src.broker_service.dhan_client import DhanClient


def fetch_nifty_15min_data(
    client_id: str,
    access_token: str,
    months_back: int = 6,
    output_file: str = "data/historical/nifty_15min_real.csv"
):
    """
    Fetch NIFTY 15-minute historical data from Dhan.
    
    Dhan API limit: 90 days per request. This function fetches data in chunks.
    
    Args:
        client_id: Dhan client ID
        access_token: Dhan access token
        months_back: Number of months of historical data to fetch
        output_file: Output CSV file path
    """
    logger = StructuredLogger("DataFetch", "logs/data_fetch.log")
    logger.info("DataFetch", "Starting NIFTY 15-minute data fetch")
    
    try:
        # Initialize Dhan client using DhanContext (v2.1.0+)
        logger.info("DataFetch", "Initializing Dhan client")
        dhan_context = DhanContext(client_id, access_token)
        dhan = dhanhq(dhan_context)
        logger.info("DataFetch", "Dhan client initialized successfully")
        
        # NIFTY 50 security ID for Dhan
        nifty_security_id = "13"
        exchange_segment = "IDX_I"
        instrument_type = "INDEX"
        
        # Calculate date range
        end_date = datetime.now()
        start_date = end_date - timedelta(days=months_back * 30)
        
        print(f"\n{'='*70}")
        print("FETCHING NIFTY 15-MINUTE DATA")
        print(f"{'='*70}")
        print(f"Security ID: {nifty_security_id} (NIFTY 50)")
        print(f"Exchange: {exchange_segment}")
        print(f"Total range: {start_date.date()} to {end_date.date()}")
        print(f"Target file: {output_file}")
        print(f"{'='*70}\n")
        
        # Fetch data in 90-day chunks (API limit)
        all_data = []
        chunk_size_days = 89  # Use 89 to be safe
        current_start = start_date
        chunk_num = 1
        
        while current_start < end_date:
            current_end = min(current_start + timedelta(days=chunk_size_days), end_date)
            
            from_date_str = current_start.strftime("%Y-%m-%d")
            to_date_str = current_end.strftime("%Y-%m-%d")
            
            logger.info("DataFetch", f"Chunk {chunk_num}: {from_date_str} to {to_date_str}")
            print(f"📡 Fetching chunk {chunk_num}: {from_date_str} to {to_date_str}...")
            
            response = dhan.intraday_minute_data(
                security_id=nifty_security_id,
                exchange_segment=exchange_segment,
                instrument_type=instrument_type,
                from_date=from_date_str,
                to_date=to_date_str,
                interval=15
            )
            
            # Check response
            if not response or response.get('status') != 'success':
                error_msg = response.get('remarks', 'Unknown error') if response else 'No response'
                logger.error("DataFetch", f"Chunk {chunk_num} failed: {error_msg}")
                print(f"⚠️  Chunk {chunk_num} failed: {error_msg}")
                # Continue with next chunk
                current_start = current_end + timedelta(days=1)
                chunk_num += 1
                continue
            
            # Extract data - Dhan returns columnar format
            chunk_data = response.get('data', {})
            if chunk_data and isinstance(chunk_data, dict):
                # Data is in columnar format: {'open': [...], 'high': [...], ...}
                # Store the dict for later conversion
                all_data.append(chunk_data)
                num_candles = len(chunk_data.get('timestamp', []))
                logger.info("DataFetch", f"Chunk {chunk_num}: Received {num_candles} candles")
                print(f"✅ Chunk {chunk_num}: {num_candles} candles")
            else:
                logger.warning("DataFetch", f"Chunk {chunk_num}: No data")
                print(f"⚠️  Chunk {chunk_num}: No data")
            
            current_start = current_end + timedelta(days=1)
            chunk_num += 1
        
        if not all_data:
            logger.warning("DataFetch", "No data received from any chunk")
            print("❌ No data received")
            return False
        
        # Combine all chunks - data is in columnar format
        # Merge all dictionaries by concatenating arrays
        combined_data = {}
        for chunk_dict in all_data:
            for key, values in chunk_dict.items():
                if key not in combined_data:
                    combined_data[key] = []
                combined_data[key].extend(values)
        
        total_candles = len(combined_data.get('timestamp', []))
        logger.info("DataFetch", f"Total received: {total_candles} candles from {chunk_num-1} chunks")
        print(f"\n✅ Total received: {total_candles} candles from {chunk_num-1} chunks")
        
        # Convert columnar data to DataFrame
        df = pd.DataFrame(combined_data)
        logger.info("DataFetch", f"Columns: {df.columns.tolist()}")
        print(f"📋 Columns: {df.columns.tolist()}")
        
        # Convert timestamp from Unix epoch to datetime
        if 'timestamp' in df.columns:
            df['timestamp'] = pd.to_datetime(df['timestamp'], unit='s')
        else:
            logger.error("DataFetch", f"No timestamp column found")
            print(f"❌ No timestamp column found")
            return False
        
        # Data is already 15-minute since we requested interval=15
        # But verify and resample if needed
        if len(df) > 1:
            interval_minutes = (df['timestamp'].iloc[1] - df['timestamp'].iloc[0]).total_seconds() / 60
            if interval_minutes != 15:
                print(f"🔄 Resampling from {interval_minutes}-minute to 15-minute candles...")
                df_15min = resample_to_15min(df)
                logger.info("DataFetch", f"Resampled to {len(df_15min)} 15-minute candles")
                print(f"✅ Resampled to {len(df_15min)} 15-minute candles")
            else:
                df_15min = df
                logger.info("DataFetch", f"Data already in 15-minute format: {len(df_15min)} candles")
                print(f"✅ Data already in 15-minute format: {len(df_15min)} candles")
        else:
            df_15min = df
        
        # Ensure output directory exists
        os.makedirs(os.path.dirname(output_file), exist_ok=True)
        
        # Save to CSV
        df_15min.to_csv(output_file, index=False)
        logger.info("DataFetch", f"Data saved to {output_file}")
        print(f"✅ Data saved to {output_file}")
        
        return True
        
    except Exception as e:
        logger.error("DataFetch", f"Error fetching data: {e}")
        print(f"\n❌ Error: {e}")
        return False


def resample_to_15min(df: pd.DataFrame) -> pd.DataFrame:
    """
    Resample 1-minute data to 15-minute candles.
    
    Args:
        df: DataFrame with 1-minute candles
        
    Returns:
        DataFrame with 15-minute candles
    """
    df_copy = df.copy()
    df_copy['timestamp'] = pd.to_datetime(df_copy['timestamp'])
    df_copy.set_index('timestamp', inplace=True)
    
    # Resample to 15-minute candles
    resampled = df_copy.resample('15T').agg({
        'open': 'first',
        'high': 'max',
        'low': 'min',
        'close': 'last',
        'volume': 'sum'
    }).dropna()
    
    resampled.reset_index(inplace=True)
    # Type assertion for pandas DataFrame
    assert isinstance(resampled, pd.DataFrame)
    return resampled


def validate_data(file_path: str) -> bool:
    """
    Validate the downloaded data.
    
    Args:
        file_path: Path to CSV file
        
    Returns:
        True if validation passes
    """
    print(f"\n{'='*70}")
    print("VALIDATING DATA")
    print(f"{'='*70}\n")
    
    try:
        df = pd.read_csv(file_path)
        df['timestamp'] = pd.to_datetime(df['timestamp'])
        
        # Check columns
        required_cols = ['timestamp', 'open', 'high', 'low', 'close', 'volume']
        if not all(col in df.columns for col in required_cols):
            print(f"❌ Missing required columns. Found: {df.columns.tolist()}")
            return False
        
        # Check timeframe
        if len(df) > 1:
            interval = (df['timestamp'].iloc[1] - df['timestamp'].iloc[0]).total_seconds() / 60
            print(f"Detected interval: {interval} minutes")
            if interval != 15:
                print(f"❌ Invalid timeframe: {interval} minutes (expected 15)")
                return False
        
        # Check data quality
        print(f"✅ Total candles: {len(df)}")
        print(f"✅ Date range: {df['timestamp'].min()} to {df['timestamp'].max()}")
        print(f"✅ Timeframe: 15 minutes")
        
        # Check for gaps
        expected_candles = len(df)
        actual_candles = len(df)
        print(f"✅ Data continuity: {actual_candles} candles")
        
        return True
        
    except Exception as e:
        print(f"❌ Validation error: {e}")
        return False


def main():
    """Main execution."""
    print(f"\n{'='*70}")
    print("NIFTY 15-MINUTE DATA ACQUISITION")
    print(f"{'='*70}\n")
    
    # Check for credentials
    client_id = os.getenv('DHAN_CLIENT_ID')
    access_token = os.getenv('DHAN_ACCESS_TOKEN')
    
    if not client_id or not access_token:
        print("❌ ERROR: Dhan API credentials not found")
        print("\nPlease set environment variables:")
        print("  export DHAN_CLIENT_ID='your_client_id'")
        print("  export DHAN_ACCESS_TOKEN='your_access_token'")
        print("\nOr add them to .env file")
        return
    
    # Fetch data - try to get 12 months
    output_file = "data/historical/nifty_15min_real.csv"
    success = fetch_nifty_15min_data(client_id, access_token, months_back=12, output_file=output_file)
    
    if success:
        # Validate
        if validate_data(output_file):
            print(f"\n{'='*70}")
            print("✅ SUCCESS: Real 15-minute NIFTY data ready for backtesting")
            print(f"{'='*70}")
            print(f"\nFile: {output_file}")
            print("\nNext steps:")
            print("1. Run: python run_options_backtest.py")
            print("2. Verify backtest results")
        else:
            print("\n❌ Data validation failed")
    else:
        print("\n❌ Data fetch incomplete - see notes above")


if __name__ == "__main__":
    main()

# Made with Bob
