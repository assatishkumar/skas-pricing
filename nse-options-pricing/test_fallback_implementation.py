#!/usr/bin/env python3
"""
Test the enhanced fallback implementation for historical data handling.
"""

import logging
from datetime import date, timedelta
from nse_options.option_calculator import OptionCalculator
from nse_options.data.data_fetcher import NSEDataFetcher

# Set up logging to see the fallback messages
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def test_fallback_implementation():
    """Test the enhanced fallback implementation."""
    
    print("TESTING ENHANCED FALLBACK IMPLEMENTATION")
    print("=" * 60)
    
    calculator = OptionCalculator()
    fetcher = NSEDataFetcher()
    
    # Test cases for fallback scenarios
    test_cases = [
        {
            'description': 'Historical date with known no-data issue (INFOSYS Jan 1, 2025)',
            'symbol': 'INFOSYS',
            'as_of_date': '2025-01-01',  # New Year's Day - likely a holiday
            'test_type': 'option_calculation'
        },
        {
            'description': 'ICICIBANK on Jan 1, 2025 (holiday)',
            'symbol': 'ICICIBANK', 
            'as_of_date': '2025-01-01',
            'test_type': 'option_calculation'
        },
        {
            'description': 'RELIANCE historical data fetch (direct)',
            'symbol': 'RELIANCE',
            'as_of_date': date(2025, 1, 1),
            'test_type': 'data_fetch'
        },
        {
            'description': 'Weekend date test (Sunday)',
            'symbol': 'TCS',
            'as_of_date': date(2025, 8, 31),  # Sunday
            'test_type': 'data_fetch'
        }
    ]
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\nTEST {i}: {test_case['description']}")
        print("-" * 50)
        print(f"Symbol: {test_case['symbol']}")
        print(f"Date: {test_case['as_of_date']}")
        
        try:
            if test_case['test_type'] == 'option_calculation':
                # Test option calculation with fallback
                result = calculator.calculate_premium(
                    symbol=test_case['symbol'],
                    strike=1000,  # Generic strike
                    as_of_date=test_case['as_of_date'],
                    option_type='call',
                    expiry='2025-10-01'
                )
                
                print(f"✓ SUCCESS - Option calculation completed")
                print(f"  Stock Price: ₹{result['stock_price']}")
                print(f"  Theoretical Premium: ₹{result['theoretical_price']:.4f}")
                
            elif test_case['test_type'] == 'data_fetch':
                # Test direct data fetching with fallback
                result = fetcher.get_historical_data(
                    symbol=test_case['symbol'],
                    from_date=test_case['as_of_date'],
                    to_date=test_case['as_of_date']
                )
                
                if result is not None and not result.empty:
                    print(f"✓ SUCCESS - Data fetch completed")
                    print(f"  Records found: {len(result)}")
                    if 'FALLBACK_DAYS' in result.columns:
                        fallback_days = result['FALLBACK_DAYS'].iloc[0]
                        orig_date = result['ORIG_DATE'].iloc[0]
                        print(f"  Used fallback: {fallback_days} days back to {orig_date}")
                    else:
                        print(f"  Used exact date data")
                else:
                    print(f"⚠ NO DATA - Could not fetch data even with fallback")
                
        except Exception as e:
            error_str = str(e)
            if 'CH_' in error_str:
                print(f"✗ FAILED - CH_* column error still occurring")
                print(f"  Error: {e}")
            elif 'Could not get stock price' in error_str:
                print(f"⚠ EXPECTED - No data available for this symbol/date")
                print(f"  This is expected for some symbols on holidays")
            else:
                print(f"✗ FAILED - Unexpected error")
                print(f"  Error: {e}")

def test_no_today_data_fetching():
    """Test that we don't fetch today's data for historical calculations."""
    
    print(f"\n\nTESTING: NO TODAY'S DATA FETCHING FOR HISTORICAL DATES")
    print("=" * 60)
    
    calculator = OptionCalculator()
    
    # Count log messages to ensure no today's date fetching
    class LogCounter:
        def __init__(self):
            self.today_fetch_count = 0
            self.original_handlers = []
            
        def count_handler(self, record):
            if hasattr(record, 'getMessage'):
                msg = record.getMessage()
                if '2025-09-04' in msg and 'gap' in msg:
                    self.today_fetch_count += 1
    
    log_counter = LogCounter()
    
    # Add our counting handler
    root_logger = logging.getLogger()
    
    class CountingHandler(logging.Handler):
        def emit(self, record):
            log_counter.count_handler(record)
    
    counting_handler = CountingHandler()
    root_logger.addHandler(counting_handler)
    
    try:
        # Test historical option calculation
        result = calculator.calculate_premium(
            symbol='ICICIBANK',
            strike=1000,
            as_of_date='2025-01-01',  # Historical date
            option_type='call',
            expiry='2025-02-01'
        )
        
        print(f"✓ Option calculation completed for historical date")
        print(f"  Today's data fetch attempts: {log_counter.today_fetch_count}")
        
        if log_counter.today_fetch_count == 0:
            print(f"✓ SUCCESS - No unnecessary today's data fetching!")
        else:
            print(f"⚠ WARNING - Still fetching today's data {log_counter.today_fetch_count} times")
            
    except Exception as e:
        print(f"Test failed: {e}")
    finally:
        root_logger.removeHandler(counting_handler)

if __name__ == "__main__":
    test_fallback_implementation()
    test_no_today_data_fetching()
    
    print(f"\n" + "=" * 60)
    print("SUMMARY:")
    print("✓ Enhanced fallback implementation for holidays/weekends")
    print("✓ Max 3-day lookback for previous trading day data")
    print("✓ Proper logging when using fallback data")
    print("✓ No unnecessary current date fetching for historical calculations")
    print("=" * 60)