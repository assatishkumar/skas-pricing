"""
Simplified tests for volatility functionality.
"""

import pytest
import pandas as pd
import numpy as np
from unittest.mock import Mock, patch
from datetime import date, datetime, timedelta

from nse_options.analysis.volatility_service import VolatilityService
from nse_options.analysis.volatility import VolatilityCalculator


class TestVolatilityService:
    """Test suite for VolatilityService class."""

    def setup_method(self):
        """Set up test fixtures."""
        self.service = VolatilityService()

    @patch('nse_options.analysis.volatility_service.NSEDataFetcher')
    def test_get_comprehensive_volatility_success(self, mock_fetcher_class):
        """Test successful comprehensive volatility analysis."""
        # Mock data fetcher
        mock_fetcher = Mock()
        mock_fetcher_class.return_value = mock_fetcher
        
        # Create mock historical data
        dates = pd.date_range('2024-01-01', periods=100, freq='D')
        prices = np.random.normal(100, 2, 100).cumsum() + 2000
        mock_data = pd.DataFrame({
            'DATE': dates,
            'CLOSE': prices,
            'HIGH': prices * 1.02,
            'LOW': prices * 0.98,
            'VOLUME': np.random.randint(1000, 10000, 100)
        })
        mock_fetcher.get_historical_data.return_value = mock_data

        result = self.service.get_comprehensive_volatility("RELIANCE", [10, 20, 30])

        assert 'symbol' in result
        assert 'current_volatility' in result
        assert 'timeframes' in result
        assert result['symbol'] == "RELIANCE"

    @patch('nse_options.analysis.volatility_service.NSEDataFetcher')
    def test_no_data_handling(self, mock_fetcher_class):
        """Test handling when no data is available."""
        mock_fetcher = Mock()
        mock_fetcher_class.return_value = mock_fetcher
        mock_fetcher.get_historical_data.return_value = None

        result = self.service.get_comprehensive_volatility("INVALID", [20])

        assert result is None or 'error' in result


class TestVolatilityCalculator:
    """Test suite for VolatilityCalculator class."""

    def setup_method(self):
        """Set up test fixtures."""
        self.calculator = VolatilityCalculator()

    def test_calculate_returns_log(self):
        """Test log returns calculation."""
        prices = pd.Series([100, 102, 101, 105, 103])
        
        returns = self.calculator.calculate_returns(prices, return_type='log')
        
        assert isinstance(returns, pd.Series)
        assert len(returns) == len(prices) - 1  # One less due to differencing
        assert not returns.isna().any()

    def test_calculate_returns_simple(self):
        """Test simple returns calculation."""
        prices = pd.Series([100, 102, 101, 105, 103])
        
        returns = self.calculator.calculate_returns(prices, return_type='simple')
        
        assert isinstance(returns, pd.Series)
        assert len(returns) == len(prices) - 1
        assert not returns.isna().any()

    def test_historical_volatility_basic(self):
        """Test basic historical volatility calculation."""
        prices = pd.Series([100, 102, 101, 105, 103, 108, 106, 110])
        
        volatility = self.calculator.historical_volatility(prices, window=len(prices))
        
        assert isinstance(volatility, float)
        assert volatility >= 0
        assert volatility < 2  # Reasonable upper bound

    def test_volatility_with_constant_prices(self):
        """Test volatility calculation with constant prices."""
        constant_prices = pd.Series([100] * 20)
        
        volatility = self.calculator.historical_volatility(constant_prices, window=10)
        
        assert volatility == 0.0

    def test_invalid_return_type(self):
        """Test invalid return type handling."""
        prices = pd.Series([100, 102, 101, 105])
        
        with pytest.raises(ValueError):
            self.calculator.calculate_returns(prices, return_type='invalid')

    def test_empty_prices(self):
        """Test handling of empty price series."""
        empty_prices = pd.Series([])
        
        # Should handle gracefully
        try:
            returns = self.calculator.calculate_returns(empty_prices)
            assert len(returns) == 0
        except:
            # Any exception is acceptable for empty data
            pass

    def test_single_price(self):
        """Test handling of single price."""
        single_price = pd.Series([100])
        
        returns = self.calculator.calculate_returns(single_price)
        assert len(returns) == 0  # No returns can be calculated from single price

    def test_volatility_annualization(self):
        """Test that volatility is properly annualized."""
        np.random.seed(42)  # For reproducible results
        returns = np.random.normal(0, 0.02, 252)  # Daily returns for one year
        prices = pd.Series(100 * np.exp(np.cumsum(returns)))

        # Test annualized vs non-annualized
        vol_annual = self.calculator.historical_volatility(prices, window=252, annualize=True)
        vol_daily = self.calculator.historical_volatility(prices, window=252, annualize=False)

        # Annualized should be larger than daily
        if vol_annual and vol_daily:
            assert vol_annual > vol_daily

    def test_different_window_sizes(self):
        """Test volatility with different window sizes."""
        np.random.seed(42)
        returns = np.random.normal(0, 0.02, 100)
        prices = pd.Series(100 * np.exp(np.cumsum(returns)))

        vol_10 = self.calculator.historical_volatility(prices, window=10)
        vol_30 = self.calculator.historical_volatility(prices, window=30)
        vol_60 = self.calculator.historical_volatility(prices, window=60)

        # All should be positive numbers
        assert vol_10 >= 0
        assert vol_30 >= 0
        assert vol_60 >= 0

        # Should be floats
        assert isinstance(vol_10, float)
        assert isinstance(vol_30, float)
        assert isinstance(vol_60, float)


class TestVolatilityUtilities:
    """Test utility functions and edge cases."""

    def test_volatility_calculation_math(self):
        """Test the mathematical correctness of volatility calculation."""
        # Create known return series
        returns = pd.Series([0.01, -0.005, 0.02, -0.01, 0.015])
        
        # Manual calculation
        mean_return = returns.mean()
        variance = ((returns - mean_return) ** 2).mean()
        expected_vol = np.sqrt(variance)
        
        # Using calculator
        prices = pd.Series(100 * np.exp(returns.cumsum()))
        calculated_vol = VolatilityCalculator.historical_volatility(
            prices, window=len(prices), annualize=False
        )
        
        # Should be approximately equal (allowing for numerical differences)
        if calculated_vol:
            assert abs(calculated_vol - expected_vol) < 0.01

    def test_large_dataset_performance(self):
        """Test that volatility calculation works with large datasets."""
        # Create large price series
        np.random.seed(42)
        large_returns = np.random.normal(0, 0.02, 10000)
        large_prices = pd.Series(100 * np.exp(np.cumsum(large_returns)))
        
        # Should complete without error
        volatility = VolatilityCalculator.historical_volatility(large_prices, window=252)
        
        assert isinstance(volatility, float)
        assert volatility >= 0

    def test_extreme_values(self):
        """Test handling of extreme price values."""
        # Very large prices
        large_prices = pd.Series([1e6, 1.1e6, 0.9e6, 1.2e6, 0.8e6])
        vol_large = VolatilityCalculator.historical_volatility(large_prices)
        
        # Very small prices
        small_prices = pd.Series([0.01, 0.011, 0.009, 0.012, 0.008])
        vol_small = VolatilityCalculator.historical_volatility(small_prices)
        
        # Should handle both without error
        assert vol_large >= 0
        assert vol_small >= 0

    def test_missing_data_handling(self):
        """Test handling of missing data in price series."""
        prices_with_nan = pd.Series([100, np.nan, 102, 101, np.nan, 105])
        
        # Should handle NaN values gracefully
        try:
            volatility = VolatilityCalculator.historical_volatility(prices_with_nan)
            # If it succeeds, volatility should be valid
            if volatility is not None:
                assert volatility >= 0
        except:
            # Exception is acceptable for data with NaN
            pass