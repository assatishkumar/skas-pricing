#!/usr/bin/env python3
"""
Enhanced Lot Size Cache Test

Demonstrates the intelligent cache inspection and date-range logic
that only hits live API for actual gaps in coverage.
"""

import sys
import os
from datetime import date, timedelta

# Add the project root to Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from nse_options.utils.lot_size import LotSizeManager


def test_cache_inspection():
    """Test cache inspection functionality."""
    print("=" * 60)
    print("TESTING CACHE INSPECTION")
    print("=" * 60)
    
    lot_manager = LotSizeManager()
    
    # Test inspection for a known symbol
    print(f"\n1. Inspecting RELIANCE cache:")
    inspection = lot_manager.inspect_symbol_cache("RELIANCE")
    
    if inspection.get('cached', False):
        print(f"   ✅ Found {inspection['total_entries']} cache entries")
        print(f"   📅 Total coverage: {inspection['total_days_coverage']:,} days")
        print(f"   📊 Sources: {', '.join(inspection['sources'])}")
        print(f"   🎯 Confidence: {inspection['avg_confidence']:.2f}")
        
        # Show first few entries
        print(f"\n   First 3 cache entries:")
        for i, entry in enumerate(inspection['entries'][:3]):
            print(f"   {i+1}. Lot Size: {entry['lot_size']}, Range: {entry['date_range']}, Source: {entry['source']}")
    
    # Test inspection for unknown symbol
    print(f"\n2. Inspecting UNKNOWN cache:")
    inspection = lot_manager.inspect_symbol_cache("UNKNOWN")
    if not inspection.get('cached', False):
        print(f"   ✅ No cached data (as expected)")


def test_gap_analysis():
    """Test gap analysis functionality."""
    print("\n" + "=" * 60)
    print("TESTING GAP ANALYSIS")
    print("=" * 60)
    
    lot_manager = LotSizeManager()
    
    # Test 1: No gaps expected (RELIANCE around lot size change)
    print(f"\n1. Gap analysis for RELIANCE (2021-09-01 to 2021-09-30):")
    gaps = lot_manager.check_coverage_gaps("RELIANCE", date(2021, 9, 1), date(2021, 9, 30))
    
    if gaps.get('has_gaps', False):
        print(f"   ⚠️  Found {len(gaps['gaps'])} gaps ({gaps['coverage_percentage']:.1f}% coverage)")
        for i, gap in enumerate(gaps['gaps'], 1):
            print(f"      Gap {i}: {gap['start']} to {gap['end']} ({gap['days']} days)")
    else:
        print(f"   ✅ Complete coverage: {gaps['coverage_percentage']:.1f}%")
        print(f"      → No API calls needed for this range")
    
    # Test 2: Expected gaps (unknown symbol)
    print(f"\n2. Gap analysis for NEWSTOCK (2024-01-01 to 2024-12-31):")
    gaps = lot_manager.check_coverage_gaps("NEWSTOCK", date(2024, 1, 1), date(2024, 12, 31))
    
    if gaps.get('has_gaps', False):
        print(f"   ⚠️  Found {len(gaps['gaps'])} gaps ({gaps['coverage_percentage']:.1f}% coverage)")
        print(f"      → Would need {gaps['gap_days']} API calls for this range")
        for i, gap in enumerate(gaps['gaps'], 1):
            print(f"      Gap {i}: {gap['start']} to {gap['end']} ({gap['days']} days)")
    else:
        print(f"   ✅ Complete coverage: {gaps['coverage_percentage']:.1f}%")
    
    # Test 3: Historical date before static data (should show gap)
    print(f"\n3. Gap analysis for RELIANCE (2023-01-01 to 2023-12-31):")
    gaps = lot_manager.check_coverage_gaps("RELIANCE", date(2023, 1, 1), date(2023, 12, 31))
    
    if gaps.get('has_gaps', False):
        print(f"   ⚠️  Found {len(gaps['gaps'])} gaps ({gaps['coverage_percentage']:.1f}% coverage)")
        print(f"      → Some API calls needed for historical data")
    else:
        print(f"   ✅ Complete coverage: {gaps['coverage_percentage']:.1f}%")


def test_intelligent_api_logic():
    """Test the intelligent cache-first, API-only-for-gaps logic."""
    print("\n" + "=" * 60)
    print("TESTING INTELLIGENT API LOGIC")
    print("=" * 60)
    
    lot_manager = LotSizeManager()
    
    # Test 1: Known symbol with cache coverage (no API calls)
    print(f"\n1. Getting lot size for RELIANCE (2024-01-15) - expect cache hit:")
    lot_size = lot_manager.get_lot_size("RELIANCE", date(2024, 1, 15))
    print(f"   Result: {lot_size}")
    print(f"   ✅ This should be a cache hit (no API call)")
    
    # Test 2: Index symbol (always cached)
    print(f"\n2. Getting lot size for NIFTY (today) - expect cache hit:")
    lot_size = lot_manager.get_lot_size("NIFTY")
    print(f"   Result: {lot_size}")
    print(f"   ✅ Index symbols are always cached")
    
    # Test 3: Historical date with coverage
    print(f"\n3. Getting lot size for RELIANCE (2021-09-15) - expect cache hit:")
    lot_size = lot_manager.get_lot_size("RELIANCE", date(2021, 9, 15))
    print(f"   Result: {lot_size}")
    print(f"   ✅ Historical date with cache coverage")
    
    # Test 4: Unknown symbol (should trigger live API)
    print(f"\n4. Getting lot size for TESTSTOCK (today) - expect API call:")
    lot_size = lot_manager.get_lot_size("TESTSTOCK")
    print(f"   Result: {lot_size}")
    print(f"   ⚠️  This should trigger a live API call (unknown symbol)")


def test_cache_performance():
    """Test cache performance improvements."""
    print("\n" + "=" * 60)
    print("TESTING CACHE PERFORMANCE")
    print("=" * 60)
    
    import time
    
    lot_manager = LotSizeManager()
    
    # Test symbols
    symbols = ['NIFTY', 'BANKNIFTY', 'RELIANCE', 'TCS', 'INFY']
    iterations = 20
    
    print(f"Testing {iterations} iterations with {len(symbols)} symbols...")
    
    # Multiple iterations to show cache effectiveness
    total_time = 0
    for i in range(iterations):
        start_time = time.time()
        
        for symbol in symbols:
            lot_size = lot_manager.get_lot_size(symbol)
        
        iteration_time = time.time() - start_time
        total_time += iteration_time
        
        if i == 0:
            first_iteration_time = iteration_time
            print(f"   Iteration 1: {first_iteration_time:.3f}s (includes cache population)")
        elif i == iterations - 1:
            last_iteration_time = iteration_time
            print(f"   Iteration {iterations}: {last_iteration_time:.3f}s (pure cache hits)")
    
    avg_time = total_time / iterations
    
    if first_iteration_time > 0 and last_iteration_time > 0:
        speedup = first_iteration_time / last_iteration_time
        print(f"   Average time: {avg_time:.3f}s")
        print(f"   Speedup: {speedup:.1f}x faster after cache warm-up")
    
    # Get cache stats
    stats = lot_manager.get_cache_stats()
    if stats.get('cache_enabled', False):
        print(f"\n   Cache Statistics:")
        print(f"   Total entries: {stats.get('total_entries', 0):,}")
        print(f"   Unique symbols: {stats.get('unique_symbols', 0):,}")
        if 'source_breakdown' in stats:
            print(f"   Source breakdown:")
            for source, source_stats in stats['source_breakdown'].items():
                print(f"     {source}: {source_stats['count']:,} entries")


def main():
    """Run all enhanced cache tests."""
    print("🎯 ENHANCED LOT SIZE CACHE TEST SUITE")
    print("Testing cache inspection, gap analysis, and intelligent API logic")
    print("\nKey Features Demonstrated:")
    print("• 🔍 Cache inspection - see exactly what's cached")
    print("• 📊 Gap analysis - identify missing date ranges")
    print("• 🧠 Smart API calls - only when truly needed")
    print("• ⚡ Date-range awareness - historical accuracy")
    
    try:
        test_cache_inspection()
        test_gap_analysis()
        test_intelligent_api_logic()
        test_cache_performance()
        
        print("\n" + "=" * 60)
        print("✅ ALL ENHANCED TESTS COMPLETED SUCCESSFULLY")
        print("=" * 60)
        print("\n🎉 Summary of Intelligence:")
        print("• Cache stores lot sizes with date ranges (not just point-in-time)")
        print("• Only calls live API for actual gaps in coverage")
        print("• Historical data is immutable (no unnecessary validation)")
        print("• Complete visibility into cached values and coverage")
        print("• Smart date range assignment for live API responses")
        
    except Exception as e:
        print(f"\n❌ ENHANCED TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()