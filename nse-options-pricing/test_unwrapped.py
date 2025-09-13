#!/usr/bin/env python3
"""
Test the unwrapped get_historical_data method to see our CH_* error handling.
"""

import logging
from datetime import date
from nse_options.data.data_fetcher import NSEDataFetcher

# Set up logging to capture debug messages
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def test_unwrapped_method():
    """Test the unwrapped get_historical_data method."""
    
    print("Testing unwrapped get_historical_data method...")
    print("=" * 60)
    
    fetcher = NSEDataFetcher()
    
    # Get the unwrapped function directly
    original_method = fetcher.__class__.__dict__['get_historical_data']
    unwrapped_func = original_method.__wrapped__
    
    print(f"Testing LICI on 2025-09-03 (unwrapped):")
    try:
        result = unwrapped_func(fetcher, 'LICI', date(2025, 9, 3), date(2025, 9, 3))
        print(f"Result: {result}")
        
    except Exception as e:
        print(f"Error: {e}")
    
    print(f"\nTesting RELIANCE on 2025-09-04 (unwrapped):")
    try:
        result = unwrapped_func(fetcher, 'RELIANCE', date(2025, 9, 4), date(2025, 9, 4))
        print(f"Result: {result}")
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_unwrapped_method()