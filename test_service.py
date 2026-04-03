"""
Test script to verify the broker connectivity service components.
Tests configuration, logging, and service initialization without requiring API credentials.
"""
import os
import sys
import tempfile
from pathlib import Path

# Add src to path
sys.path.insert(0, str(Path(__file__).parent))

from src.utils.config import Config
from src.utils.logger import create_logger


def test_configuration():
    """Test configuration loading and validation."""
    print("Testing Configuration...")
    
    # Test missing credentials
    try:
        config = Config.from_env()
        print("  ❌ Should have raised ValueError for missing credentials")
        return False
    except ValueError as e:
        print(f"  ✓ Correctly raised error for missing credentials: {e}")
    
    # Test with valid credentials
    os.environ["DHAN_CLIENT_ID"] = "test_client_id"
    os.environ["DHAN_ACCESS_TOKEN"] = "test_access_token"
    
    try:
        config = Config.from_env()
        assert config.dhan_client_id == "test_client_id"
        assert config.dhan_access_token == "test_access_token"
        assert config.health_check_interval == 60
        assert config.max_retries == 3
        assert config.retry_delay == 2
        print("  ✓ Configuration loaded successfully")
        
        # Test validation
        config.validate()
        print("  ✓ Configuration validation passed")
        
        return True
    except Exception as e:
        print(f"  ❌ Configuration test failed: {e}")
        return False


def test_logging():
    """Test structured logging."""
    print("\nTesting Logging...")
    
    try:
        with tempfile.TemporaryDirectory() as tmpdir:
            log_file = os.path.join(tmpdir, "test.log")
            logger = create_logger("TestService", log_file)
            
            # Test different log levels
            logger.info("TestModule", "Test info message")
            logger.warning("TestModule", "Test warning message")
            logger.error("TestModule", "Test error message", Exception("Test exception"))
            
            # Verify log file was created
            assert os.path.exists(log_file), "Log file not created"
            
            # Read and verify log content
            with open(log_file, 'r') as f:
                content = f.read()
                assert "TestService" in content
                assert "TestModule" in content
                assert "Test info message" in content
                assert "Test warning message" in content
                assert "Test error message" in content
            
            print("  ✓ Logging system working correctly")
            print("  ✓ Log file created and formatted properly")
            return True
            
    except Exception as e:
        print(f"  ❌ Logging test failed: {e}")
        return False


def test_project_structure():
    """Test that all required files and directories exist."""
    print("\nTesting Project Structure...")
    
    required_files = [
        "src/__init__.py",
        "src/utils/__init__.py",
        "src/utils/config.py",
        "src/utils/logger.py",
        "src/broker_service/__init__.py",
        "src/broker_service/dhan_client.py",
        "src/broker_service/health_monitor.py",
        "src/broker_service/service.py",
        "requirements.txt",
        ".env.example",
        "README.md",
        ".gitignore",
        "run.sh"
    ]
    
    all_exist = True
    for file_path in required_files:
        if os.path.exists(file_path):
            print(f"  ✓ {file_path}")
        else:
            print(f"  ❌ {file_path} missing")
            all_exist = False
    
    return all_exist


def test_imports():
    """Test that all modules can be imported."""
    print("\nTesting Module Imports...")
    
    try:
        from src.utils.config import Config
        print("  ✓ src.utils.config")
        
        from src.utils.logger import StructuredLogger, create_logger
        print("  ✓ src.utils.logger")
        
        from src.broker_service.dhan_client import DhanClient, DhanClientError
        print("  ✓ src.broker_service.dhan_client")
        
        from src.broker_service.health_monitor import HealthMonitor
        print("  ✓ src.broker_service.health_monitor")
        
        from src.broker_service.service import BrokerConnectivityService
        print("  ✓ src.broker_service.service")
        
        return True
        
    except ImportError as e:
        print(f"  ❌ Import failed: {e}")
        return False


def main():
    """Run all tests."""
    print("=" * 60)
    print("Broker Connectivity Service - Component Tests")
    print("=" * 60)
    
    results = {
        "Project Structure": test_project_structure(),
        "Module Imports": test_imports(),
        "Configuration": test_configuration(),
        "Logging": test_logging()
    }
    
    print("\n" + "=" * 60)
    print("Test Results Summary")
    print("=" * 60)
    
    for test_name, passed in results.items():
        status = "✓ PASSED" if passed else "❌ FAILED"
        print(f"{test_name}: {status}")
    
    all_passed = all(results.values())
    
    print("\n" + "=" * 60)
    if all_passed:
        print("✓ All tests passed!")
        print("\nThe service is ready to run.")
        print("Next steps:")
        print("1. Copy .env.example to .env")
        print("2. Add your Dhan API credentials to .env")
        print("3. Run: ./run.sh")
    else:
        print("❌ Some tests failed. Please review the errors above.")
    print("=" * 60)
    
    return 0 if all_passed else 1


if __name__ == "__main__":
    sys.exit(main())

# Made with Bob
