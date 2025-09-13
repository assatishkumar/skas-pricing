#!/usr/bin/env python3
"""
Test that our wrapper properly handles CH_* errors and logs the expected message.
"""

import logging
from datetime import date
from nse_options.data.data_fetcher import NSEDataFetcher

# Set up logging to capture debug messages
class DebugCapture:
    def __init__(self):
        self.debug_messages = []
        
    def capture_debug(self, record):
        if record.levelname == 'DEBUG':
            self.debug_messages.append(record.getMessage())

# Set up logging
logging.basicConfig(
    level=logging.DEBUG,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

logger = logging.getLogger(__name__)

def test_wrapper_ch_error_handling():
    """Test that our wrapper properly handles CH_* errors."""
    
    print("Testing NSEDataFetcher wrapper handling of CH_* errors...")
    print("=" * 70)
    
    # Create a debug capture handler
    debug_capture = DebugCapture()
    
    # Get the data fetcher logger and add our handler
    fetcher_logger = logging.getLogger('nse_options.data.data_fetcher')
    
    class DebugHandler(logging.Handler):
        def emit(self, record):
            debug_capture.capture_debug(record)
    
    debug_handler = DebugHandler()
    debug_handler.setLevel(logging.DEBUG)
    fetcher_logger.addHandler(debug_handler)
    
    fetcher = NSEDataFetcher()
    
    # Test with LICI on Sept 3rd - should trigger CH_* error in raw call
    print("\nTesting LICI on 2025-09-03 (known CH_* error case):")
    print("-" * 50)
    
    result = fetcher.get_historical_data(
        symbol='LICI',
        from_date=date(2025, 9, 3),
        to_date=date(2025, 9, 3)
    )
    
    print(f"Result: {result}")
    
    # Check debug messages
    print(f"\nCaptured debug messages:")
    for msg in debug_capture.debug_messages:
        if 'LICI' in msg:
            print(f"  {msg}")
    
    # Look for our specific message
    expected_message_found = any(
        'No trading data available for' in msg and 'LICI' in msg and 'Returning None' in msg
        for msg in debug_capture.debug_messages
    )
    
    print(f"\nExpected debug message found: {expected_message_found}")
    
    if result is None and expected_message_found:
        print("✓ SUCCESS: CH_* error properly handled with correct debug message")
    elif result is None:
        print("✓ PARTIAL: CH_* error handled but debug message may be different")
    else:
        print("✗ UNEXPECTED: Got a result when None was expected")

if __name__ == "__main__":
    test_wrapper_ch_error_handling()