#!/bin/bash
# Market Data Service Startup Script

set -e

echo "=== Market Data Ingestion Service ==="
echo ""

# Check if .env file exists
if [ ! -f .env ]; then
    echo "ERROR: .env file not found!"
    echo "Please copy .env.example to .env and configure your credentials:"
    echo "  cp .env.example .env"
    echo ""
    exit 1
fi

# Load environment variables
echo "Loading configuration from .env..."
export $(cat .env | grep -v '^#' | xargs)

# Verify required environment variables
if [ -z "$DHAN_CLIENT_ID" ] || [ -z "$DHAN_ACCESS_TOKEN" ]; then
    echo "ERROR: Required environment variables not set!"
    echo "Please configure DHAN_CLIENT_ID and DHAN_ACCESS_TOKEN in .env"
    echo ""
    exit 1
fi

# Check if Python is available
if ! command -v python3 &> /dev/null; then
    echo "ERROR: Python 3 is not installed!"
    exit 1
fi

# Check if dependencies are installed
echo "Checking dependencies..."
if ! python3 -c "import dhanhq" 2>/dev/null; then
    echo "Installing dependencies..."
    pip3 install -r requirements.txt
fi

# Check if instruments config exists
if [ ! -f config/instruments.json ]; then
    echo "WARNING: config/instruments.json not found!"
    echo "Using default instruments from service code"
fi

# Create logs directory if it doesn't exist
mkdir -p logs

echo ""
echo "Starting Market Data Service..."
echo "Press Ctrl+C to stop"
echo ""
echo "Logs: logs/system.log"
echo ""

# Run the service
python3 -m src.market_data.service

# Made with Bob
