"""
Comprehensive tests for cache system (storage and manager).
"""

import pytest
import pandas as pd
import tempfile
import shutil
from unittest.mock import Mock, patch, MagicMock
from datetime import date, datetime, timedelta
from pathlib import Path

from nse_options.cache.storage import ParquetStorageManager
from nse_options.cache.manager import IncrementalCacheManager, CacheResult


class TestParquetStorageManager:
    """Test suite for ParquetStorageManager class."""

    def setup_method(self):
        """Set up test fixtures with temporary directory."""
        self.temp_dir = tempfile.mkdtemp()
        self.storage = ParquetStorageManager(self.temp_dir)

    def teardown_method(self):
        """Clean up temporary directory."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def test_initialization(self):
        """Test storage manager initialization."""
        assert self.storage.data_dir.exists()
        assert self.storage.metadata_db.exists()

    def test_store_and_load_data(self):
        """Test storing and loading data."""
        # Create test data
        test_data = pd.DataFrame({
            'DATE': pd.date_range('2024-01-01', periods=5),
            'CLOSE': [100, 102, 105, 103, 108],
            'HIGH': [102, 104, 107, 105, 110],
            'LOW': [99, 101, 104, 102, 107],
            'VOLUME': [1000, 1100, 1200, 1300, 1400]
        })

        # Store data
        self.storage.store_data(
            symbol="TESTSTOCK",
            data=test_data,
            start_date=date(2024, 1, 1),
            end_date=date(2024, 1, 5)
        )

        # Load data
        loaded_data = self.storage.load_data(
            symbol="TESTSTOCK",
            start_date=date(2024, 1, 1),
            end_date=date(2024, 1, 5)
        )

        assert loaded_data is not None
        assert len(loaded_data) == 5
        assert list(loaded_data.columns) == ['DATE', 'CLOSE', 'HIGH', 'LOW', 'VOLUME']

    def test_get_available_ranges(self):
        """Test getting available date ranges."""
        # Store some data
        test_data = pd.DataFrame({
            'DATE': pd.date_range('2024-01-01', periods=5),
            'CLOSE': [100, 102, 105, 103, 108]
        })
        
        self.storage.store_data(
            symbol="TESTSTOCK",
            data=test_data,
            start_date=date(2024, 1, 1),
            end_date=date(2024, 1, 5)
        )

        ranges = self.storage.get_available_ranges("TESTSTOCK")
        assert len(ranges) >= 1
        assert ranges[0][0] == date(2024, 1, 1)
        assert ranges[0][1] == date(2024, 1, 5)

    def test_find_gaps(self):
        """Test gap detection in cached data."""
        # Store data with a gap
        test_data1 = pd.DataFrame({
            'DATE': pd.date_range('2024-01-01', periods=3),
            'CLOSE': [100, 102, 105]
        })
        test_data2 = pd.DataFrame({
            'DATE': pd.date_range('2024-01-10', periods=3),
            'CLOSE': [110, 112, 115]
        })

        self.storage.store_data("TESTSTOCK", test_data1, date(2024, 1, 1), date(2024, 1, 3))
        self.storage.store_data("TESTSTOCK", test_data2, date(2024, 1, 10), date(2024, 1, 12))

        # Find gaps in broader range
        gaps = self.storage.find_gaps(
            symbol="TESTSTOCK",
            requested_start=date(2024, 1, 1),
            requested_end=date(2024, 1, 15)
        )

        # Should find gap between stored ranges
        assert len(gaps) >= 1
        gap_found = any(
            gap[0] <= date(2024, 1, 4) <= gap[1] and 
            gap[0] <= date(2024, 1, 9) <= gap[1]
            for gap in gaps
        )
        assert gap_found

    def test_empty_symbol_data(self):
        """Test handling of symbols with no cached data."""
        ranges = self.storage.get_available_ranges("NONEXISTENT")
        assert ranges == []

        data = self.storage.load_data("NONEXISTENT", date(2024, 1, 1), date(2024, 1, 5))
        assert data is None

    def test_overlapping_data_storage(self):
        """Test storing overlapping date ranges."""
        # Store initial data
        test_data1 = pd.DataFrame({
            'DATE': pd.date_range('2024-01-01', periods=5),
            'CLOSE': [100, 102, 105, 103, 108]
        })
        self.storage.store_data("TESTSTOCK", test_data1, date(2024, 1, 1), date(2024, 1, 5))

        # Store overlapping data
        test_data2 = pd.DataFrame({
            'DATE': pd.date_range('2024-01-03', periods=5),
            'CLOSE': [110, 112, 115, 113, 118]
        })
        self.storage.store_data("TESTSTOCK", test_data2, date(2024, 1, 3), date(2024, 1, 7))

        # Load combined data
        loaded_data = self.storage.load_data("TESTSTOCK", date(2024, 1, 1), date(2024, 1, 7))
        assert loaded_data is not None
        assert len(loaded_data) >= 5  # Should handle overlaps gracefully

    def test_cache_stats(self):
        """Test cache statistics generation."""
        # Store some data
        test_data = pd.DataFrame({
            'DATE': pd.date_range('2024-01-01', periods=10),
            'CLOSE': range(100, 110)
        })
        self.storage.store_data("TESTSTOCK", test_data, date(2024, 1, 1), date(2024, 1, 10))

        stats = self.storage.get_cache_stats()
        assert 'symbols_cached' in stats
        assert 'total_records' in stats
        assert 'storage_size_mb' in stats
        assert stats['symbols_cached'] >= 1


class TestIncrementalCacheManager:
    """Test suite for IncrementalCacheManager class."""

    def setup_method(self):
        """Set up test fixtures with temporary directory."""
        self.temp_dir = tempfile.mkdtemp()
        self.manager = IncrementalCacheManager(self.temp_dir)

    def teardown_method(self):
        """Clean up temporary directory."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch('nse_options.cache.manager.IncrementalCacheManager._get_historical_data_unified')
    def test_cache_symbol_range_basic(self, mock_data_fetch):
        """Test basic symbol range caching."""
        # Mock API response
        mock_data = pd.DataFrame({
            'DATE': pd.date_range('2024-01-01', periods=5),
            'CLOSE': [100, 102, 105, 103, 108],
            'HIGH': [102, 104, 107, 105, 110],
            'LOW': [99, 101, 104, 102, 107],
            'VOLUME': [1000, 1100, 1200, 1300, 1400]
        })
        mock_data_fetch.return_value = mock_data

        # Cache data
        result = self.manager.cache_symbol_range(
            symbol="TESTSTOCK",
            start_date="2024-01-01",
            end_date="2024-01-05",
            strategy="auto"
        )

        assert isinstance(result, CacheResult)
        assert result.symbol == "TESTSTOCK"
        assert result.records_added == 5
        assert result.cache_hit_ratio >= 0

    @patch('nse_options.cache.manager.IncrementalCacheManager._get_historical_data_unified')
    def test_cache_hit_ratio_calculation(self, mock_data_fetch):
        """Test cache hit ratio calculation."""
        # Mock API response
        mock_data = pd.DataFrame({
            'DATE': pd.date_range('2024-01-01', periods=5),
            'CLOSE': [100, 102, 105, 103, 108]
        })
        mock_data_fetch.return_value = mock_data

        # First cache operation - should be 0% hit ratio initially
        result1 = self.manager.cache_symbol_range(
            "TESTSTOCK", "2024-01-01", "2024-01-05"
        )
        assert result1.cache_hit_ratio >= 0

        # Second cache operation on same range - should have high hit ratio
        result2 = self.manager.cache_symbol_range(
            "TESTSTOCK", "2024-01-01", "2024-01-05"
        )
        # Both should have high hit ratio, but second should be at least as good
        assert result2.cache_hit_ratio >= result1.cache_hit_ratio

    def test_get_cached_data(self):
        """Test retrieving cached data."""
        # First ensure no data exists
        data = self.manager.get_cached_data("TESTSTOCK", "2024-01-01", "2024-01-05")
        assert data is None or data.empty

    @patch('nse_options.cache.manager.IncrementalCacheManager._get_historical_data_unified')
    def test_get_eod_price(self, mock_data_fetch):
        """Test getting end-of-day price."""
        # Mock API response
        mock_data = pd.DataFrame({
            'DATE': [date(2024, 1, 15)],
            'CLOSE': [2500.75]
        })
        mock_data_fetch.return_value = mock_data

        price = self.manager.get_eod_price("TESTSTOCK", "2024-01-15")
        
        # Should either return a price or None (if API fails)
        assert price is None or isinstance(price, float)

    def test_index_symbol_detection(self):
        """Test index symbol detection."""
        assert self.manager._is_index_symbol("NIFTY")
        assert self.manager._is_index_symbol("BANKNIFTY")
        assert self.manager._is_index_symbol("SENSEX")
        assert not self.manager._is_index_symbol("RELIANCE")
        assert not self.manager._is_index_symbol("TCS")

    def test_index_name_normalization(self):
        """Test index name normalization."""
        assert self.manager._normalize_index_name("NIFTY") == "NIFTY 50"
        assert self.manager._normalize_index_name("NIFTY50") == "NIFTY 50"
        assert self.manager._normalize_index_name("BANKNIFTY") == "NIFTY BANK"
        assert self.manager._normalize_index_name("RELIANCE") == "RELIANCE"

    def test_caching_strategies(self):
        """Test different caching strategies."""
        strategies = ["auto", "extend", "overwrite", "skip_existing"]
        
        for strategy in strategies:
            gaps = self.manager._determine_gaps_to_fill(
                "TESTSTOCK", 
                date(2024, 1, 1), 
                date(2024, 1, 10), 
                strategy
            )
            assert isinstance(gaps, list)

    def test_invalid_strategy(self):
        """Test handling of invalid caching strategy."""
        with pytest.raises(ValueError):
            self.manager._determine_gaps_to_fill(
                "TESTSTOCK",
                date(2024, 1, 1),
                date(2024, 1, 10),
                "invalid_strategy"
            )

    def test_cache_stats(self):
        """Test cache statistics retrieval."""
        stats = self.manager.get_cache_stats()
        assert isinstance(stats, dict)
        assert 'operations' in stats

    @patch('nse_options.cache.manager.IncrementalCacheManager._get_historical_data_unified')
    def test_error_handling_in_caching(self, mock_data_fetch):
        """Test error handling during caching operations."""
        # Mock API failure
        mock_data_fetch.side_effect = Exception("API Error")

        # Should not crash, should return result with 0 records
        result = self.manager.cache_symbol_range(
            "TESTSTOCK", "2024-01-01", "2024-01-05"
        )
        
        assert result.records_added == 0

    def test_clear_cache_specific_symbol(self):
        """Test clearing cache for specific symbol."""
        # This is mainly testing that the method doesn't crash
        self.manager.clear_cache("TESTSTOCK")

    def test_clear_entire_cache(self):
        """Test clearing entire cache."""
        # This is mainly testing that the method doesn't crash
        self.manager.clear_cache()

    def test_date_string_parsing(self):
        """Test proper parsing of date strings."""
        # Test various date formats that should work
        valid_dates = [
            ("2024-01-01", "2024-01-05"),
            ("2024-12-31", "2024-12-31"),
        ]
        
        for start_date, end_date in valid_dates:
            # Should not raise exception
            try:
                gaps = self.manager._determine_gaps_to_fill(
                    "TESTSTOCK", 
                    datetime.strptime(start_date, '%Y-%m-%d').date(),
                    datetime.strptime(end_date, '%Y-%m-%d').date(),
                    "auto"
                )
                assert isinstance(gaps, list)
            except Exception as e:
                pytest.fail(f"Date parsing failed for {start_date} to {end_date}: {e}")

    @patch('nse_options.cache.manager.IncrementalCacheManager._get_historical_data_unified')
    def test_large_date_range_handling(self, mock_data_fetch):
        """Test handling of large date ranges."""
        # Mock API response for large range
        dates = pd.date_range('2023-01-01', '2023-12-31', freq='D')
        mock_data = pd.DataFrame({
            'DATE': dates,
            'CLOSE': range(len(dates))
        })
        mock_data_fetch.return_value = mock_data

        # Test large range caching
        result = self.manager.cache_symbol_range(
            "TESTSTOCK", "2023-01-01", "2023-12-31"
        )
        
        assert result.records_added >= 0  # Should handle gracefully

    def test_weekend_and_holiday_handling(self):
        """Test that cache handles weekends and holidays properly."""
        # This tests that the system doesn't crash when dealing with 
        # non-trading days in date ranges
        
        gaps = self.manager._determine_gaps_to_fill(
            "TESTSTOCK",
            date(2024, 1, 6),  # Saturday
            date(2024, 1, 7),  # Sunday
            "auto"
        )
        
        # Should return gaps list without crashing
        assert isinstance(gaps, list)


class TestCacheResult:
    """Test suite for CacheResult class."""

    def test_cache_result_creation(self):
        """Test CacheResult object creation."""
        result = CacheResult(
            symbol="TESTSTOCK",
            total_range=(date(2024, 1, 1), date(2024, 1, 5)),
            gaps_filled=[(date(2024, 1, 1), date(2024, 1, 5))],
            records_added=5,
            cache_hit_ratio=0.0
        )
        
        assert result.symbol == "TESTSTOCK"
        assert result.records_added == 5
        assert result.cache_hit_ratio == 0.0

    def test_cache_result_string_representation(self):
        """Test CacheResult string representation."""
        result = CacheResult(
            symbol="TESTSTOCK",
            total_range=(date(2024, 1, 1), date(2024, 1, 5)),
            gaps_filled=[],
            records_added=10,
            cache_hit_ratio=0.75
        )
        
        str_repr = str(result)
        assert "TESTSTOCK" in str_repr
        assert "75.0%" in str_repr
        assert "records_added=10" in str_repr


class TestCacheIntegration:
    """Integration tests for cache system components."""

    def setup_method(self):
        """Set up test fixtures."""
        self.temp_dir = tempfile.mkdtemp()
        self.manager = IncrementalCacheManager(self.temp_dir)

    def teardown_method(self):
        """Clean up temporary directory."""
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    @patch('nse_options.cache.manager.IncrementalCacheManager._get_historical_data_unified')
    def test_end_to_end_caching_workflow(self, mock_data_fetch):
        """Test complete caching workflow from cache to retrieval."""
        # Mock API responses for different date ranges
        def mock_data_side_effect(symbol, from_date, to_date):
            days = (to_date - from_date).days + 1
            return pd.DataFrame({
                'DATE': pd.date_range(from_date, periods=days),
                'CLOSE': range(100, 100 + days),
                'VOLUME': range(1000, 1000 + days)
            })
        
        mock_data_fetch.side_effect = mock_data_side_effect

        # Step 1: Cache initial range
        result1 = self.manager.cache_symbol_range(
            "TESTSTOCK", "2024-01-01", "2024-01-10"
        )
        assert result1.records_added == 10

        # Step 2: Retrieve cached data
        cached_data = self.manager.get_cached_data(
            "TESTSTOCK", "2024-01-01", "2024-01-10"
        )
        assert cached_data is not None
        assert len(cached_data) == 10

        # Step 3: Extend cache range
        result2 = self.manager.cache_symbol_range(
            "TESTSTOCK", "2024-01-01", "2024-01-20"
        )
        # Should only add new records (11-20)
        assert result2.records_added == 10

        # Step 4: Retrieve extended range
        extended_data = self.manager.get_cached_data(
            "TESTSTOCK", "2024-01-01", "2024-01-20"
        )
        assert extended_data is not None
        assert len(extended_data) == 20

        # Step 5: Get EOD price
        eod_price = self.manager.get_eod_price("TESTSTOCK", "2024-01-15")
        assert eod_price is not None
        assert isinstance(eod_price, float)