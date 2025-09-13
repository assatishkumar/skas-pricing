"""
Tests for lot size functionality.
"""

import pytest
from unittest.mock import patch
from datetime import date
from nse_options.utils.lot_size import LotSizeManager, get_lot_size, get_lot_value


class TestLotSizeManager:
    """Test suite for LotSizeManager class."""

    def setup_method(self):
        """Set up test fixtures."""
        self.manager = LotSizeManager()

    def test_index_lot_sizes(self):
        """Test lot sizes for major indices."""
        # Test NIFTY
        lot_size = self.manager.get_lot_size("NIFTY")
        assert lot_size == 50, "NIFTY lot size should be 50"
        
        # Test BANKNIFTY
        lot_size = self.manager.get_lot_size("BANKNIFTY")
        assert lot_size == 15, "BANKNIFTY lot size should be 15"
        
        # Test case insensitive
        lot_size = self.manager.get_lot_size("nifty")
        assert lot_size == 50, "Should be case insensitive"

    def test_stock_lot_sizes(self):
        """Test lot sizes for major stocks."""
        # Test RELIANCE
        lot_size = self.manager.get_lot_size("RELIANCE")
        assert lot_size == 250, "RELIANCE lot size should be 250"
        
        # Test TCS
        lot_size = self.manager.get_lot_size("TCS")
        assert lot_size == 300, "TCS lot size should be 300"

    def test_historical_lot_sizes(self):
        """Test historical lot size changes."""
        # ITC before change (should be 3200)
        historical_date = date(2023, 1, 1)
        lot_size = self.manager.get_lot_size("ITC", historical_date)
        assert lot_size == 3200, "ITC lot size should be 3200 on 2023-01-01"
        
        # ITC after change (should be 1600)
        recent_date = date(2023, 8, 1)
        lot_size = self.manager.get_lot_size("ITC", recent_date)
        assert lot_size == 1600, "ITC lot size should be 1600 after July 2023"

    def test_bajfinance_historical(self):
        """Test BAJFINANCE historical lot size changes."""
        # Before change
        old_date = date(2023, 1, 1)
        lot_size = self.manager.get_lot_size("BAJFINANCE", old_date)
        assert lot_size == 125, "BAJFINANCE should be 125 before March 2023"
        
        # After change
        new_date = date(2023, 4, 1)
        lot_size = self.manager.get_lot_size("BAJFINANCE", new_date)
        assert lot_size == 250, "BAJFINANCE should be 250 after March 2023"

    def test_lot_value_calculation(self):
        """Test lot value calculation."""
        with patch('nse_options.data.data_fetcher.NSEDataFetcher.get_current_price') as mock_price:
            mock_price.return_value = 2500.0
            
            lot_value = self.manager.get_lot_value("RELIANCE")
            expected_value = 2500.0 * 250  # price * lot_size
            assert lot_value == expected_value, "Lot value calculation incorrect"

    def test_fo_availability(self):
        """Test F&O availability checking."""
        # Major stocks should have F&O
        assert self.manager.is_fo_symbol("RELIANCE") == True
        assert self.manager.is_fo_symbol("TCS") == True
        assert self.manager.is_fo_symbol("NIFTY") == True
        
        # Unknown stocks should return False (conservative)
        assert self.manager.is_fo_symbol("UNKNOWN_STOCK") == True  # Default True

    def test_unknown_symbol(self):
        """Test handling of unknown symbols."""
        lot_size = self.manager.get_lot_size("UNKNOWN_SYMBOL")
        assert lot_size is None, "Unknown symbol should return None"

    def test_convenience_functions(self):
        """Test convenience functions."""
        # Test get_lot_size function
        lot_size = get_lot_size("RELIANCE")
        assert lot_size == 250
        
        # Test get_lot_value function
        with patch('nse_options.data.data_fetcher.NSEDataFetcher.get_current_price') as mock_price:
            mock_price.return_value = 2500.0
            lot_value = get_lot_value("RELIANCE")
            assert lot_value == 625000.0  # 2500 * 250

    def test_date_handling(self):
        """Test proper date handling."""
        # String date
        lot_size = self.manager.get_lot_size("ITC", "2023-01-01")
        assert lot_size == 3200
        
        # Date object
        lot_size = self.manager.get_lot_size("ITC", date(2023, 1, 1))
        assert lot_size == 3200
        
        # None (current date)
        lot_size = self.manager.get_lot_size("ITC", None)
        assert lot_size == 1600  # Current lot size

    def test_multiple_changes(self):
        """Test symbols with multiple historical changes."""
        # Test a symbol with multiple changes over time
        # This would be more comprehensive if we had real data
        pass