"""
Tests for OptionCalculator main interface.
"""

import pytest
from unittest.mock import Mock, patch
from datetime import date, timedelta
from nse_options import OptionCalculator


class TestOptionCalculator:
    """Test suite for OptionCalculator class."""

    def setup_method(self):
        """Set up test fixtures."""
        self.calc = OptionCalculator()

    @patch('nse_options.data.data_fetcher.NSEDataFetcher.get_current_price')
    @patch('nse_options.data.data_fetcher.NSEDataFetcher.get_historical_data')
    def test_calculate_premium_basic(self, mock_hist_data, mock_current_price):
        """Test basic premium calculation."""
        # Mock data
        import pandas as pd
        mock_current_price.return_value = 2500.0
        
        # Create proper mock DataFrame
        mock_df = pd.DataFrame({
            'DATE': pd.date_range('2024-01-10', periods=5),
            'CLOSE': [2400, 2450, 2500, 2550, 2600],
            'HIGH': [2410, 2460, 2510, 2560, 2610],
            'LOW': [2390, 2440, 2490, 2540, 2590],
            'VOLUME': [1000, 1100, 1200, 1300, 1400]
        })
        mock_hist_data.return_value = mock_df

        result = self.calc.calculate_premium(
            symbol="TESTSTOCK",
            strike=2500,
            as_of_date="2024-01-15",
            option_type="call",
            expiry="2024-01-25",
            custom_volatility=0.20
        )

        # Verify result structure
        assert 'symbol' in result
        assert 'theoretical_price' in result
        assert 'greeks' in result
        assert result['symbol'] == "TESTSTOCK"
        assert result['strike'] == 2500
        assert result['option_type'] == "call"
        assert result['theoretical_price'] > 0

    def test_lot_size_integration(self):
        """Test lot size functionality integration."""
        lot_info = self.calc.get_lot_size_info("RELIANCE")
        
        assert 'symbol' in lot_info
        assert 'lot_size' in lot_info
        assert 'is_fo_available' in lot_info
        assert lot_info['symbol'] == "RELIANCE"

    @patch('nse_options.data.data_fetcher.NSEDataFetcher.get_current_price')
    def test_strike_suggestions(self, mock_current_price):
        """Test strike suggestions functionality."""
        mock_current_price.return_value = 2500.0
        
        strike_info = self.calc.get_strike_suggestions("TESTSTOCK", range_percent=10)
        
        assert 'symbol' in strike_info
        assert 'current_price' in strike_info
        assert 'strikes' in strike_info
        assert 'atm_strike' in strike_info
        assert len(strike_info['strikes']) > 0

    @patch('nse_options.data.data_fetcher.NSEDataFetcher.get_historical_data')
    def test_volatility_analysis(self, mock_hist_data):
        """Test comprehensive volatility analysis."""
        # Mock historical data
        import pandas as pd
        mock_data = pd.DataFrame({
            'CLOSE': [2400, 2450, 2500, 2550, 2600, 2580, 2590, 2610, 2600, 2620] * 10
        })
        mock_hist_data.return_value = mock_data
        
        vol_info = self.calc.get_comprehensive_volatility("TESTSTOCK", windows=[10, 20])
        
        assert 'symbol' in vol_info
        assert 'current_volatility' in vol_info
        assert 'timeframes' in vol_info
        assert 'volatility_regime' in vol_info

    def test_invalid_inputs(self):
        """Test handling of invalid inputs."""
        with pytest.raises(ValueError):
            self.calc.calculate_premium(
                symbol="TESTSTOCK",
                strike=2500,
                as_of_date="2024-01-25",  # Same as expiry
                option_type="call", 
                expiry="2024-01-25"
            )

    def test_batch_calculate(self):
        """Test batch calculation functionality."""
        with patch('nse_options.option_calculator.OptionCalculator.calculate_premium') as mock_calc:
            mock_calc.return_value = {
                'symbol': 'TESTSTOCK',
                'strike': 2500,
                'theoretical_price': 50.0,
                'greeks': {'delta': 0.5}
            }
            
            results = self.calc.batch_calculate(
                symbol="TESTSTOCK",
                strikes=[2400, 2500, 2600],
                as_of_date="2024-01-15",
                option_type="call",
                expiry="2024-01-25"
            )
            
            assert len(results) == 3
            assert mock_calc.call_count == 3

    def test_straddle_calculation(self):
        """Test straddle calculation."""
        with patch('nse_options.option_calculator.OptionCalculator.calculate_premium') as mock_calc:
            # Mock call and put results
            mock_calc.side_effect = [
                {
                    'symbol': 'TESTSTOCK',
                    'theoretical_price': 30.0,
                    'greeks': {'delta': 0.5}
                },
                {
                    'symbol': 'TESTSTOCK', 
                    'theoretical_price': 25.0,
                    'greeks': {'delta': -0.4}
                }
            ]
            
            result = self.calc.calculate_straddle(
                symbol="TESTSTOCK",
                strike=2500,
                as_of_date="2024-01-15",
                expiry="2024-01-25"
            )
            
            assert 'straddle_theoretical' in result
            assert result['straddle_theoretical'] == 55.0  # 30 + 25
            assert 'call_result' in result
            assert 'put_result' in result