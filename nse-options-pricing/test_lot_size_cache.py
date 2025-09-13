#!/usr/bin/env python3
"""
Test script to demonstrate intelligent lot size caching.

This script shows how the new caching system reduces API calls
by intelligently caching lot sizes with date-range awareness.
"""

import time
import sys
import os
from datetime import date, timedelta
from typing import List, Dict, Any

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from nse_options.utils.lot_size import LotSizeManager


def test_basic_caching():
    """Test basic lot size caching functionality."""
    print("=" * 60)
    print("TESTING BASIC LOT SIZE CACHING")
    print("=" * 60)
    
    # Initialize lot size manager
    lot_manager = LotSizeManager()
    
    # Test symbols
    test_symbols = ['NIFTY', 'BANKNIFTY', 'RELIANCE', 'TCS', 'INFY']
    test_date = date.today()
    
    print(f"Testing symbols: {', '.join(test_symbols)}")
    print(f"Test date: {test_date}")
    
    # First round - cache miss (should populate cache)
    print(f"\nFirst round (expect cache misses):")
    start_time = time.time()
    
    for symbol in test_symbols:
        lot_size = lot_manager.get_lot_size(symbol, test_date)
        print(f"  {symbol}: {lot_size}")
    
    first_round_time = time.time() - start_time
    print(f"First round time: {first_round_time:.3f} seconds")
    
    # Second round - cache hit (should be much faster)
    print(f"\nSecond round (expect cache hits):")
    start_time = time.time()
    
    for symbol in test_symbols:
        lot_size = lot_manager.get_lot_size(symbol, test_date)
        print(f"  {symbol}: {lot_size}")
    
    second_round_time = time.time() - start_time
    print(f"Second round time: {second_round_time:.3f} seconds")
    
    # Calculate speedup
    if second_round_time > 0:
        speedup = first_round_time / second_round_time
        print(f"\nSpeedup: {speedup:.1f}x faster with cache")
    
    # Show cache stats
    print(f"\nCache statistics:")
    stats = lot_manager.get_cache_stats()
    for key, value in stats.items():
        if key == 'cache_hit_ratio':
            print(f"  {key}: {value:.1%}")
        elif isinstance(value, dict):
            print(f"  {key}:")
            for sub_key, sub_value in value.items():
                print(f"    {sub_key}: {sub_value}")
        else:
            print(f"  {key}: {value}")


def test_historical_caching():
    """Test lot size caching with historical dates."""
    print("\n" + "=" * 60)
    print("TESTING HISTORICAL LOT SIZE CACHING")
    print("=" * 60)
    
    lot_manager = LotSizeManager()
    
    # Test with historical dates
    test_dates = [
        date.today() - timedelta(days=30),
        date.today() - timedelta(days=60),
        date.today() - timedelta(days=90),
        date.today()
    ]
    
    symbol = 'ITC'  # Has historical lot size changes
    
    print(f"Testing {symbol} with historical dates:")
    
    for test_date in test_dates:
        lot_size = lot_manager.get_lot_size(symbol, test_date)
        print(f"  {test_date}: {lot_size}")
    
    # Test cache hits by repeating
    print(f"\nRepeating calls (should be cache hits):")
    start_time = time.time()
    
    for test_date in test_dates:
        lot_size = lot_manager.get_lot_size(symbol, test_date)
        print(f"  {test_date}: {lot_size}")
    
    cached_time = time.time() - start_time
    print(f"Cached lookups time: {cached_time:.3f} seconds")


def test_batch_operations():
    """Test batch lot size operations."""
    print("\n" + "=" * 60)
    print("TESTING BATCH LOT SIZE OPERATIONS")
    print("=" * 60)
    
    lot_manager = LotSizeManager()
    
    # Test batch get
    symbols = ['NIFTY', 'BANKNIFTY', 'RELIANCE', 'TCS', 'INFY', 'HDFCBANK', 'ICICIBANK']
    test_date = date.today()
    
    print(f"Batch getting lot sizes for {len(symbols)} symbols:")
    start_time = time.time()
    
    results = lot_manager.batch_get_lot_sizes(symbols, test_date)
    
    batch_time = time.time() - start_time
    
    for symbol, lot_size in results.items():
        print(f"  {symbol}: {lot_size}")
    
    print(f"\nBatch operation time: {batch_time:.3f} seconds")
    print(f"Average per symbol: {batch_time / len(symbols) * 1000:.2f} ms")


def test_cache_warming():
    """Test cache warming functionality."""
    print("\n" + "=" * 60)
    print("TESTING CACHE WARMING")
    print("=" * 60)
    
    lot_manager = LotSizeManager()
    
    # Clear cache first
    print("Clearing cache...")
    lot_manager.clear_cache()
    
    # Warm cache
    symbols = ['NIFTY', 'BANKNIFTY', 'RELIANCE', 'TCS', 'INFY']
    print(f"Warming cache for symbols: {', '.join(symbols)}")
    
    warm_results = lot_manager.warm_cache(symbols, days_back=7)
    
    print("Warming results:")
    for key, value in warm_results.items():
        print(f"  {key}: {value}")
    
    # Test performance after warming
    print(f"\nTesting performance after warming:")
    test_date = date.today() - timedelta(days=3)
    
    start_time = time.time()
    for symbol in symbols:
        lot_size = lot_manager.get_lot_size(symbol, test_date)
        print(f"  {symbol}: {lot_size}")
    
    warmed_time = time.time() - start_time
    print(f"Post-warming lookup time: {warmed_time:.3f} seconds")


def test_unknown_symbol_estimation():
    """Test lot size estimation for unknown symbols."""
    print("\n" + "=" * 60)
    print("TESTING UNKNOWN SYMBOL ESTIMATION & CACHING")
    print("=" * 60)
    
    lot_manager = LotSizeManager()
    
    # Test with an unknown symbol (this might trigger price-based estimation)
    unknown_symbol = 'TESTSTOCK'
    test_date = date.today()
    
    print(f"Testing unknown symbol: {unknown_symbol}")
    
    # First call - might trigger estimation
    start_time = time.time()
    lot_size1 = lot_manager.get_lot_size(unknown_symbol, test_date)
    first_time = time.time() - start_time
    
    print(f"First call result: {lot_size1} (time: {first_time:.3f}s)")
    
    # Second call - should be cached if estimated
    start_time = time.time()
    lot_size2 = lot_manager.get_lot_size(unknown_symbol, test_date)
    second_time = time.time() - start_time
    
    print(f"Second call result: {lot_size2} (time: {second_time:.3f}s)")
    
    if first_time > 0 and second_time > 0:
        speedup = first_time / second_time
        print(f"Speedup: {speedup:.1f}x")


def test_api_call_tracking():
    """Test and demonstrate API call reduction."""
    print("\n" + "=" * 60)
    print("TESTING API CALL REDUCTION")
    print("=" * 60)
    
    lot_manager = LotSizeManager()
    
    # Clear cache to start fresh
    lot_manager.clear_cache()
    
    # Get initial stats
    initial_stats = lot_manager.get_cache_stats()
    initial_hits = initial_stats.get('session_hits', 0)
    initial_misses = initial_stats.get('session_misses', 0)
    
    print(f"Initial cache stats:")
    print(f"  Hits: {initial_hits}")
    print(f"  Misses: {initial_misses}")
    
    # Perform multiple lookups
    symbols = ['NIFTY', 'BANKNIFTY', 'RELIANCE']
    iterations = 5
    
    print(f"\nPerforming {iterations} iterations of lookups for {len(symbols)} symbols:")
    
    for i in range(iterations):
        print(f"  Iteration {i + 1}:")
        for symbol in symbols:
            lot_size = lot_manager.get_lot_size(symbol)
            print(f"    {symbol}: {lot_size}")
    
    # Get final stats
    final_stats = lot_manager.get_cache_stats()
    final_hits = final_stats.get('session_hits', 0)
    final_misses = final_stats.get('session_misses', 0)
    
    hits_gained = final_hits - initial_hits
    misses_gained = final_misses - initial_misses
    
    print(f"\nFinal cache stats:")
    print(f"  Hits: {final_hits} (+{hits_gained})")
    print(f"  Misses: {final_misses} (+{misses_gained})")
    print(f"  API calls saved: {hits_gained}")
    
    if hits_gained + misses_gained > 0:
        hit_ratio = hits_gained / (hits_gained + misses_gained)
        print(f"  Hit ratio for this test: {hit_ratio:.1%}")


def main():
    """Run all tests."""
    print("🚀 INTELLIGENT LOT SIZE CACHING TEST SUITE")
    print("This demonstrates massive API call reduction through smart caching")
    
    try:
        # Run all tests
        test_basic_caching()
        test_historical_caching()
        test_batch_operations()
        test_cache_warming()
        test_unknown_symbol_estimation()
        test_api_call_tracking()
        
        print("\n" + "=" * 60)
        print("✅ ALL TESTS COMPLETED SUCCESSFULLY")
        print("=" * 60)
        print("\nKey Benefits Demonstrated:")
        print("• Massive reduction in API calls through intelligent caching")
        print("• Date-range aware lot size storage with validity periods")
        print("• Automatic cache population with static and historical data")
        print("• Fast lookups for commonly used symbols")
        print("• Estimation caching for unknown symbols")
        print("• Batch operations for improved efficiency")
        
    except Exception as e:
        print(f"\n❌ TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()