#!/usr/bin/env python3
"""
Test the get_historical_data method directly without cache decorator.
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

def test_direct_method():
    """Test get_historical_data directly without cache."""
    
    print("Testing get_historical_data method directly...")
    print("=" * 60)
    
    fetcher = NSEDataFetcher()
    
    # Get the original method without the decorator
    original_method = fetcher.__class__.__dict__['get_historical_data']
    
    # Remove the @cache_historical_data decorator temporarily by calling the original function
    # The original function is stored as __wrapped__ attribute when decorated
    if hasattr(original_method, '__wrapped__'):
        original_func = original_method.__wrapped__
    else:
        # If no __wrapped__, we need to call it directly
        original_func = None
    
    print(f"Original method: {original_method}")
    print(f"Has __wrapped__: {hasattr(original_method, '__wrapped__')}")
    
    # Test the CH_* error case
    print(f"\nTesting LICI on 2025-09-03 directly:")
    try:
        if original_func:
            result = original_func(fetcher, 'LICI', date(2025, 9, 3), date(2025, 9, 3))
        else:
            # Call through the regular method - the decorator will call our fixed version
            result = fetcher.get_historical_data('LICI', date(2025, 9, 3), date(2025, 9, 3))
        
        print(f"Result: {result}")
        
    except Exception as e:
        print(f"Error: {e}")

if __name__ == "__main__":
    test_direct_method()