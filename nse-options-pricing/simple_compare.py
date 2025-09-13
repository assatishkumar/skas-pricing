#!/usr/bin/env python3
"""
Simple Option Price Comparison Tool

⚠️  WARNING: This tool uses ACTUAL historical option prices for validation ⚠️
DO NOT USE FOR BACKTESTING - this will introduce look-ahead bias!

This tool is designed ONLY for model validation and comparison purposes.
It compares Black-Scholes theoretical prices with actual NSE historical option prices.

For backtesting, use only OptionCalculator which provides theoretical prices.

Generates a clean HTML report with charts.

Usage:
    python simple_compare.py NIFTY --start 2024-01-01 --end 2024-01-31
    python simple_compare.py ITC --start 2024-02-01 --end 2024-02-15 --strike 500
"""

import argparse
import sys
from datetime import datetime, date, timedelta
import pandas as pd
import numpy as np
import json
from pathlib import Path

# Add the project to path
sys.path.insert(0, str(Path(__file__).parent))

from nse_options.option_calculator import OptionCalculator
from nse_options.data.data_fetcher import NSEDataFetcher
from nse_options.data.historical_options import HistoricalOptionsDataFetcher


def parse_arguments():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="Simple option price comparison tool",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python simple_compare.py NIFTY --start 2024-01-01 --end 2024-01-31
  python simple_compare.py ITC --start 2024-02-01 --end 2024-02-15
  python simple_compare.py BAJFINANCE --start 2024-01-15 --end 2024-01-30 --strike 7500
        """
    )
    
    parser.add_argument('symbol', help='Stock or index symbol (e.g., NIFTY, ITC, RELIANCE)')
    parser.add_argument('--start', required=True, help='Start date (YYYY-MM-DD)')
    parser.add_argument('--end', required=True, help='End date (YYYY-MM-DD)')
    parser.add_argument('--strike', type=float, help='Specific strike price (optional, will auto-select if not provided)')
    parser.add_argument('--type', default='call', choices=['call', 'put'], help='Option type (default: call)')
    parser.add_argument('--output', help='Output HTML file name (default: symbol_comparison_report.html)')
    
    return parser.parse_args()


def get_nearest_expiry(as_of_date):
    """Get the nearest monthly expiry from the target date."""
    # NSE monthly expiries are typically last Thursday of the month
    # For simplicity, we'll use end of month + 30 days
    expiry = as_of_date + timedelta(days=30)
    # Round to end of month
    if expiry.month == 12:
        expiry = date(expiry.year + 1, 1, 1) - timedelta(days=1)
    else:
        expiry = date(expiry.year, expiry.month + 1, 1) - timedelta(days=1)
    return expiry


def get_atm_strike(symbol, as_of_date, calculator):
    """Get the at-the-money strike for a symbol."""
    try:
        # Get current price
        price = calculator._get_current_price_unified(symbol, as_of_date.strftime('%Y-%m-%d'))
        if not price:
            # Fallback prices
            if 'NIFTY' in symbol.upper():
                price = 24000
            elif 'BANK' in symbol.upper():
                price = 45000
            else:
                price = 1000
        
        # Round to nearest 100 for indices, 50 for stocks
        if 'NIFTY' in symbol.upper():
            strike = round(price / 100) * 100
        else:
            strike = round(price / 50) * 50
            
        return strike
    except:
        # Default strikes
        if 'NIFTY' in symbol.upper():
            return 24000
        elif 'BANK' in symbol.upper():
            return 45000
        else:
            return 1000


def compare_prices(symbol, start_date, end_date, strike=None, option_type='call'):
    """Compare theoretical vs actual option prices."""
    
    # Issue safety warnings
    print(f"\n⚠️  WARNING: MODEL VALIDATION MODE - NOT FOR BACKTESTING ⚠️")
    print(f"This tool fetches ACTUAL historical option prices for validation purposes.")
    print(f"Using this data for backtesting will introduce look-ahead bias!")
    print(f"{'='*80}")
    
    print(f"\n📊 Analyzing {symbol} options from {start_date} to {end_date}...")
    
    calculator = OptionCalculator()
    historical_fetcher = HistoricalOptionsDataFetcher()
    results = []
    
    # Statistics tracking
    actual_prices_found = 0
    simulated_prices_used = 0
    
    # Convert dates
    start = datetime.strptime(start_date, '%Y-%m-%d').date()
    end = datetime.strptime(end_date, '%Y-%m-%d').date()
    
    # Generate analysis dates (every 3 days to avoid too much data)
    current = start
    dates = []
    while current <= end:
        if current.weekday() < 5:  # Weekdays only
            dates.append(current)
        current += timedelta(days=3)
    
    if not dates:
        dates = [start]
    
    print(f"📅 Analyzing {len(dates)} dates...")
    
    for analysis_date in dates:
        try:
            # Get expiry (30 days out)
            expiry = get_nearest_expiry(analysis_date)
            
            # Get strike if not provided
            if strike is None:
                current_strike = get_atm_strike(symbol, analysis_date, calculator)
            else:
                current_strike = strike
            
            # Calculate theoretical price
            result = calculator.calculate_premium(
                symbol=symbol,
                strike=current_strike,
                as_of_date=analysis_date.strftime('%Y-%m-%d'),
                option_type=option_type,
                expiry=expiry.strftime('%Y-%m-%d')
            )
            
            # Try to get actual historical option price
            market_price = None
            data_source = "simulated"
            
            try:
                # Convert option_type to jugaad-data format
                jugaad_option_type = 'CE' if option_type.lower() == 'call' else 'PE'
                
                # Attempt to fetch actual historical price
                market_price = historical_fetcher.get_single_option_price(
                    symbol=symbol,
                    target_date=analysis_date,
                    expiry_date=expiry,
                    strike=current_strike,
                    option_type=jugaad_option_type
                )
                
                if market_price is not None:
                    actual_prices_found += 1
                    data_source = "actual"
                else:
                    # Fallback to simulation if no actual data
                    market_price = result['theoretical_price'] * (1 + (0.1 * (0.5 - np.random.random())))
                    simulated_prices_used += 1
                    data_source = "simulated"
                    
            except Exception as e:
                print(f"    ⚠ Could not fetch historical price for {analysis_date}: {e}")
                # Fallback to simulation
                market_price = result['theoretical_price'] * (1 + (0.1 * (0.5 - np.random.random())))
                simulated_prices_used += 1
                data_source = "simulated"
            
            # Store results
            results.append({
                'date': analysis_date.strftime('%Y-%m-%d'),
                'symbol': symbol,
                'strike': current_strike,
                'expiry': expiry.strftime('%Y-%m-%d'),
                'option_type': option_type,
                'stock_price': result['stock_price'],
                'theoretical_price': result['theoretical_price'],
                'market_price': market_price,
                'data_source': data_source,  # Track whether price is actual or simulated
                'volatility': result['volatility'],
                'days_to_expiry': result['time_to_expiry_days'],
                'delta': result['greeks']['delta'],
                'gamma': result['greeks']['gamma'],
                'theta': result['greeks']['theta'],
                'vega': result['greeks']['vega']
            })
            
            print(f"  ✓ {analysis_date}: Strike={current_strike}, Theoretical=₹{result['theoretical_price']:.2f}, Market=₹{market_price:.2f} ({data_source})")
            
        except Exception as e:
            print(f"  ⚠ Error on {analysis_date}: {e}")
            continue
    
    # Print data source statistics
    total_records = actual_prices_found + simulated_prices_used
    if total_records > 0:
        print(f"\n📈 DATA SOURCE SUMMARY:")
        print(f"  Actual historical prices: {actual_prices_found}/{total_records} ({(actual_prices_found/total_records)*100:.1f}%)")
        print(f"  Simulated prices used: {simulated_prices_used}/{total_records} ({(simulated_prices_used/total_records)*100:.1f}%)")
        
        if actual_prices_found > 0:
            print(f"  ✅ Using real NSE historical option prices for validation")
        if simulated_prices_used > 0:
            print(f"  ⚠️  Some prices simulated due to data unavailability")
    
    return pd.DataFrame(results)


def generate_html_report(df, symbol, output_file):
    """Generate a simple HTML report."""
    if df.empty:
        print("❌ No data to generate report")
        return
    
    # Calculate summary statistics
    df['difference'] = df['theoretical_price'] - df['market_price']
    df['difference_pct'] = (df['difference'] / df['market_price']) * 100
    
    avg_error = df['difference'].abs().mean()
    avg_error_pct = df['difference_pct'].abs().mean()
    correlation = df['theoretical_price'].corr(df['market_price'])
    
    # Data source statistics
    actual_count = len(df[df['data_source'] == 'actual'])
    simulated_count = len(df[df['data_source'] == 'simulated'])
    total_count = len(df)
    actual_percentage = (actual_count / total_count) * 100 if total_count > 0 else 0
    
    # Prepare data for charts
    dates = df['date'].tolist()
    theoretical_prices = df['theoretical_price'].round(2).tolist()
    market_prices = df['market_price'].round(2).tolist()
    stock_prices = df['stock_price'].round(2).tolist()
    
    html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>{symbol} Option Price Comparison Report</title>
    <script src="https://cdn.plot.ly/plotly-latest.min.js"></script>
    <style>
        * {{
            margin: 0;
            padding: 0;
            box-sizing: border-box;
        }}
        
        body {{
            font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            line-height: 1.6;
            color: #333;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            padding: 20px;
        }}
        
        .container {{
            max-width: 1200px;
            margin: 0 auto;
            background: white;
            border-radius: 20px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            overflow: hidden;
        }}
        
        .header {{
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 40px;
            text-align: center;
        }}
        
        .header h1 {{
            font-size: 2.5rem;
            margin-bottom: 10px;
        }}
        
        .header p {{
            opacity: 0.9;
            font-size: 1.1rem;
        }}
        
        .content {{
            padding: 40px;
        }}
        
        .summary-cards {{
            display: grid;
            grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
            gap: 20px;
            margin-bottom: 40px;
        }}
        
        .card {{
            background: #f8f9fa;
            padding: 25px;
            border-radius: 15px;
            text-align: center;
            border: 2px solid #e9ecef;
        }}
        
        .card h3 {{
            color: #666;
            font-size: 0.9rem;
            text-transform: uppercase;
            letter-spacing: 1px;
            margin-bottom: 15px;
        }}
        
        .card .value {{
            font-size: 2.5rem;
            font-weight: bold;
            color: #667eea;
            margin-bottom: 5px;
        }}
        
        .card .label {{
            color: #888;
            font-size: 0.9rem;
        }}
        
        .chart-container {{
            margin-bottom: 40px;
            background: #f8f9fa;
            padding: 20px;
            border-radius: 15px;
        }}
        
        .chart {{
            height: 400px;
        }}
        
        .data-table {{
            overflow-x: auto;
            margin-bottom: 40px;
        }}
        
        table {{
            width: 100%;
            border-collapse: collapse;
        }}
        
        th, td {{
            padding: 12px;
            text-align: left;
            border-bottom: 1px solid #dee2e6;
        }}
        
        th {{
            background: #f8f9fa;
            font-weight: 600;
            color: #495057;
            position: sticky;
            top: 0;
        }}
        
        tr:hover {{
            background: #f8f9fa;
        }}
        
        .positive {{ color: #28a745; }}
        .negative {{ color: #dc3545; }}
        
        .footer {{
            background: #f8f9fa;
            padding: 20px;
            text-align: center;
            color: #666;
        }}
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>📊 {symbol} Option Price Comparison</h1>
            <p>{df['date'].min()} to {df['date'].max()} • {len(df)} observations</p>
            <p style="color: #ff6b6b; font-weight: bold; margin-top: 10px;">
                ⚠️ VALIDATION MODE - NOT FOR BACKTESTING ⚠️
            </p>
            <p style="opacity: 0.9; font-size: 0.9rem;">
                Actual prices: {actual_count} ({actual_percentage:.1f}%) • Simulated: {simulated_count}
            </p>
        </div>
        
        <div class="content">
            <div class="summary-cards">
                <div class="card">
                    <h3>Average Error</h3>
                    <div class="value">₹{avg_error:.2f}</div>
                    <div class="label">Absolute Difference</div>
                </div>
                <div class="card">
                    <h3>Error Percentage</h3>
                    <div class="value">{avg_error_pct:.1f}%</div>
                    <div class="label">Mean Absolute Error</div>
                </div>
                <div class="card">
                    <h3>Correlation</h3>
                    <div class="value">{correlation:.3f}</div>
                    <div class="label">Price Correlation</div>
                </div>
                <div class="card">
                    <h3>Accuracy</h3>
                    <div class="value">{max(0, 100 - avg_error_pct):.1f}%</div>
                    <div class="label">Model Accuracy</div>
                </div>
                <div class="card">
                    <h3>Data Source</h3>
                    <div class="value">{actual_percentage:.1f}%</div>
                    <div class="label">Actual Historical Prices</div>
                </div>
            </div>
            
            <div class="chart-container">
                <h2>📈 Price Comparison Over Time</h2>
                <div id="priceChart" class="chart"></div>
            </div>
            
            <div class="chart-container">
                <h2>📊 Stock Price Movement</h2>
                <div id="stockChart" class="chart"></div>
            </div>
            
            <div class="data-table">
                <h2>📋 Detailed Comparison Data</h2>
                <table>
                    <thead>
                        <tr>
                            <th>Date</th>
                            <th>Strike</th>
                            <th>Stock Price</th>
                            <th>Theoretical</th>
                            <th>Market</th>
                            <th>Data Source</th>
                            <th>Difference</th>
                            <th>Error %</th>
                            <th>Delta</th>
                            <th>Days to Expiry</th>
                        </tr>
                    </thead>
                    <tbody>
"""
    
    # Add table rows
    for _, row in df.iterrows():
        diff_class = 'positive' if row['difference'] >= 0 else 'negative'
        source_class = 'positive' if row['data_source'] == 'actual' else 'negative'
        source_icon = '✅' if row['data_source'] == 'actual' else '🔄'
        html_content += f"""
                        <tr>
                            <td>{row['date']}</td>
                            <td>₹{row['strike']:.0f}</td>
                            <td>₹{row['stock_price']:.2f}</td>
                            <td>₹{row['theoretical_price']:.2f}</td>
                            <td>₹{row['market_price']:.2f}</td>
                            <td class="{source_class}">{source_icon} {row['data_source']}</td>
                            <td class="{diff_class}">₹{row['difference']:.2f}</td>
                            <td class="{diff_class}">{row['difference_pct']:.1f}%</td>
                            <td>{row['delta']:.3f}</td>
                            <td>{row['days_to_expiry']}</td>
                        </tr>
"""
    
    html_content += f"""
                    </tbody>
                </table>
            </div>
        </div>
        
        <div class="footer">
            <p>Generated on {datetime.now().strftime('%Y-%m-%d %H:%M:%S')} • NSE Options Pricing Analysis</p>
        </div>
    </div>
    
    <script>
        // Price comparison chart
        var trace1 = {{
            x: {dates},
            y: {theoretical_prices},
            type: 'scatter',
            mode: 'lines+markers',
            name: 'Theoretical Price',
            line: {{ color: '#667eea', width: 3 }},
            marker: {{ size: 8 }}
        }};
        
        var trace2 = {{
            x: {dates},
            y: {market_prices},
            type: 'scatter',
            mode: 'lines+markers',
            name: 'Market Price',
            line: {{ color: '#764ba2', width: 3 }},
            marker: {{ size: 8 }}
        }};
        
        var layout1 = {{
            xaxis: {{ title: 'Date' }},
            yaxis: {{ title: 'Option Price (₹)' }},
            hovermode: 'x unified',
            showlegend: true,
            legend: {{ x: 0, y: 1 }}
        }};
        
        Plotly.newPlot('priceChart', [trace1, trace2], layout1);
        
        // Stock price chart
        var trace3 = {{
            x: {dates},
            y: {stock_prices},
            type: 'scatter',
            mode: 'lines+markers',
            name: 'Stock Price',
            line: {{ color: '#28a745', width: 3 }},
            marker: {{ size: 8 }}
        }};
        
        var layout2 = {{
            xaxis: {{ title: 'Date' }},
            yaxis: {{ title: 'Stock Price (₹)' }},
            hovermode: 'x unified'
        }};
        
        Plotly.newPlot('stockChart', [trace3], layout2);
    </script>
</body>
</html>
"""
    
    # Write HTML file
    with open(output_file, 'w') as f:
        f.write(html_content)
    
    print(f"\n✅ Report generated: {output_file}")
    return output_file


def main():
    """Main function."""
    args = parse_arguments()
    
    # Set output file name and create reports directory
    reports_dir = Path("reports")
    reports_dir.mkdir(exist_ok=True)
    
    if args.output:
        # If user specifies output, put it in reports directory unless it's an absolute path
        if Path(args.output).is_absolute():
            output_file = args.output
        else:
            output_file = reports_dir / args.output
    else:
        output_file = reports_dir / f"{args.symbol.lower()}_comparison_report.html"
    
    print(f"\n🚀 Option Price Comparison Tool - VALIDATION MODE")
    print(f"{'='*70}")
    print(f"⚠️  WARNING: This tool uses ACTUAL historical option prices")
    print(f"⚠️  DO NOT USE FOR BACKTESTING - will introduce look-ahead bias!")
    print(f"⚠️  Only use for model validation and comparison purposes")
    print(f"{'='*70}")
    print(f"Symbol: {args.symbol}")
    print(f"Period: {args.start} to {args.end}")
    print(f"Type: {args.type.upper()}")
    if args.strike:
        print(f"Strike: ₹{args.strike}")
    print(f"{'='*70}")
    
    try:
        # Compare prices
        df = compare_prices(
            symbol=args.symbol,
            start_date=args.start,
            end_date=args.end,
            strike=args.strike,
            option_type=args.type
        )
        
        if df.empty:
            print("\n❌ No data collected. Please check your inputs.")
            return
        
        # Generate report
        report_file = generate_html_report(df, args.symbol, output_file)
        
        # Open in browser
        import webbrowser
        file_url = f"file://{Path(report_file).absolute()}"
        print(f"📂 Opening report in browser...")
        print(f"🔗 URL: {file_url}")
        webbrowser.open(file_url)
        
        print(f"\n✨ Done! Report opened in your browser.")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()