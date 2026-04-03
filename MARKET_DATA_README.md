# Market Data Ingestion Service - Step 2

## Overview

The Market Data Ingestion Service is a production-grade component that connects to Dhan's live market data feed, subscribes to configured instruments, receives real-time ticks, and maintains an in-memory buffer of the latest data.

## Architecture

```
src/market_data/
├── tick_buffer.py           # In-memory storage for latest ticks
├── websocket_client.py      # Dhan WebSocket feed wrapper
├── subscription_manager.py  # Instrument subscription management
├── reconnect_manager.py     # Automatic reconnection with backoff
└── service.py              # Main service orchestrator
```

## Features

### Core Functionality
- ✅ WebSocket connection to Dhan market feed
- ✅ Configurable instrument subscriptions
- ✅ Real-time tick data reception
- ✅ In-memory tick buffer (latest tick per instrument)
- ✅ Structured logging of all events
- ✅ Automatic reconnection with exponential backoff
- ✅ Graceful shutdown handling

### Reliability
- **Automatic Reconnection**: Exponential backoff (2s to 60s)
- **Error Handling**: Malformed messages don't crash the service
- **Thread Safety**: Tick buffer uses locks for concurrent access
- **Connection Monitoring**: Tracks connection state and statistics

### Observability
- **Structured Logs**: All events logged with timestamps and context
- **Statistics Tracking**: Tick counts, instrument counts, success rates
- **Connection Events**: Connect, disconnect, reconnect attempts logged
- **Tick Reception**: Periodic logging of tick statistics

## Configuration

### Instruments

Edit `config/instruments.json` to configure which instruments to subscribe to:

```json
{
  "instruments": [
    {
      "exchange_segment": "NSE_EQ",
      "security_id": "1333",
      "symbol": "HDFCBANK"
    }
  ]
}
```

**Exchange Segments:**
- `NSE_EQ`: NSE Equity
- `NSE_FNO`: NSE Futures & Options
- `BSE_EQ`: BSE Equity
- `MCX`: MCX Commodities

### Environment Variables

Uses the same `.env` file as the broker service:
- `DHAN_CLIENT_ID`: Your Dhan client ID
- `DHAN_ACCESS_TOKEN`: Your Dhan access token

## Usage

### Starting the Service

```bash
./run_market_data.sh
```

Or manually:
```bash
export $(cat .env | grep -v '^#' | xargs)
python3 -m src.market_data.service
```

### Stopping the Service

Press `Ctrl+C` for graceful shutdown.

## Components

### 1. Tick Buffer (`tick_buffer.py`)

Thread-safe in-memory storage for the latest tick of each instrument.

**Features:**
- Stores one tick per instrument (always latest)
- Thread-safe with RLock
- Tracks total ticks received
- Provides statistics

**Usage:**
```python
buffer = TickBuffer()
buffer.update_tick(security_id, symbol, tick_data)
tick = buffer.get_tick(security_id)
stats = buffer.get_statistics()
```

### 2. WebSocket Client (`websocket_client.py`)

Wrapper for Dhan MarketFeed with callback support.

**Features:**
- Connects to Dhan WebSocket feed
- Subscribes/unsubscribes to instruments
- Callbacks for ticks, connect, disconnect
- Handles connection lifecycle

**Callbacks:**
- `on_tick`: Called for each tick received
- `on_connect`: Called when connection established
- `on_disconnect`: Called when connection lost

### 3. Subscription Manager (`subscription_manager.py`)

Manages instrument configuration and subscription state.

**Features:**
- Stores instrument definitions
- Tracks subscription status
- Provides formatted instrument lists for API
- Statistics on subscriptions

### 4. Reconnect Manager (`reconnect_manager.py`)

Handles automatic reconnection with exponential backoff.

**Features:**
- Exponential backoff (2s → 4s → 8s → ... → 60s max)
- Configurable max attempts (default: unlimited)
- Runs in background thread
- Stops on successful reconnect

**Backoff Strategy:**
- Initial delay: 2 seconds
- Multiplier: 2x
- Max delay: 60 seconds

### 5. Main Service (`service.py`)

Orchestrates all components and manages service lifecycle.

**Responsibilities:**
- Initialize all components
- Start WebSocket feed
- Handle callbacks
- Manage reconnection
- Log statistics
- Graceful shutdown

## Logging

All logs written to `logs/system.log` with structured format:

```
YYYY-MM-DD HH:MM:SS | ServiceName | ModuleName | LEVEL | Message
```

**Key Log Events:**
- Connection started
- Connection successful
- Subscription request sent
- Tick received (every 100th logged at INFO)
- Reconnect attempt
- Reconnect success
- Disconnect reason
- Parsing errors

## Tick Data Format

Ticks are stored with the following structure:

```python
{
    "symbol": "HDFCBANK",
    "security_id": "1333",
    "last_price": 1650.50,
    "volume": 1000000,
    "timestamp": datetime(...),
    "raw_data": {...},  # Full tick payload
    "received_at": datetime(...)
}
```

## Error Handling

### Recoverable Errors
- Network disconnections → Auto-reconnect
- Malformed messages → Logged, processing continues
- API timeouts → Retry with backoff
- Subscription failures → Logged, can retry

### Non-Recoverable Errors
- Invalid credentials → Service stops
- Configuration errors → Service stops

## Performance

### Memory Usage
- One tick per instrument (minimal memory footprint)
- No historical data stored
- Tick buffer size: O(n) where n = number of instruments

### CPU Usage
- Minimal processing per tick
- Thread-safe operations use locks (brief)
- Background reconnection thread (idle most of the time)

## Testing

The service includes a small test set of 3 instruments:
- HDFCBANK (NSE_EQ:1333)
- TCS (NSE_EQ:11536)
- RELIANCE (NSE_EQ:13)

This validates:
- Feed connectivity
- Tick reception
- Parsing correctness
- Reconnection logic
- Logging behavior

## Production Considerations

### Scaling
- Add more instruments to `config/instruments.json`
- Monitor memory usage as instrument count grows
- Consider tick rate limits from broker

### Monitoring
- Tail logs: `tail -f logs/system.log`
- Check tick statistics periodically
- Monitor reconnection frequency

### Deployment
- Run as systemd service (see broker service README)
- Use log rotation
- Monitor process health
- Set up alerts for frequent disconnections

## Integration

The tick buffer can be accessed by other components:

```python
from src.market_data.service import MarketDataService

# Access tick buffer
service = MarketDataService(config, instruments)
tick = service.tick_buffer.get_tick(security_id)
all_ticks = service.tick_buffer.get_all_ticks()
stats = service.tick_buffer.get_statistics()
```

## Success Criteria

✅ Connects to Dhan live market data  
✅ Subscribes to configured instruments  
✅ Receives ticks continuously  
✅ Logs connection and tick activity  
✅ Reconnects automatically after disconnect  
✅ Runs for multiple hours without crashing  

## Next Steps

This service provides the foundation for:
- Real-time price monitoring
- Technical indicator calculation
- Strategy signal generation
- Order execution triggers

## Troubleshooting

### Service Won't Start
1. Check `.env` file exists and has valid credentials
2. Verify `config/instruments.json` format
3. Check logs for specific errors

### No Ticks Received
1. Verify instruments are valid and trading
2. Check market hours (9:15 AM - 3:30 PM IST)
3. Review subscription logs for errors
4. Verify Dhan API access token is current

### Frequent Disconnections
1. Check network stability
2. Review Dhan API status
3. Verify token hasn't expired
4. Check for rate limiting

### High Memory Usage
1. Reduce number of subscribed instruments
2. Check for memory leaks in callbacks
3. Monitor tick buffer size

## Support

For issues:
1. Check `logs/system.log` for errors
2. Verify configuration
3. Test with minimal instrument set
4. Review Dhan API documentation

---

**Note**: This is a production-ready market data ingestion layer. It does not include trading logic, indicators, or AI components.