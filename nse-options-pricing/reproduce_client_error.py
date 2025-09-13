#!/usr/bin/env python3
"""
Script to reproduce the client's "Stock price must be positive" error.

This script attempts to reproduce the exact conditions that might cause the error.
"""

import logging
import sys
from datetime import date, timedelta
from nse_options.option_calculator import OptionCalculator

# Set up logging to match client's format
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def test_reliance_pricing():
    """Test RELIANCE option pricing under various conditions."""
    
    calculator = OptionCalculator()
    
    # Test scenarios that might trigger the error
    test_scenarios = [
        {
            'name': 'Current date, ATM call',
            'symbol': 'RELIANCE',
            'strike': 1372,
            'as_of_date': date.today().strftime('%Y-%m-%d'),
            'option_type': 'call',
            'expiry': (date.today() + timedelta(days=30)).strftime('%Y-%m-%d')
        },
        {
            'name': 'Future date, OTM call',
            'symbol': 'RELIANCE',
            'strike': 1400,
            'as_of_date': (date.today() + timedelta(days=5)).strftime('%Y-%m-%d'),
            'option_type': 'call',
            'expiry': (date.today() + timedelta(days=30)).strftime('%Y-%m-%d')
        },
        {
            'name': 'Historical date, ITM put',
            'symbol': 'RELIANCE',
            'strike': 1400,
            'as_of_date': (date.today() - timedelta(days=3)).strftime('%Y-%m-%d'),
            'option_type': 'put',
            'expiry': (date.today() + timedelta(days=25)).strftime('%Y-%m-%d')
        },
        {
            'name': 'Weekend target date',
            'symbol': 'RELIANCE',
            'strike': 1372,
            'as_of_date': '2025-08-31',  # Sunday
            'option_type': 'call',
            'expiry': '2025-09-30'
        },
        {
            'name': 'Very short expiry',
            'symbol': 'RELIANCE',
            'strike': 1372,
            'as_of_date': date.today().strftime('%Y-%m-%d'),
            'option_type': 'call',
            'expiry': (date.today() + timedelta(days=1)).strftime('%Y-%m-%d')
        }
    ]
    
    for i, scenario in enumerate(test_scenarios, 1):
        print(f"\n{'='*80}")
        print(f"TEST {i}: {scenario['name']}")
        print(f"{'='*80}")
        print(f"Symbol: {scenario['symbol']}")
        print(f"Strike: ₹{scenario['strike']}")
        print(f"Target Date: {scenario['as_of_date']}")
        print(f"Option Type: {scenario['option_type']}")
        print(f"Expiry: {scenario['expiry']}")
        
        try:
            logger.info(f"Starting option calculation for {scenario['name']}")
            
            result = calculator.calculate_premium(
                symbol=scenario['symbol'],
                strike=scenario['strike'],
                as_of_date=scenario['as_of_date'],
                option_type=scenario['option_type'],
                expiry=scenario['expiry']
            )
            
            print(f"✓ SUCCESS")
            print(f"  Stock Price: ₹{result['stock_price']}")
            print(f"  Theoretical Premium: ₹{result['theoretical_price']:.4f}")
            print(f"  Volatility: {result['volatility']:.4f}")
            print(f"  Time to Expiry (days): {result['time_to_expiry_days']}")
            
            logger.info(f"Option calculation successful for {scenario['name']}")
            
        except Exception as e:
            print(f"✗ FAILED: {e}")
            logger.error(f"Option calculation failed for {scenario['name']}: {e}")
            
            # Log the full stack trace for debugging
            import traceback
            logger.error(f"Full traceback: {traceback.format_exc()}")

def test_multiple_symbols():
    """Test multiple symbols to see if the issue is symbol-specific."""
    
    calculator = OptionCalculator()
    symbols = ['RELIANCE', 'TCS', 'INFY', 'HDFCBANK', 'SBIN']
    
    print(f"\n{'='*80}")
    print(f"TESTING MULTIPLE SYMBOLS")
    print(f"{'='*80}")
    
    for symbol in symbols:
        try:
            result = calculator.calculate_premium(
                symbol=symbol,
                strike=100,  # Dummy strike, will be ignored if price fetching fails
                as_of_date=date.today().strftime('%Y-%m-%d'),
                option_type='call',
                expiry=(date.today() + timedelta(days=30)).strftime('%Y-%m-%d')
            )
            
            print(f"✓ {symbol}: ₹{result['stock_price']}")
            
        except Exception as e:
            print(f"✗ {symbol}: {e}")

def test_rapid_requests():
    """Test rapid successive requests to see if there are rate limiting issues."""
    
    calculator = OptionCalculator()
    
    print(f"\n{'='*80}")
    print(f"TESTING RAPID REQUESTS")
    print(f"{'='*80}")
    
    for i in range(5):
        try:
            print(f"Request {i+1}/5...")
            result = calculator.calculate_premium(
                symbol='RELIANCE',
                strike=1372,
                as_of_date=date.today().strftime('%Y-%m-%d'),
                option_type='call',
                expiry=(date.today() + timedelta(days=30)).strftime('%Y-%m-%d')
            )
            
            print(f"  ✓ Stock Price: ₹{result['stock_price']}")
            
        except Exception as e:
            print(f"  ✗ Failed: {e}")

def main():
    """Main function."""
    print("Attempting to reproduce client's 'Stock price must be positive' error...")
    print(f"Current date: {date.today()}")
    print(f"Python executable: {sys.executable}")
    
    try:
        # Test basic RELIANCE pricing
        test_reliance_pricing()
        
        # Test multiple symbols
        test_multiple_symbols()
        
        # Test rapid requests
        test_rapid_requests()
        
        print(f"\n{'='*80}")
        print("ERROR REPRODUCTION ATTEMPT COMPLETE")
        print("If no errors occurred above, the issue might be:")
        print("1. Timing-dependent (NSE market hours)")
        print("2. Network/connectivity related")
        print("3. Environment-specific (different Python/package versions)")
        print("4. Rate limiting from NSE")
        print(f"{'='*80}")
        
    except Exception as e:
        logger.error(f"Fatal error during testing: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    main()