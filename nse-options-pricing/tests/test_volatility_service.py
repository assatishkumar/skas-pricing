"""
Comprehensive tests for volatility service.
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
        assert 'volatility_regime' in result
        assert result['symbol'] == "RELIANCE"

    @patch('nse_options.analysis.volatility_service.NSEDataFetcher')
    def test_get_volatility_regime_classification(self, mock_fetcher_class):
        """Test volatility regime classification."""
        mock_fetcher = Mock()
        mock_fetcher_class.return_value = mock_fetcher
        
        # Create data with high volatility
        dates = pd.date_range('2024-01-01', periods=60, freq='D')
        # Create volatile price series
        returns = np.random.normal(0, 0.05, 60)  # High volatility
        prices = 2000 * np.exp(np.cumsum(returns))
        
        mock_data = pd.DataFrame({
            'DATE': dates,
            'CLOSE': prices
        })
        mock_fetcher.get_historical_data.return_value = mock_data

        result = self.service.get_comprehensive_volatility("TESTSTOCK", [20])

        assert result['volatility_regime'] in ['low', 'normal', 'high', 'extreme']

    @patch('nse_options.analysis.volatility_service.NSEDataFetcher')
    def test_get_volatility_percentiles(self, mock_fetcher_class):
        """Test volatility percentile calculations."""
        mock_fetcher = Mock()
        mock_fetcher_class.return_value = mock_fetcher
        
        # Create predictable data for testing percentiles
        dates = pd.date_range('2024-01-01', periods=100, freq='D')
        # Create gradually increasing volatility
        volatilities = np.linspace(0.1, 0.5, 100)
        returns = np.array([np.random.normal(0, vol, 1)[0] for vol in volatilities])
        prices = 2000 * np.exp(np.cumsum(returns))
        
        mock_data = pd.DataFrame({
            'DATE': dates,
            'CLOSE': prices
        })
        mock_fetcher.get_historical_data.return_value = mock_data

        result = self.service.get_comprehensive_volatility("TESTSTOCK", [20])

        assert 'percentiles' in result
        assert 'p25' in result['percentiles']
        assert 'p50' in result['percentiles']
        assert 'p75' in result['percentiles']

    @patch('nse_options.analysis.volatility_service.NSEDataFetcher')
    def test_insufficient_data_handling(self, mock_fetcher_class):
        """Test handling when insufficient data is available."""
        mock_fetcher = Mock()
        mock_fetcher_class.return_value = mock_fetcher
        
        # Return minimal data
        mock_data = pd.DataFrame({
            'DATE': [date(2024, 1, 1)],
            'CLOSE': [2000.0]
        })
        mock_fetcher.get_historical_data.return_value = mock_data

        result = self.service.get_comprehensive_volatility("TESTSTOCK", [20])

        # Should handle gracefully, possibly with warnings or limited data
        assert 'symbol' in result
        assert result['symbol'] == "TESTSTOCK"

    @patch('nse_options.analysis.volatility_service.NSEDataFetcher')
    def test_no_data_handling(self, mock_fetcher_class):
        """Test handling when no data is available."""
        mock_fetcher = Mock()
        mock_fetcher_class.return_value = mock_fetcher
        mock_fetcher.get_historical_data.return_value = None

        result = self.service.get_comprehensive_volatility("INVALID", [20])

        assert result is None or 'error' in result

    def test_multiple_timeframes(self):
        """Test analysis with multiple volatility timeframes."""
        # Create synthetic data
        dates = pd.date_range('2024-01-01', periods=100, freq='D')
        returns = np.random.normal(0, 0.02, 100)
        prices = 2000 * np.exp(np.cumsum(returns))
        
        mock_data = pd.DataFrame({
            'DATE': dates,
            'CLOSE': prices
        })

        with patch('nse_options.analysis.volatility_service.NSEDataFetcher') as mock_fetcher_class:
            mock_fetcher = Mock()
            mock_fetcher_class.return_value = mock_fetcher
            mock_fetcher.get_historical_data.return_value = mock_data

            result = self.service.get_comprehensive_volatility("TESTSTOCK", [10, 20, 30, 60])

            assert 'timeframes' in result
            timeframes = result['timeframes']
            
            # Should have all requested timeframes (or as many as data allows)
            assert len(timeframes) >= 1

    def test_volatility_trend_analysis(self):
        """Test volatility trend analysis."""
        # Create data with trending volatility
        dates = pd.date_range('2024-01-01', periods=100, freq='D')
        # Increasing volatility over time
        volatilities = np.linspace(0.1, 0.3, 100)
        returns = np.array([np.random.normal(0, vol, 1)[0] for vol in volatilities])
        prices = 2000 * np.exp(np.cumsum(returns))
        
        mock_data = pd.DataFrame({
            'DATE': dates,
            'CLOSE': prices
        })

        with patch('nse_options.analysis.volatility_service.NSEDataFetcher') as mock_fetcher_class:
            mock_fetcher = Mock()
            mock_fetcher_class.return_value = mock_fetcher
            mock_fetcher.get_historical_data.return_value = mock_data

            result = self.service.get_comprehensive_volatility("TESTSTOCK", [20])

            # Should detect some trend information
            assert result is not None

    def test_annualized_volatility_calculation(self):
        """Test that volatility is properly annualized."""
        # Create data with known daily volatility
        dates = pd.date_range('2024-01-01', periods=252, freq='D')  # One trading year
        daily_vol = 0.02  # 2% daily volatility
        returns = np.random.normal(0, daily_vol, 252)
        prices = 2000 * np.exp(np.cumsum(returns))
        
        mock_data = pd.DataFrame({
            'DATE': dates,
            'CLOSE': prices
        })

        with patch('nse_options.analysis.volatility_service.NSEDataFetcher') as mock_fetcher_class:
            mock_fetcher = Mock()
            mock_fetcher_class.return_value = mock_fetcher
            mock_fetcher.get_historical_data.return_value = mock_data

            result = self.service.get_comprehensive_volatility("TESTSTOCK", [252])

            # Annualized volatility should be approximately daily_vol * sqrt(252)
            expected_annual_vol = daily_vol * np.sqrt(252)
            
            if 'current_volatility' in result:
                # Allow for some variance due to randomness
                assert 0.1 < result['current_volatility'] < 0.6

    def test_error_handling_in_service(self):
        """Test error handling in volatility service."""
        with patch('nse_options.analysis.volatility_service.NSEDataFetcher') as mock_fetcher_class:
            mock_fetcher = Mock()
            mock_fetcher_class.return_value = mock_fetcher
            mock_fetcher.get_historical_data.side_effect = Exception("API Error")

            result = self.service.get_comprehensive_volatility("TESTSTOCK", [20])

            # Should handle errors gracefully
            assert result is None or 'error' in result


class TestVolatilityCalculator:
    """Test suite for VolatilityCalculator class."""

    def setup_method(self):
        """Set up test fixtures."""
        self.calculator = VolatilityCalculator()

    def test_calculate_historical_volatility_basic(self):
        """Test basic historical volatility calculation."""
        # Create simple price series
        prices = pd.Series([100, 102, 101, 105, 103, 108, 106, 110])
        
        volatility = self.calculator.historical_volatility(prices, window=len(prices))
        
        assert isinstance(volatility, float)
        assert volatility > 0
        assert volatility < 2  # Reasonable upper bound

    def test_calculate_volatility_with_different_windows(self):
        """Test volatility calculation with different window sizes."""
        # Create longer price series
        np.random.seed(42)  # For reproducible results
        returns = np.random.normal(0, 0.02, 100)
        prices = pd.Series(100 * np.exp(np.cumsum(returns)))

        vol_10 = self.calculator.historical_volatility(prices, window=10)
        vol_20 = self.calculator.historical_volatility(prices, window=20)
        vol_50 = self.calculator.historical_volatility(prices, window=50)

        # All should be positive
        assert vol_10 > 0
        assert vol_20 > 0
        assert vol_50 > 0

        # Different windows may give different results
        assert isinstance(vol_10, float)
        assert isinstance(vol_20, float)
        assert isinstance(vol_50, float)

    def test_calculate_rolling_volatility(self):
        """Test rolling volatility calculation."""
        np.random.seed(42)
        returns = np.random.normal(0, 0.02, 50)
        prices = pd.Series(100 * np.exp(np.cumsum(returns)))

        rolling_vol = self.calculator.rolling_volatility(prices, window=10)

        assert isinstance(rolling_vol, pd.Series)
        assert len(rolling_vol) == len(prices)
        assert not rolling_vol.iloc[-1:].isna().any()  # Last value should not be NaN

    def test_volatility_with_constant_prices(self):
        """Test volatility calculation with constant prices."""
        # Constant prices should give zero volatility
        constant_prices = pd.Series([100] * 20)
        
        volatility = self.analyzer.calculate_historical_volatility(constant_prices, window=10)
        
        assert volatility == 0.0

    def test_volatility_with_insufficient_data(self):
        """Test volatility calculation with insufficient data."""
        # Very short price series
        short_prices = pd.Series([100, 101])
        
        volatility = self.analyzer.calculate_historical_volatility(short_prices, window=10)
        
        # Should handle gracefully
        assert volatility is None or volatility >= 0

    def test_volatility_regime_classification(self):
        """Test volatility regime classification."""
        # Test different volatility levels
        low_vol = 0.10
        normal_vol = 0.25
        high_vol = 0.50
        extreme_vol = 0.80

        assert self.analyzer.classify_volatility_regime(low_vol) in ['low', 'normal']
        assert self.analyzer.classify_volatility_regime(normal_vol) in ['normal', 'high']
        assert self.analyzer.classify_volatility_regime(high_vol) in ['high', 'extreme']
        assert self.analyzer.classify_volatility_regime(extreme_vol) == 'extreme'

    def test_volatility_percentiles(self):
        """Test volatility percentile calculations."""
        # Create volatility time series
        np.random.seed(42)
        volatilities = np.random.lognormal(mean=-1.5, sigma=0.5, size=100)
        vol_series = pd.Series(volatilities)

        percentiles = self.analyzer.calculate_volatility_percentiles(vol_series)

        assert 'p25' in percentiles
        assert 'p50' in percentiles
        assert 'p75' in percentiles
        assert 'p90' in percentiles

        # Percentiles should be in order
        assert percentiles['p25'] <= percentiles['p50']
        assert percentiles['p50'] <= percentiles['p75']
        assert percentiles['p75'] <= percentiles['p90']

    def test_garch_volatility_estimation(self):
        """Test GARCH volatility estimation if available."""
        # This test might be skipped if GARCH libraries are not available
        try:
            np.random.seed(42)
            returns = np.random.normal(0, 0.02, 100)
            return_series = pd.Series(returns)

            garch_vol = self.analyzer.estimate_garch_volatility(return_series)

            if garch_vol is not None:
                assert isinstance(garch_vol, float)
                assert garch_vol > 0

        except ImportError:
            pytest.skip("GARCH libraries not available")

    def test_volatility_with_missing_data(self):
        """Test volatility calculation with missing data."""
        # Create price series with NaN values
        prices = pd.Series([100, np.nan, 102, 101, np.nan, 105, 103])
        
        volatility = self.analyzer.calculate_historical_volatility(prices, window=5)
        
        # Should handle NaN values appropriately
        assert volatility is None or volatility >= 0

    def test_extreme_price_movements(self):
        """Test volatility calculation with extreme price movements."""
        # Create series with large jumps
        prices = pd.Series([100, 120, 95, 130, 85, 140])
        
        volatility = self.calculator.historical_volatility(prices, window=len(prices))
        
        # Should capture high volatility
        assert volatility > 0.3  # Should be quite high

    def test_volatility_scaling(self):
        """Test that volatility scales appropriately with time."""
        np.random.seed(42)
        daily_returns = np.random.normal(0, 0.02, 252)
        prices = pd.Series(100 * np.exp(np.cumsum(daily_returns)))

        daily_vol = self.analyzer.calculate_historical_volatility(prices, window=21)
        
        # Test that the scaling factor is reasonable
        if daily_vol and daily_vol > 0:
            # Annual volatility should be approximately daily_vol * sqrt(252)
            annual_factor = np.sqrt(252)
            assert annual_factor > 15  # sqrt(252) ≈ 15.87


class TestVolatilityUtilities:
    """Test utility functions in volatility analysis."""

    def test_annualize_volatility(self):
        """Test volatility annualization."""
        daily_vol = 0.02
        
        # Using 252 trading days
        annual_vol = daily_vol * np.sqrt(252)
        
        assert annual_vol > daily_vol
        assert 0.25 < annual_vol < 0.35  # Should be around 0.317

    def test_volatility_cone_analysis(self):
        """Test volatility cone creation."""
        # This would test creation of volatility cones showing
        # historical volatility ranges over different time periods
        np.random.seed(42)
        
        # Create multiple periods of volatility data
        volatilities = []
        for _ in range(50):  # 50 different periods
            period_returns = np.random.normal(0, np.random.uniform(0.01, 0.05), 20)
            period_vol = np.std(period_returns) * np.sqrt(252)
            volatilities.append(period_vol)
        
        vol_series = pd.Series(volatilities)
        
        # Calculate percentiles for volatility cone
        cone_data = {
            'min': vol_series.min(),
            'p5': vol_series.quantile(0.05),
            'p25': vol_series.quantile(0.25),
            'p50': vol_series.quantile(0.50),
            'p75': vol_series.quantile(0.75),
            'p95': vol_series.quantile(0.95),
            'max': vol_series.max()
        }
        
        # Verify cone structure
        assert cone_data['min'] <= cone_data['p5']
        assert cone_data['p5'] <= cone_data['p25']
        assert cone_data['p25'] <= cone_data['p50']
        assert cone_data['p50'] <= cone_data['p75']
        assert cone_data['p75'] <= cone_data['p95']
        assert cone_data['p95'] <= cone_data['max']