#!/usr/bin/env python3
"""
Get previous month's high/low prices for stocks and round to nearest strikes.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from nse_options.data.data_fetcher import NSEDataFetcher
from nse_options.utils.strike_patterns import StrikePatternGenerator
from datetime import datetime, date, timedelta
import pandas as pd

def get_previous_month_range():
    """Get start and end dates for previous month."""
    today = date.today()
    # First day of current month
    first_current = today.replace(day=1)
    # Last day of previous month
    last_previous = first_current - timedelta(days=1)
    # First day of previous month
    first_previous = last_previous.replace(day=1)
    
    return first_previous, last_previous

def round_to_nearest_strike(price, symbol, strike_generator):
    """Round price to nearest typical strike for the symbol."""
    try:
        # Get typical strikes for this symbol
        strikes = strike_generator.get_typical_strikes(symbol, price, range_percent=5)
        
        if not strikes:
            # Fallback: round to nearest 5, 10, 25, 50, or 100 based on price level
            if price < 100:
                return round(price / 2.5) * 2.5  # Round to nearest 2.5
            elif price < 500:
                return round(price / 5) * 5      # Round to nearest 5
            elif price < 1000:
                return round(price / 10) * 10    # Round to nearest 10
            elif price < 2000:
                return round(price / 25) * 25    # Round to nearest 25
            else:
                return round(price / 50) * 50    # Round to nearest 50
        
        # Find closest strike
        closest_strike = min(strikes, key=lambda x: abs(x - price))
        return closest_strike
        
    except Exception as e:
        print(f"Error rounding strike for {symbol}: {e}")
        # Simple fallback
        if price < 100:
            return round(price, 1)
        else:
            return round(price)

def main():
    symbols = [
        'ADANIPORTS', 'AXISBANK', 'BAJAJFINSV', 'BAJFINANCE', 'BEL',
        'BHARTIARTL', 'HCLTECH', 'HDFCBANK', 'HINDUNILVR', 'ICICIBANK',
        'INFY', 'ITC', 'KOTAKBANK', 'LT', 'MARUTI',
        'NTPC', 'ONGC', 'RELIANCE', 'SBIN', 'SUNPHARMA',
        'TCS', 'TITAN', 'ULTRACEMCO', 'ZOMATO', 'WIPRO'
    ]
    
    fetcher = NSEDataFetcher()
    strike_generator = StrikePatternGenerator()
    
    # Get previous month date range
    start_date, end_date = get_previous_month_range()
    
    print(f"Previous Month Analysis: {start_date} to {end_date}")
    print("=" * 80)
    print(f"{'Symbol':<12} {'High':<10} {'Low':<10} {'Strike High':<12} {'Strike Low':<12} {'Range %':<10}")
    print("-" * 80)
    
    results = []
    
    for symbol in symbols:
        try:
            # Get historical data for previous month
            data = fetcher.get_historical_data(symbol, start_date, end_date)
            
            if data is not None and not data.empty:
                # Calculate high and low for the month
                monthly_high = data['HIGH'].max()
                monthly_low = data['LOW'].min()
                
                # Round to nearest strikes
                strike_high = round_to_nearest_strike(monthly_high, symbol, strike_generator)
                strike_low = round_to_nearest_strike(monthly_low, symbol, strike_generator)
                
                # Calculate range percentage
                range_pct = ((monthly_high - monthly_low) / monthly_low) * 100
                
                print(f"{symbol:<12} {monthly_high:<10.2f} {monthly_low:<10.2f} {strike_high:<12.2f} {strike_low:<12.2f} {range_pct:<10.1f}%")
                
                results.append({
                    'symbol': symbol,
                    'high': monthly_high,
                    'low': monthly_low,
                    'strike_high': strike_high,
                    'strike_low': strike_low,
                    'range_pct': range_pct
                })
                
            else:
                print(f"{symbol:<12} {'No data':<10} {'No data':<10} {'N/A':<12} {'N/A':<12} {'N/A':<10}")
                
        except Exception as e:
            print(f"{symbol:<12} Error: {str(e)[:30]}")
    
    print("=" * 80)
    print(f"Analysis completed for {len(results)} symbols")
    
    # Summary statistics
    if results:
        avg_range = sum(r['range_pct'] for r in results) / len(results)
        max_range = max(r['range_pct'] for r in results)
        min_range = min(r['range_pct'] for r in results)
        
        print(f"\nRange Statistics:")
        print(f"Average Range: {avg_range:.1f}%")
        print(f"Maximum Range: {max_range:.1f}%")
        print(f"Minimum Range: {min_range:.1f}%")
        
        # Show most volatile stocks
        print(f"\nMost Volatile (Top 5):")
        top_volatile = sorted(results, key=lambda x: x['range_pct'], reverse=True)[:5]
        for stock in top_volatile:
            print(f"  {stock['symbol']}: {stock['range_pct']:.1f}%")

if __name__ == "__main__":
    main()