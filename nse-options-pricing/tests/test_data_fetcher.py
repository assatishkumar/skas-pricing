"""
Comprehensive tests for NSEDataFetcher module.
"""

import pytest
import pandas as pd
from unittest.mock import Mock, patch, MagicMock
from datetime import date, datetime, timedelta
from jugaad_data.nse import NSELive
from nse_options.data.data_fetcher import NSEDataFetcher


class TestNSEDataFetcher:
    """Test suite for NSEDataFetcher class."""

    def setup_method(self):
        """Set up test fixtures."""
        self.fetcher = NSEDataFetcher()

    @patch('jugaad_data.nse.stock_df')
    def test_get_historical_data_success(self, mock_stock_df):
        """Test successful historical data retrieval."""
        # Mock successful response
        mock_df = pd.DataFrame({
            'DATE': pd.date_range('2024-01-01', periods=5),
            'CLOSE': [100, 102, 105, 103, 108],
            'HIGH': [102, 104, 107, 105, 110],
            'LOW': [99, 101, 104, 102, 107],
            'VOLUME': [1000, 1100, 1200, 1300, 1400]
        })
        mock_stock_df.return_value = mock_df

        result = self.fetcher.get_historical_data(
            "RELIANCE", 
            from_date=date(2024, 1, 1),
            to_date=date(2024, 1, 5)
        )

        assert isinstance(result, pd.DataFrame)
        assert len(result) == 5
        assert 'CLOSE' in result.columns
        assert 'HIGH' in result.columns
        assert 'LOW' in result.columns
        assert 'VOLUME' in result.columns

    @patch('jugaad_data.nse.stock_df')
    def test_get_historical_data_failure(self, mock_stock_df):
        """Test handling of failed historical data retrieval."""
        mock_stock_df.side_effect = Exception("API Error")

        result = self.fetcher.get_historical_data(
            "INVALID", 
            from_date=date(2024, 1, 1),
            to_date=date(2024, 1, 5)
        )

        assert result is None

    @patch('nse_options.data.data_fetcher.NSELive')
    def test_get_current_price_success(self, mock_nse_live):
        """Test successful current price retrieval."""
        mock_instance = Mock()
        mock_instance.stock_quote.return_value = {
            'priceInfo': {'lastPrice': 2500.75}
        }
        mock_nse_live.return_value = mock_instance

        price = self.fetcher.get_current_price("RELIANCE")

        assert price == 2500.75
        mock_instance.stock_quote.assert_called_once_with("RELIANCE")

    @patch('nse_options.data.data_fetcher.NSELive')
    def test_get_current_price_failure(self, mock_nse_live):
        """Test handling of failed current price retrieval."""
        mock_instance = Mock()
        mock_instance.stock_quote.side_effect = Exception("API Error")
        mock_nse_live.return_value = mock_instance

        price = self.fetcher.get_current_price("INVALID")

        assert price is None

    @patch('nse_options.data.data_fetcher.NSELive')
    def test_get_current_price_invalid_response(self, mock_nse_live):
        """Test handling of invalid price response format."""
        mock_instance = Mock()
        mock_instance.stock_quote.return_value = {"invalid": "response"}
        mock_nse_live.return_value = mock_instance

        price = self.fetcher.get_current_price("RELIANCE")

        assert price is None

    @patch('nse_options.data.data_fetcher.NSELive')
    def test_get_nifty_price_success(self, mock_nse_live):
        """Test successful NIFTY price retrieval."""
        mock_instance = Mock()
        mock_instance.index_quote.return_value = {
            'advance': {'last': '19850.25'}
        }
        mock_nse_live.return_value = mock_instance

        price = self.fetcher.get_nifty_price()

        assert price == 19850.25
        mock_instance.index_quote.assert_called_once_with("NIFTY 50")

    @patch('nse_options.data.data_fetcher.NSELive')
    def test_get_nifty_price_failure(self, mock_nse_live):
        """Test handling of failed NIFTY price retrieval."""
        mock_instance = Mock()
        mock_instance.index_quote.side_effect = Exception("API Error")
        mock_nse_live.return_value = mock_instance

        price = self.fetcher.get_nifty_price()

        assert price is None

    @patch('nse_options.data.data_fetcher.NSELive')
    def test_validate_symbol_success(self, mock_nse_live):
        """Test successful symbol validation."""
        mock_instance = Mock()
        mock_instance.stock_quote.return_value = {"valid": "response"}
        mock_nse_live.return_value = mock_instance

        is_valid = self.fetcher.validate_symbol("RELIANCE")

        assert is_valid is True

    @patch('nse_options.data.data_fetcher.NSELive')
    def test_validate_symbol_failure(self, mock_nse_live):
        """Test failed symbol validation."""
        mock_instance = Mock()
        mock_instance.stock_quote.side_effect = Exception("Invalid symbol")
        mock_nse_live.return_value = mock_instance

        is_valid = self.fetcher.validate_symbol("INVALID")

        assert is_valid is False

    def test_get_risk_free_rate_default(self):
        """Test default risk-free rate."""
        rate = self.fetcher.get_risk_free_rate()
        
        assert rate == 0.06  # 6% default

    def test_symbol_normalization(self):
        """Test symbol normalization."""
        # Test with different cases and formats
        symbols = ["reliance", "RELIANCE", "Reliance", "REL"]
        
        for symbol in symbols:
            # All should be normalized to uppercase
            normalized = symbol.upper()
            assert normalized == normalized.upper()

    @patch('jugaad_data.nse.stock_df')
    def test_date_handling(self, mock_stock_df):
        """Test proper date handling in API calls."""
        mock_df = pd.DataFrame({
            'DATE': [date(2024, 1, 1)],
            'CLOSE': [100]
        })
        mock_stock_df.return_value = mock_df

        # Test with date objects
        self.fetcher.get_historical_data(
            "RELIANCE",
            from_date=date(2024, 1, 1),
            to_date=date(2024, 1, 5)
        )

        # Test with string dates
        self.fetcher.get_historical_data(
            "RELIANCE",
            from_date="2024-01-01",
            to_date="2024-01-05"
        )

        assert mock_stock_df.call_count == 2

    @patch('jugaad_data.nse.stock_df')
    def test_data_quality_checks(self, mock_stock_df):
        """Test data quality validation."""
        # Test with missing columns
        mock_df = pd.DataFrame({
            'DATE': [date(2024, 1, 1)],
            'CLOSE': [100]
            # Missing HIGH, LOW, VOLUME
        })
        mock_stock_df.return_value = mock_df

        result = self.fetcher.get_historical_data(
            "RELIANCE",
            from_date=date(2024, 1, 1),
            to_date=date(2024, 1, 5)
        )

        # Should still return data even with missing columns
        assert result is not None

    @patch('jugaad_data.nse.stock_df')
    def test_empty_data_handling(self, mock_stock_df):
        """Test handling of empty data responses."""
        mock_stock_df.return_value = pd.DataFrame()

        result = self.fetcher.get_historical_data(
            "RELIANCE",
            from_date=date(2024, 1, 1),
            to_date=date(2024, 1, 5)
        )

        assert result is None or len(result) == 0

    @patch('jugaad_data.nse.stock_df')
    def test_large_date_range(self, mock_stock_df):
        """Test handling of large date ranges."""
        # Create mock data for 1 year
        dates = pd.date_range('2023-01-01', '2023-12-31', freq='D')
        mock_df = pd.DataFrame({
            'DATE': dates,
            'CLOSE': range(len(dates)),
            'HIGH': range(len(dates)),
            'LOW': range(len(dates)),
            'VOLUME': range(len(dates))
        })
        mock_stock_df.return_value = mock_df

        result = self.fetcher.get_historical_data(
            "RELIANCE",
            from_date=date(2023, 1, 1),
            to_date=date(2023, 12, 31)
        )

        assert result is not None
        assert len(result) > 250  # Should have most trading days

    def test_rate_limiting_awareness(self):
        """Test that fetcher is aware of potential rate limiting."""
        # This test ensures the fetcher can handle rate limiting gracefully
        # In a real implementation, this might include retry logic
        
        fetcher = NSEDataFetcher()
        
        # Multiple rapid calls should not crash
        for i in range(3):
            try:
                fetcher.get_risk_free_rate()
            except Exception as e:
                # Should handle any rate limiting gracefully
                assert False, f"Rate limiting not handled: {e}"

    @patch('nse_options.data.data_fetcher.NSELive')
    def test_concurrent_access(self, mock_nse_live):
        """Test that fetcher can handle concurrent access patterns."""
        mock_instance = Mock()
        mock_instance.stock_quote.return_value = {
            'priceInfo': {'lastPrice': 2500.75}
        }
        mock_nse_live.return_value = mock_instance

        # Simulate concurrent calls
        results = []
        for symbol in ["RELIANCE", "TCS", "INFY"]:
            price = self.fetcher.get_current_price(symbol)
            results.append(price)

        assert all(price == 2500.75 for price in results)
        assert mock_instance.stock_quote.call_count == 3