"""
HTML Report Generator for Backtest Results.

Generates a comprehensive HTML report with trade details, equity curve, and metrics.
"""
from typing import Dict, List
from datetime import datetime
from pathlib import Path


class HTMLReportGenerator:
    """Generate HTML reports from backtest results."""
    
    def __init__(self):
        """Initialize HTML report generator."""
        self.template = self._get_template()
    
    def generate_report(
        self,
        results: Dict,
        output_file: str
    ) -> str:
        """
        Generate HTML report from backtest results.
        
        Args:
            results: Backtest results dictionary
            output_file: Output HTML file path
            
        Returns:
            Path to generated HTML file
        """
        # Extract data
        backtest_info = results['backtest_info']
        capital = results['capital']
        performance = results['performance']
        trades = results['trades']
        equity_curve = results.get('equity_curve', [])
        
        # Generate HTML sections
        html = self.template
        
        # Replace placeholders
        html = html.replace('{{TITLE}}', f"Backtest Report - {backtest_info['security']}")
        html = html.replace('{{STRATEGY}}', backtest_info['strategy'])
        html = html.replace('{{SECURITY}}', backtest_info['security'])
        html = html.replace('{{START_DATE}}', backtest_info['period']['start'][:10])
        html = html.replace('{{END_DATE}}', backtest_info['period']['end'][:10])
        html = html.replace('{{TOTAL_CANDLES}}', str(backtest_info['total_candles']))
        html = html.replace('{{TIMEFRAME}}', backtest_info.get('timeframe', 'unknown'))
        html = html.replace('{{DATA_SOURCE}}', backtest_info.get('data_source', 'unknown'))
        
        # Capital metrics
        html = html.replace('{{INITIAL_CAPITAL}}', f"₹{capital['initial_capital']:,.0f}")
        html = html.replace('{{FINAL_CAPITAL}}', f"₹{capital['final_capital']:,.0f}")
        html = html.replace('{{PEAK_CAPITAL}}', f"₹{capital['peak_capital']:,.0f}")
        html = html.replace('{{TOTAL_RETURN}}', f"{capital['total_return_pct']:.2f}%")
        html = html.replace('{{MAX_DRAWDOWN}}', f"{capital['max_drawdown_pct']:.2f}%")
        html = html.replace('{{RISK_PER_TRADE}}', f"{capital['risk_per_trade_pct']:.1f}%")
        html = html.replace('{{LOT_SIZE}}', str(capital['lot_size']))
        
        # Performance metrics
        html = html.replace('{{TOTAL_TRADES}}', str(performance['total_trades']))
        html = html.replace('{{WINNING_TRADES}}', str(performance['winning_trades']))
        html = html.replace('{{LOSING_TRADES}}', str(performance['losing_trades']))
        html = html.replace('{{WIN_RATE}}', f"{performance['win_rate']:.1f}%")
        html = html.replace('{{TOTAL_PNL}}', f"₹{performance['total_pnl']:.2f}")
        html = html.replace('{{AVG_PNL}}', f"₹{performance['avg_pnl']:.2f}")
        html = html.replace('{{MAX_PROFIT}}', f"₹{performance['max_profit']:.2f}")
        html = html.replace('{{MAX_LOSS}}', f"₹{performance['max_loss']:.2f}")
        
        # Generate trades table
        trades_html = self._generate_trades_table(trades)
        html = html.replace('{{TRADES_TABLE}}', trades_html)
        
        # Generate equity curve data
        equity_data = self._generate_equity_data(equity_curve, capital['initial_capital'])
        html = html.replace('{{EQUITY_DATA}}', equity_data)
        
        # Write to file
        output_path = Path(output_file)
        output_path.parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_file, 'w') as f:
            f.write(html)
        
        return output_file
    
    def _generate_trades_table(self, trades: List[Dict]) -> str:
        """Generate HTML table for trades."""
        if not trades:
            return '<tr><td colspan="15">No trades executed</td></tr>'
        
        rows = []
        for trade in trades:
            # Determine row class based on P&L
            pnl = trade.get('pnl', 0)
            row_class = 'profit' if pnl > 0 else 'loss' if pnl < 0 else 'neutral'
            
            # Format dates
            entry_date = trade['entry_time'][:10] if trade.get('entry_time') else 'N/A'
            entry_time = trade['entry_time'][11:16] if trade.get('entry_time') else ''
            exit_date = trade['exit_time'][:10] if trade.get('exit_time') else 'Open'
            exit_time = trade['exit_time'][11:16] if trade.get('exit_time') else ''
            
            # Calculate holding period
            if trade.get('entry_time') and trade.get('exit_time'):
                entry_dt = datetime.fromisoformat(trade['entry_time'])
                exit_dt = datetime.fromisoformat(trade['exit_time'])
                holding_days = (exit_dt - entry_dt).days
                holding_hours = ((exit_dt - entry_dt).seconds // 3600)
                holding = f"{holding_days}d {holding_hours}h"
            else:
                holding = 'N/A'
            
            row = f'''
            <tr class="{row_class}">
                <td>{trade.get('trade_number', 'N/A')}</td>
                <td>{entry_date}<br><small>{entry_time}</small></td>
                <td>{exit_date}<br><small>{exit_time}</small></td>
                <td>{trade.get('direction', 'N/A')}</td>
                <td>{trade.get('spread_type', 'N/A')}</td>
                <td>{trade.get('short_strike', 'N/A')}</td>
                <td>{trade.get('long_strike', 'N/A')}</td>
                <td>{trade.get('dte_at_entry', 'N/A')}</td>
                <td>{trade.get('quantity', 1)}</td>
                <td>₹{trade.get('entry_credit', 0):.2f}</td>
                <td>₹{trade.get('exit_debit', 0):.2f}</td>
                <td class="pnl">₹{pnl:.2f}</td>
                <td>{trade.get('pnl_percent', 0):.1f}%</td>
                <td>{trade.get('exit_reason', 'N/A')}</td>
                <td>{holding}</td>
            </tr>
            '''
            rows.append(row)
        
        return '\n'.join(rows)
    
    def _generate_equity_data(self, equity_curve: List[Dict], initial_capital: float) -> str:
        """Generate JavaScript data for equity curve chart."""
        if not equity_curve:
            # Return initial capital point
            return f"[{{x: new Date(), y: {initial_capital}}}]"
        
        points = []
        for point in equity_curve:
            timestamp = point['timestamp']
            capital = point['capital']
            points.append(f"{{x: new Date('{timestamp}'), y: {capital}}}")
        
        return '[' + ',\n'.join(points) + ']'
    
    def _get_template(self) -> str:
        """Get HTML template."""
        return '''<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{{TITLE}}</title>
    <script src="https://cdn.jsdelivr.net/npm/chart.js@4.4.0/dist/chart.umd.min.js"></script>
    <style>
        * {
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }
        
        body {
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Oxygen, Ubuntu, Cantarell, sans-serif;
            background: #f5f5f5;
            color: #333;
            line-height: 1.6;
        }
        
        .container {
            max-width: 1400px;
            margin: 0 auto;
            padding: 20px;
        }
        
        header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 30px;
            border-radius: 10px;
            margin-bottom: 30px;
            box-shadow: 0 4px 6px rgba(0,0,0,0.1);
        }
        
        header h1 {
            font-size: 2em;
            margin-bottom: 10px;
        }
        
        header p {
            opacity: 0.9;
            font-size: 1.1em;
        }
        
        .metrics-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-bottom: 30px;
        }
        
        .metric-card {
            background: white;
            padding: 20px;
            border-radius: 10px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        
        .metric-card h3 {
            color: #666;
            font-size: 0.9em;
            text-transform: uppercase;
            letter-spacing: 0.5px;
            margin-bottom: 10px;
        }
        
        .metric-card .value {
            font-size: 1.8em;
            font-weight: bold;
            color: #333;
        }
        
        .metric-card .value.positive {
            color: #10b981;
        }
        
        .metric-card .value.negative {
            color: #ef4444;
        }
        
        .section {
            background: white;
            padding: 30px;
            border-radius: 10px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
            margin-bottom: 30px;
        }
        
        .section h2 {
            margin-bottom: 20px;
            color: #667eea;
            border-bottom: 2px solid #667eea;
            padding-bottom: 10px;
        }
        
        .chart-container {
            position: relative;
            height: 400px;
            margin: 20px 0;
        }
        
        table {
            width: 100%;
            border-collapse: collapse;
            font-size: 0.9em;
        }
        
        th {
            background: #f8f9fa;
            padding: 12px 8px;
            text-align: left;
            font-weight: 600;
            color: #666;
            border-bottom: 2px solid #dee2e6;
            position: sticky;
            top: 0;
        }
        
        td {
            padding: 10px 8px;
            border-bottom: 1px solid #dee2e6;
        }
        
        tr.profit {
            background: #f0fdf4;
        }
        
        tr.loss {
            background: #fef2f2;
        }
        
        tr.neutral {
            background: #f9fafb;
        }
        
        tr:hover {
            background: #e5e7eb;
        }
        
        .pnl {
            font-weight: bold;
        }
        
        .profit .pnl {
            color: #10b981;
        }
        
        .loss .pnl {
            color: #ef4444;
        }
        
        .table-container {
            max-height: 600px;
            overflow-y: auto;
            border: 1px solid #dee2e6;
            border-radius: 5px;
        }
        
        .info-grid {
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(200px, 1fr));
            gap: 15px;
            margin-bottom: 20px;
        }
        
        .info-item {
            padding: 10px;
            background: #f8f9fa;
            border-radius: 5px;
        }
        
        .info-item strong {
            display: block;
            color: #666;
            font-size: 0.85em;
            margin-bottom: 5px;
        }
        
        .info-item span {
            font-size: 1.1em;
            color: #333;
        }
        
        footer {
            text-align: center;
            padding: 20px;
            color: #666;
            font-size: 0.9em;
        }
        
        @media print {
            body {
                background: white;
            }
            
            .section {
                box-shadow: none;
                page-break-inside: avoid;
            }
        }
    </style>
</head>
<body>
    <div class="container">
        <header>
            <h1>📊 Options Backtest Report</h1>
            <p>{{STRATEGY}} on {{SECURITY}}</p>
            <p>{{START_DATE}} to {{END_DATE}}</p>
        </header>
        
        <div class="section">
            <h2>📈 Capital Performance</h2>
            <div class="metrics-grid">
                <div class="metric-card">
                    <h3>Initial Capital</h3>
                    <div class="value">{{INITIAL_CAPITAL}}</div>
                </div>
                <div class="metric-card">
                    <h3>Final Capital</h3>
                    <div class="value">{{FINAL_CAPITAL}}</div>
                </div>
                <div class="metric-card">
                    <h3>Total Return</h3>
                    <div class="value">{{TOTAL_RETURN}}</div>
                </div>
                <div class="metric-card">
                    <h3>Max Drawdown</h3>
                    <div class="value negative">{{MAX_DRAWDOWN}}</div>
                </div>
            </div>
            
            <div class="chart-container">
                <canvas id="equityChart"></canvas>
            </div>
        </div>
        
        <div class="section">
            <h2>📊 Trading Performance</h2>
            <div class="metrics-grid">
                <div class="metric-card">
                    <h3>Total Trades</h3>
                    <div class="value">{{TOTAL_TRADES}}</div>
                </div>
                <div class="metric-card">
                    <h3>Win Rate</h3>
                    <div class="value">{{WIN_RATE}}</div>
                </div>
                <div class="metric-card">
                    <h3>Total P&L</h3>
                    <div class="value">{{TOTAL_PNL}}</div>
                </div>
                <div class="metric-card">
                    <h3>Average P&L</h3>
                    <div class="value">{{AVG_PNL}}</div>
                </div>
                <div class="metric-card">
                    <h3>Max Profit</h3>
                    <div class="value positive">{{MAX_PROFIT}}</div>
                </div>
                <div class="metric-card">
                    <h3>Max Loss</h3>
                    <div class="value negative">{{MAX_LOSS}}</div>
                </div>
            </div>
        </div>
        
        <div class="section">
            <h2>ℹ️ Backtest Configuration</h2>
            <div class="info-grid">
                <div class="info-item">
                    <strong>Strategy</strong>
                    <span>{{STRATEGY}}</span>
                </div>
                <div class="info-item">
                    <strong>Security</strong>
                    <span>{{SECURITY}}</span>
                </div>
                <div class="info-item">
                    <strong>Timeframe</strong>
                    <span>{{TIMEFRAME}}</span>
                </div>
                <div class="info-item">
                    <strong>Data Source</strong>
                    <span>{{DATA_SOURCE}}</span>
                </div>
                <div class="info-item">
                    <strong>Total Candles</strong>
                    <span>{{TOTAL_CANDLES}}</span>
                </div>
                <div class="info-item">
                    <strong>Risk per Trade</strong>
                    <span>{{RISK_PER_TRADE}}</span>
                </div>
                <div class="info-item">
                    <strong>Lot Size</strong>
                    <span>{{LOT_SIZE}}</span>
                </div>
            </div>
        </div>
        
        <div class="section">
            <h2>📋 All Trades</h2>
            <div class="table-container">
                <table>
                    <thead>
                        <tr>
                            <th>#</th>
                            <th>Entry</th>
                            <th>Exit</th>
                            <th>Direction</th>
                            <th>Spread Type</th>
                            <th>Short Strike</th>
                            <th>Long Strike</th>
                            <th>DTE</th>
                            <th>Lots</th>
                            <th>Entry Credit</th>
                            <th>Exit Debit</th>
                            <th>P&L</th>
                            <th>P&L %</th>
                            <th>Exit Reason</th>
                            <th>Holding</th>
                        </tr>
                    </thead>
                    <tbody>
                        {{TRADES_TABLE}}
                    </tbody>
                </table>
            </div>
        </div>
        
        <footer>
            <p>Generated on {{GENERATED_DATE}} | Backtest Report</p>
        </footer>
    </div>
    
    <script>
        // Equity Curve Chart
        const ctx = document.getElementById('equityChart').getContext('2d');
        const equityData = {{EQUITY_DATA}};
        
        new Chart(ctx, {
            type: 'line',
            data: {
                datasets: [{
                    label: 'Capital',
                    data: equityData,
                    borderColor: '#667eea',
                    backgroundColor: 'rgba(102, 126, 234, 0.1)',
                    borderWidth: 2,
                    fill: true,
                    tension: 0.4
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                scales: {
                    x: {
                        type: 'time',
                        time: {
                            unit: 'day'
                        },
                        title: {
                            display: true,
                            text: 'Date'
                        }
                    },
                    y: {
                        title: {
                            display: true,
                            text: 'Capital (₹)'
                        },
                        ticks: {
                            callback: function(value) {
                                return '₹' + value.toLocaleString();
                            }
                        }
                    }
                },
                plugins: {
                    legend: {
                        display: false
                    },
                    tooltip: {
                        callbacks: {
                            label: function(context) {
                                return 'Capital: ₹' + context.parsed.y.toLocaleString();
                            }
                        }
                    }
                }
            }
        });
    </script>
</body>
</html>'''.replace('{{GENERATED_DATE}}', datetime.now().strftime('%Y-%m-%d %H:%M:%S'))


# Made with Bob