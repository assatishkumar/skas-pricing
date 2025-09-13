#!/usr/bin/env python3
"""
Diagnostic Script for NSE Price Fetching Issues

This script tests all price fetching methods independently to help diagnose
the "Stock price must be positive" error.

Usage: python diagnostic_script.py [SYMBOL]
Example: python diagnostic_script.py RELIANCE
"""

import sys
import logging
from datetime import date, timedelta
from nse_options.data.data_fetcher import NSEDataFetcher
from nse_options.option_calculator import OptionCalculator

# Set up detailed logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

def test_symbol_price_fetching(symbol: str = "RELIANCE"):
    """Test all price fetching methods for a symbol."""
    print(f"\n{'='*80}")
    print(f"DIAGNOSTIC TEST FOR {symbol}")
    print(f"{'='*80}")
    
    # Initialize components
    fetcher = NSEDataFetcher()
    calculator = OptionCalculator()
    
    # Test 1: Raw stock quote
    print(f"\n{'='*40} TEST 1: Raw Stock Quote {'='*40}")
    try:
        quote = fetcher.get_stock_quote(symbol)
        if quote:
            print(f"✓ Quote retrieved successfully")
            print(f"  Quote type: {type(quote)}")
            print(f"  Keys: {list(quote.keys()) if isinstance(quote, dict) else 'Not a dict'}")
            
            if isinstance(quote, dict) and 'priceInfo' in quote:
                price_info = quote['priceInfo']
                print(f"  PriceInfo type: {type(price_info)}")
                print(f"  PriceInfo keys: {list(price_info.keys()) if isinstance(price_info, dict) else 'Not a dict'}")
                
                if 'lastPrice' in price_info:
                    raw_price = price_info['lastPrice']
                    print(f"  Raw lastPrice: '{raw_price}' (type: {type(raw_price)})")
                else:
                    print("  ✗ No 'lastPrice' in priceInfo")
            else:
                print("  ✗ No 'priceInfo' in quote")
        else:
            print(f"  ✗ No quote returned for {symbol}")
    except Exception as e:
        print(f"  ✗ Error getting quote: {e}")
    
    # Test 2: Current price extraction
    print(f"\n{'='*40} TEST 2: Current Price {'='*40}")
    try:
        price = fetcher.get_current_price(symbol)
        if price is not None:
            print(f"✓ Current price: ₹{price}")
            if price <= 0:
                print(f"  ⚠ WARNING: Price is not positive!")
        else:
            print(f"  ✗ Could not get current price for {symbol}")
    except Exception as e:
        print(f"  ✗ Error getting current price: {e}")
    
    # Test 3: Historical data (recent)
    print(f"\n{'='*40} TEST 3: Recent Historical Data {'='*40}")
    try:
        end_date = date.today()
        start_date = end_date - timedelta(days=7)
        hist_data = fetcher.get_historical_data(symbol, start_date, end_date)
        
        if hist_data is not None and not hist_data.empty:
            print(f"✓ Historical data retrieved: {len(hist_data)} records")
            print(f"  Columns: {list(hist_data.columns)}")
            print(f"  Date range: {hist_data['DATE'].min()} to {hist_data['DATE'].max()}")
            
            if 'CLOSE' in hist_data.columns:
                recent_close = hist_data['CLOSE'].iloc[-1]
                print(f"  Most recent close: ₹{recent_close}")
                if recent_close <= 0:
                    print(f"  ⚠ WARNING: Recent close price is not positive!")
                
                # Check for any negative prices
                negative_prices = hist_data[hist_data['CLOSE'] <= 0]
                if not negative_prices.empty:
                    print(f"  ⚠ WARNING: Found {len(negative_prices)} records with non-positive prices!")
                    print(f"  Bad records: {negative_prices[['DATE', 'CLOSE']].to_string()}")
            else:
                print("  ✗ No 'CLOSE' column in historical data")
        else:
            print(f"  ✗ No historical data returned for {symbol}")
    except Exception as e:
        print(f"  ✗ Error getting historical data: {e}")
    
    # Test 4: Calculator unified price fetching
    print(f"\n{'='*40} TEST 4: Calculator Price Fetching {'='*40}")
    try:
        today = date.today()
        price = calculator._get_stock_price_for_date(symbol, today)
        
        if price is not None:
            print(f"✓ Calculator price for today: ₹{price}")
            if price <= 0:
                print(f"  ⚠ WARNING: Calculator returned non-positive price!")
        else:
            print(f"  ✗ Calculator could not get price for {symbol}")
    except Exception as e:
        print(f"  ✗ Error in calculator price fetching: {e}")
    
    # Test 5: Historical price for yesterday
    print(f"\n{'='*40} TEST 5: Yesterday's Price {'='*40}")
    try:
        yesterday = date.today() - timedelta(days=1)
        price = calculator._get_stock_price_for_date(symbol, yesterday)
        
        if price is not None:
            print(f"✓ Yesterday's price: ₹{price}")
            if price <= 0:
                print(f"  ⚠ WARNING: Yesterday's price is not positive!")
        else:
            print(f"  ✗ Could not get yesterday's price for {symbol}")
    except Exception as e:
        print(f"  ✗ Error getting yesterday's price: {e}")
    
    # Test 6: Full option calculation (to see where it fails)
    print(f"\n{'='*40} TEST 6: Option Calculation {'='*40}")
    try:
        result = calculator.calculate_premium(
            symbol=symbol,
            strike=2500,
            target_date=date.today().strftime('%Y-%m-%d'),
            option_type="call",
            expiry=(date.today() + timedelta(days=30)).strftime('%Y-%m-%d')
        )
        
        print(f"✓ Option calculation succeeded")
        print(f"  Stock price used: ₹{result['stock_price']}")
        print(f"  Theoretical premium: ₹{result['theoretical_price']:.2f}")
        
    except Exception as e:
        print(f"  ✗ Option calculation failed: {e}")
    
    print(f"\n{'='*80}")
    print(f"DIAGNOSTIC COMPLETE FOR {symbol}")
    print(f"{'='*80}")


def main():
    """Main function."""
    symbol = sys.argv[1] if len(sys.argv) > 1 else "RELIANCE"
    
    print(f"Running diagnostic tests for symbol: {symbol}")
    print(f"Python path: {sys.executable}")
    print(f"Current date: {date.today()}")
    
    try:
        test_symbol_price_fetching(symbol)
    except Exception as e:
        print(f"FATAL ERROR: {e}")
        import traceback
        traceback.print_exc()


if __name__ == "__main__":
    main()