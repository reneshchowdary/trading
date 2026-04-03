# Broker Connectivity Service

A production-grade, fault-tolerant service for maintaining continuous connectivity to the Dhan broker API. This service provides reliable broker connectivity with automatic health monitoring, retry logic, and comprehensive logging.

## Features

- **Continuous Operation**: Runs unattended for extended periods
- **Automatic Health Checks**: Verifies broker connectivity every 60 seconds (configurable)
- **Fault Tolerance**: Automatic retry logic with configurable attempts and delays
- **Graceful Recovery**: Handles network interruptions, API timeouts, and authentication issues
- **Structured Logging**: Production-ready logs with timestamps, module names, and error details
- **Signal Handling**: Graceful shutdown on SIGINT/SIGTERM
- **Zero Downtime**: Continues running even when API calls fail

## Architecture

```
src/
├── broker_service/
│   ├── __init__.py
│   ├── dhan_client.py       # Dhan API wrapper with retry logic
│   ├── health_monitor.py    # Health check service
│   └── service.py           # Main service orchestrator
└── utils/
    ├── __init__.py
    ├── config.py            # Configuration management
    └── logger.py            # Structured logging
```

## Requirements

- Python 3.8+
- Dhan API credentials (Client ID and Access Token)

## Installation

1. **Clone or navigate to the project directory**

2. **Install dependencies**
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables**
   ```bash
   cp .env.example .env
   ```
   
   Edit `.env` and add your Dhan API credentials:
   ```
   DHAN_CLIENT_ID=your_client_id_here
   DHAN_ACCESS_TOKEN=your_access_token_here
   ```

## Usage

### Starting the Service

```bash
# Load environment variables and start the service
export $(cat .env | xargs) && python -m src.broker_service.service
```

Or on Unix-like systems:
```bash
source .env
python -m src.broker_service.service
```

### Stopping the Service

Press `Ctrl+C` or send a SIGTERM signal for graceful shutdown:
```bash
kill -TERM <process_id>
```

## Configuration

All configuration is managed through environment variables:

| Variable | Required | Default | Description |
|----------|----------|---------|-------------|
| `DHAN_CLIENT_ID` | Yes | - | Your Dhan client ID |
| `DHAN_ACCESS_TOKEN` | Yes | - | Your Dhan access token |
| `HEALTH_CHECK_INTERVAL` | No | 60 | Health check interval in seconds |
| `MAX_RETRIES` | No | 3 | Maximum retry attempts for failed API calls |
| `RETRY_DELAY` | No | 2 | Delay between retries in seconds |
| `LOG_FILE` | No | logs/system.log | Path to log file |

## Logging

Logs are written to both console and file (`logs/system.log` by default).

### Log Format
```
YYYY-MM-DD HH:MM:SS | ServiceName | ModuleName | LEVEL | Message
```

### Example Log Output
```
2026-03-30 17:50:15 | BrokerConnectivityService | BrokerConnectivityService | INFO | Starting Broker Connectivity Service
2026-03-30 17:50:15 | BrokerConnectivityService | DhanClient | INFO | Attempting to connect to Dhan API
2026-03-30 17:50:16 | BrokerConnectivityService | DhanClient | INFO | Successfully connected to Dhan API
2026-03-30 17:50:16 | BrokerConnectivityService | HealthMonitor | INFO | Starting health monitor with 60s interval
2026-03-30 17:51:16 | BrokerConnectivityService | HealthMonitor | INFO | Performing health check #1
2026-03-30 17:51:16 | BrokerConnectivityService | DhanClient | INFO | Health check passed
```

## Reliability Features

### Automatic Retry Logic
- Failed API calls are automatically retried up to 3 times (configurable)
- 2-second delay between retries (configurable)
- Detailed error logging for diagnostics

### Health Monitoring
- Periodic health checks verify broker connectivity
- Runs in a separate thread to avoid blocking
- Tracks success/failure statistics
- Automatic recovery if health monitor stops

### Error Handling
The service handles:
- Network interruptions
- API timeouts
- Invalid responses
- Authentication failures
- Unexpected exceptions

### Graceful Shutdown
- Responds to SIGINT (Ctrl+C) and SIGTERM signals
- Stops health monitoring cleanly
- Logs shutdown statistics
- No data loss or corruption

## Monitoring

### Health Check Statistics
The service tracks:
- Total health checks performed
- Successful checks
- Failed checks
- Success rate percentage

Statistics are logged when the service stops.

### Log Monitoring
Monitor the service by tailing the log file:
```bash
tail -f logs/system.log
```

## Troubleshooting

### Service Won't Start
1. Verify environment variables are set correctly
2. Check that `DHAN_CLIENT_ID` and `DHAN_ACCESS_TOKEN` are valid
3. Ensure the `logs/` directory is writable

### Connection Failures
- Check network connectivity
- Verify API credentials are current
- Review logs for specific error messages
- Ensure Dhan API is accessible

### High Failure Rate
- Check Dhan API status
- Verify token hasn't expired
- Review network stability
- Consider increasing `RETRY_DELAY`

## Production Deployment

### Running as a Background Service

**Using nohup:**
```bash
nohup python -m src.broker_service.service > /dev/null 2>&1 &
```

**Using systemd (Linux):**

Create `/etc/systemd/system/broker-connectivity.service`:
```ini
[Unit]
Description=Broker Connectivity Service
After=network.target

[Service]
Type=simple
User=your_user
WorkingDirectory=/path/to/Trading
EnvironmentFile=/path/to/Trading/.env
ExecStart=/usr/bin/python3 -m src.broker_service.service
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

Enable and start:
```bash
sudo systemctl enable broker-connectivity
sudo systemctl start broker-connectivity
sudo systemctl status broker-connectivity
```

### Log Rotation

Configure logrotate to manage log files:

Create `/etc/logrotate.d/broker-connectivity`:
```
/path/to/Trading/logs/system.log {
    daily
    rotate 30
    compress
    delaycompress
    notifempty
    create 0644 your_user your_group
    postrotate
        systemctl reload broker-connectivity > /dev/null 2>&1 || true
    endscript
}
```

## Success Criteria

The service is considered operational when:
- ✅ Runs continuously for 6+ hours without crashing
- ✅ Performs health checks every minute
- ✅ Automatically retries failed API calls
- ✅ Logs all operations with proper structure
- ✅ Recovers from transient failures
- ✅ Requires no manual intervention

## Development

### Project Structure
- `src/broker_service/`: Core service components
- `src/utils/`: Shared utilities (config, logging)
- `logs/`: Log file directory (created automatically)
- `requirements.txt`: Python dependencies
- `.env.example`: Configuration template

### Adding New Features
The modular architecture allows easy extension:
- Add new API methods to `dhan_client.py`
- Implement additional monitors in separate modules
- Extend configuration in `config.py`
- Add new log levels or formats in `logger.py`

## License

This is a proprietary trading system component. All rights reserved.

## Support

For issues or questions:
1. Check the logs in `logs/system.log`
2. Review the troubleshooting section
3. Verify configuration and credentials
4. Check Dhan API documentation

---

**Note**: This service is designed for production use with real trading credentials. Always test in a safe environment before deploying to production.