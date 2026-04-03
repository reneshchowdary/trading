"""
Utility script to fetch and display account balance from Dhan API.
Uses the broker connectivity service components.
"""
import sys
import json
from pathlib import Path
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.utils.config import Config
from src.utils.logger import create_logger
from src.broker_service.dhan_client import DhanClient, DhanClientError


def main():
    """Fetch and display account balance."""
    try:
        # Load configuration
        print("Loading configuration...")
        config = Config.from_env()
        config.validate()
        
        # Create logger
        logger = create_logger("BalanceFetcher", "logs/balance.log")
        
        # Initialize Dhan client
        print("Connecting to Dhan API...")
        client = DhanClient(
            client_id=config.dhan_client_id,
            access_token=config.dhan_access_token,
            logger=logger,
            max_retries=config.max_retries,
            retry_delay=config.retry_delay
        )
        
        client.connect()
        print("✓ Connected successfully\n")
        
        # Fetch fund limits (balance information)
        print("Fetching account balance...")
        fund_limits = client.get_fund_limits()
        
        print("\n" + "=" * 60)
        print("ACCOUNT BALANCE INFORMATION")
        print("=" * 60)
        
        if isinstance(fund_limits, dict):
            # Pretty print the balance information
            print(json.dumps(fund_limits, indent=2))
        else:
            print(fund_limits)
        
        print("=" * 60)
        print("\n✓ Balance fetched successfully")
        
    except ValueError as e:
        print(f"\n❌ Configuration error: {e}", file=sys.stderr)
        print("\nMake sure you have set up your .env file with valid credentials.")
        sys.exit(1)
    
    except DhanClientError as e:
        print(f"\n❌ API error: {e}", file=sys.stderr)
        sys.exit(1)
    
    except Exception as e:
        print(f"\n❌ Unexpected error: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()

# Made with Bob
