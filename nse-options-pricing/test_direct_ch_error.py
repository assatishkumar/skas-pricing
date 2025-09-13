#!/usr/bin/env python3
"""
Direct test of stock_df function to trigger CH_* error and test our handling.
"""

import logging
from datetime import date
from jugaad_data.nse import stock_df

# Set up logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def test_raw_jugaad_data():
    """Test raw jugaad_data to see CH_* error directly."""
    
    print("Testing raw jugaad_data.stock_df() for CH_* errors...")
    print("=" * 60)
    
    # Test cases that should trigger CH_* errors
    test_cases = [
        {
            'symbol': 'LICI',
            'date': date(2025, 9, 3),
            'description': 'LICI on Sept 3rd - no trading data'
        },
        {
            'symbol': 'RELIANCE',
            'date': date(2025, 9, 4),
            'description': 'RELIANCE on today - future date issue'
        }
    ]
    
    for i, test_case in enumerate(test_cases, 1):
        print(f"\nTEST {i}: {test_case['description']}")
        print(f"Symbol: {test_case['symbol']}, Date: {test_case['date']}")
        
        try:
            result = stock_df(
                symbol=test_case['symbol'],
                from_date=test_case['date'],
                to_date=test_case['date']
            )
            
            print(f"✓ SUCCESS: Got DataFrame with {len(result)} rows")
            print(f"  Columns: {list(result.columns)}")
            
        except Exception as e:
            error_str = str(e)
            print(f"✗ ERROR: {e}")
            if 'CH_' in error_str:
                print("  → This is the CH_* column error we're handling!")
            else:
                print("  → This is a different type of error")

if __name__ == "__main__":
    test_raw_jugaad_data()