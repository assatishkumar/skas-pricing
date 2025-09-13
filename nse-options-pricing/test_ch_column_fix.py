#!/usr/bin/env python3
"""
Test script to verify CH_* column error fix for symbols with no trading data.
"""

import logging
from datetime import date
from nse_options.data.data_fetcher import NSEDataFetcher

# Set up logging to see debug messages
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def test_ch_column_error_fix():
    """Test that CH_* column errors are properly handled."""
    
    fetcher = NSEDataFetcher()
    
    # Test symbols that were causing CH_* errors in the logs
    test_cases = [
        {
            'symbol': 'LICI',
            'from_date': date(2025, 9, 3),
            'to_date': date(2025, 9, 3),
            'description': 'LICI on Sept 3rd (known to have no trading data)'
        },
        {
            'symbol': 'INFOSYS',  
            'from_date': date(2025, 9, 3),
            'to_date': date(2025, 9, 3),
            'description': 'INFOSYS on Sept 3rd (known to have no trading data)'
        },
        {
            'symbol': 'RELIANCE',
            'from_date': date(2025, 9, 4),  # Today - should be capped
            'to_date': date(2025, 9, 4),
            'description': 'RELIANCE on today (should be handled cleanly)'
        }
    ]
    
    print("Testing CH_* column error fix...")
    print("=" * 80)
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\nTEST {i}: {test_case['description']}")
        print(f"Symbol: {test_case['symbol']}")
        print(f"Date range: {test_case['from_date']} to {test_case['to_date']}")
        
        try:
            result = fetcher.get_historical_data(
                symbol=test_case['symbol'],
                from_date=test_case['from_date'],
                to_date=test_case['to_date']
            )
            
            if result is None:
                print(f"✓ SUCCESS: Returned None as expected (no CH_* column error)")
            else:
                print(f"✓ SUCCESS: Returned DataFrame with {len(result)} rows")
                print(f"  Columns: {list(result.columns)}")
                
        except Exception as e:
            error_str = str(e)
            if 'CH_' in error_str:
                print(f"✗ FAILED: CH_* column error still occurring: {e}")
            else:
                print(f"✗ FAILED: Different error: {e}")

if __name__ == "__main__":
    test_ch_column_error_fix()