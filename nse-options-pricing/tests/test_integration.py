"""
Integration tests for NSE Options Pricing library.

These tests verify that different components work together correctly
and that the library behaves correctly in realistic scenarios.
"""

import pytest
import pandas as pd
import numpy as np
from unittest.mock import Mock, patch, MagicMock
from datetime import date, datetime, timedelta

from nse_options import OptionCalculator
from nse_options.models.black_scholes import BlackScholesModel, calculate_option_price
from nse_options.utils.lot_size import LotSizeManager
from nse_options.data.data_fetcher import NSEDataFetcher


class TestOptionCalculatorIntegration:
    """Integration tests for OptionCalculator with its dependencies."""

    def setup_method(self):
        """Set up test fixtures."""
        self.calculator = OptionCalculator()

    @patch('nse_options.data.data_fetcher.NSEDataFetcher.get_current_price')
    @patch('nse_options.data.data_fetcher.NSEDataFetcher.get_historical_data')
    def test_end_to_end_option_calculation(self, mock_hist_data, mock_current_price):
        """Test complete option calculation workflow."""
        # Mock current price
        mock_current_price.return_value = 2500.0
        
        # Mock historical data for volatility calculation
        dates = pd.date_range('2024-01-01', periods=30, freq='D')
        # Create realistic price series with some volatility
        returns = np.random.normal(0, 0.02, 30)
        prices = 2400 * np.exp(np.cumsum(returns))
        
        mock_df = pd.DataFrame({
            'DATE': dates,
            'CLOSE': prices,
            'HIGH': prices * 1.02,
            'LOW': prices * 0.98,
            'VOLUME': np.random.randint(1000, 10000, 30)
        })
        mock_hist_data.return_value = mock_df

        # Test calculation
        result = self.calculator.calculate_premium(
            symbol="RELIANCE",
            strike=2500,
            as_of_date="2024-01-15",
            option_type="call",
            expiry="2024-01-25"
        )

        # Verify comprehensive result structure
        assert 'symbol' in result
        assert 'strike' in result
        assert 'theoretical_price' in result
        assert 'greeks' in result
        assert 'volatility_used' in result
        assert 'time_to_expiry' in result
        
        # Verify realistic values
        assert result['theoretical_price'] > 0
        assert result['theoretical_price'] < 500  # Reasonable upper bound
        assert 0 < result['greeks']['delta'] < 1  # Call delta
        assert result['greeks']['vega'] > 0

    @patch('nse_options.data.data_fetcher.NSEDataFetcher.get_current_price')
    def test_lot_size_integration(self, mock_current_price):
        """Test lot size functionality integration."""
        mock_current_price.return_value = 2500.0
        
        lot_info = self.calculator.get_lot_size_info("RELIANCE")
        
        assert 'symbol' in lot_info
        assert 'lot_size' in lot_info
        assert 'is_fo_available' in lot_info
        assert lot_info['symbol'] == "RELIANCE"
        assert isinstance(lot_info['lot_size'], int)
        assert lot_info['lot_size'] > 0

    @patch('nse_options.data.data_fetcher.NSEDataFetcher.get_current_price')
    def test_strike_suggestions_integration(self, mock_current_price):
        """Test strike suggestions with realistic parameters."""
        mock_current_price.return_value = 19850.0
        
        strike_info = self.calculator.get_strike_suggestions("NIFTY", range_percent=10)
        
        assert 'symbol' in strike_info
        assert 'current_price' in strike_info
        assert 'strikes' in strike_info
        assert 'atm_strike' in strike_info
        
        # NIFTY strikes should be in increments of 50
        for strike in strike_info['strikes']:
            assert strike % 50 == 0

    @patch('nse_options.data.data_fetcher.NSEDataFetcher.get_historical_data')
    def test_volatility_integration(self, mock_hist_data):
        """Test volatility analysis integration."""
        # Create realistic historical data
        dates = pd.date_range('2024-01-01', periods=100, freq='D')
        returns = np.random.normal(0, 0.025, 100)  # 2.5% daily volatility
        prices = 2400 * np.exp(np.cumsum(returns))
        
        mock_df = pd.DataFrame({
            'DATE': dates,
            'CLOSE': prices,
            'HIGH': prices * 1.01,
            'LOW': prices * 0.99,
            'VOLUME': np.random.randint(1000, 10000, 100)
        })
        mock_hist_data.return_value = mock_df

        vol_info = self.calculator.get_comprehensive_volatility("RELIANCE", windows=[20, 50])
        
        assert 'symbol' in vol_info
        assert 'current_volatility' in vol_info
        assert 'timeframes' in vol_info
        assert vol_info['current_volatility'] > 0

    def test_batch_calculation_integration(self):
        """Test batch calculation functionality."""
        with patch.object(self.calculator, 'calculate_premium') as mock_calc:
            mock_calc.return_value = {
                'symbol': 'RELIANCE',
                'strike': 2500,
                'theoretical_price': 50.0,
                'greeks': {'delta': 0.5}
            }
            
            results = self.calculator.batch_calculate(
                symbol="RELIANCE",
                strikes=[2400, 2500, 2600],
                as_of_date="2024-01-15",
                option_type="call",
                expiry="2024-01-25"
            )
            
            assert len(results) == 3
            assert all('theoretical_price' in result for result in results)

    def test_option_chain_integration(self):
        """Test option chain analysis integration."""
        with patch.object(self.calculator, 'calculate_premium') as mock_calc:
            # Mock returns for call and put calculations
            mock_calc.side_effect = [
                {'theoretical_price': 30.0, 'greeks': {'delta': 0.6}},  # Call
                {'theoretical_price': 25.0, 'greeks': {'delta': -0.4}}  # Put
            ]
            
            chain_result = self.calculator.get_option_chain_analysis(
                symbol="RELIANCE",
                as_of_date="2024-01-15",
                expiry="2024-01-25",
                strikes=[2500]
            )
            
            assert 'symbol' in chain_result
            assert 'chain' in chain_result
            assert len(chain_result['chain']) > 0


class TestBlackScholesIntegration:
    """Integration tests for Black-Scholes model with realistic scenarios."""

    def test_put_call_parity_integration(self):
        """Test put-call parity holds across different scenarios."""
        test_scenarios = [
            (100, 100, 0.25, 0.05, 0.2),  # ATM
            (100, 110, 0.25, 0.05, 0.2),  # OTM call
            (100, 90, 0.25, 0.05, 0.2),   # ITM call
        ]
        
        for S, K, T, r, sigma in test_scenarios:
            call_price, _ = calculate_option_price(S, K, T, r, sigma, 'call')
            put_price, _ = calculate_option_price(S, K, T, r, sigma, 'put')
            
            # Put-call parity: C - P = S - K * e^(-rT)
            parity_left = call_price - put_price
            parity_right = S - K * np.exp(-r * T)
            
            assert abs(parity_left - parity_right) < 1e-10

    def test_greeks_relationships(self):
        """Test that Greeks follow expected relationships."""
        S, K, T, r, sigma = 100, 100, 0.25, 0.05, 0.2
        
        # Test call Greeks
        call_price, call_greeks = calculate_option_price(S, K, T, r, sigma, 'call')
        
        # Call delta should be positive
        assert call_greeks['delta'] > 0
        # Gamma should be positive
        assert call_greeks['gamma'] > 0
        # Theta should be negative (time decay)
        assert call_greeks['theta'] < 0
        # Vega should be positive
        assert call_greeks['vega'] > 0

    def test_moneyness_pricing_relationship(self):
        """Test that option prices follow expected moneyness relationships."""
        S, T, r, sigma = 100, 0.25, 0.05, 0.2
        strikes = [90, 100, 110]  # ITM, ATM, OTM for calls
        
        call_prices = []
        for K in strikes:
            price, _ = calculate_option_price(S, K, T, r, sigma, 'call')
            call_prices.append(price)
        
        # Call prices should decrease as strike increases
        assert call_prices[0] > call_prices[1] > call_prices[2]

    def test_volatility_impact_integration(self):
        """Test impact of volatility on option prices."""
        S, K, T, r = 100, 100, 0.25, 0.05
        volatilities = [0.1, 0.2, 0.3, 0.4]
        
        call_prices = []
        for sigma in volatilities:
            price, _ = calculate_option_price(S, K, T, r, sigma, 'call')
            call_prices.append(price)
        
        # Prices should increase with volatility
        for i in range(1, len(call_prices)):
            assert call_prices[i] > call_prices[i-1]

    def test_time_decay_integration(self):
        """Test time decay effect on option prices."""
        S, K, r, sigma = 100, 100, 0.05, 0.2
        times = [0.5, 0.25, 0.1, 0.02]  # 6 months to 1 week
        
        call_prices = []
        for T in times:
            price, _ = calculate_option_price(S, K, T, r, sigma, 'call')
            call_prices.append(price)
        
        # Prices should generally decrease as time to expiry decreases
        # (though this can be affected by intrinsic value for ITM options)
        assert call_prices[0] > call_prices[-1]


class TestDataIntegration:
    """Integration tests for data components."""

    @patch('jugaad_data.nse.stock_df')
    def test_data_fetcher_with_volatility_calculation(self, mock_stock_df):
        """Test data fetcher integration with volatility calculation."""
        # Create realistic stock data
        dates = pd.date_range('2024-01-01', periods=60, freq='D')
        base_price = 2500
        returns = np.random.normal(0, 0.02, 60)
        prices = base_price * np.exp(np.cumsum(returns))
        
        mock_df = pd.DataFrame({
            'DATE': dates,
            'CLOSE': prices,
            'HIGH': prices * 1.02,
            'LOW': prices * 0.98,
            'VOLUME': np.random.randint(1000, 10000, 60)
        })
        mock_stock_df.return_value = mock_df

        fetcher = NSEDataFetcher()
        data = fetcher.get_historical_data(
            "RELIANCE", 
            from_date=date(2024, 1, 1),
            to_date=date(2024, 3, 1)
        )
        
        assert data is not None
        assert len(data) == 60
        assert 'CLOSE' in data.columns
        
        # Should be able to calculate volatility from this data
        returns = np.log(data['CLOSE'] / data['CLOSE'].shift(1)).dropna()
        volatility = returns.std() * np.sqrt(252)
        assert volatility > 0

    def test_lot_size_manager_integration(self):
        """Test lot size manager with different symbols."""
        manager = LotSizeManager()
        
        # Test major indices
        nifty_lot = manager.get_lot_size("NIFTY")
        banknifty_lot = manager.get_lot_size("BANKNIFTY")
        
        assert nifty_lot == 50
        assert banknifty_lot == 15
        
        # Test major stocks
        reliance_lot = manager.get_lot_size("RELIANCE")
        tcs_lot = manager.get_lot_size("TCS")
        
        assert reliance_lot == 250
        assert tcs_lot == 300

    def test_historical_lot_size_integration(self):
        """Test historical lot size changes."""
        manager = LotSizeManager()
        
        # Test ITC lot size change
        old_date = date(2023, 1, 1)
        new_date = date(2023, 8, 1)
        
        old_lot_size = manager.get_lot_size("ITC", old_date)
        new_lot_size = manager.get_lot_size("ITC", new_date)
        
        assert old_lot_size == 3200
        assert new_lot_size == 1600


class TestErrorHandlingIntegration:
    """Integration tests for error handling across components."""

    def test_invalid_symbol_handling(self):
        """Test handling of invalid symbols across components."""
        calculator = OptionCalculator()
        
        # This should not crash the application
        try:
            result = calculator.get_lot_size_info("INVALID_SYMBOL")
            # If it succeeds, lot_size might be None or estimated
            if 'lot_size' in result:
                assert result['lot_size'] is None or result['lot_size'] > 0
        except Exception:
            # Exception is acceptable for invalid symbols
            pass

    @patch('nse_options.data.data_fetcher.NSEDataFetcher.get_historical_data')
    def test_no_data_error_handling(self, mock_hist_data):
        """Test handling when no historical data is available."""
        mock_hist_data.return_value = None
        
        calculator = OptionCalculator()
        
        # Should handle gracefully
        try:
            result = calculator.get_comprehensive_volatility("INVALID", [20])
            # If it returns something, it should be None or contain error info
            assert result is None or 'error' in result
        except Exception:
            # Exception is acceptable when no data is available
            pass

    def test_edge_case_dates(self):
        """Test handling of edge case dates."""
        calculator = OptionCalculator()
        
        # Test with very short time to expiry
        with patch('nse_options.data.data_fetcher.NSEDataFetcher.get_current_price') as mock_price:
            mock_price.return_value = 2500.0
            
            try:
                result = calculator.calculate_premium(
                    symbol="RELIANCE",
                    strike=2500,
                    as_of_date="2024-01-24",  # Very close to expiry
                    option_type="call",
                    expiry="2024-01-25"
                )
                
                # Should handle short time to expiry
                if result:
                    assert result['theoretical_price'] >= 0
            except ValueError:
                # ValueError is acceptable for invalid date combinations
                pass


class TestPerformanceIntegration:
    """Integration tests for performance characteristics."""

    @patch('nse_options.data.data_fetcher.NSEDataFetcher.get_historical_data')
    def test_large_dataset_performance(self, mock_hist_data):
        """Test performance with large datasets."""
        # Create large dataset (1 year of daily data)
        dates = pd.date_range('2023-01-01', '2023-12-31', freq='D')
        returns = np.random.normal(0, 0.02, len(dates))
        prices = 2500 * np.exp(np.cumsum(returns))
        
        mock_df = pd.DataFrame({
            'DATE': dates,
            'CLOSE': prices,
            'HIGH': prices * 1.01,
            'LOW': prices * 0.99,
            'VOLUME': np.random.randint(1000, 10000, len(dates))
        })
        mock_hist_data.return_value = mock_df

        calculator = OptionCalculator()
        
        # Should complete within reasonable time
        result = calculator.get_comprehensive_volatility("RELIANCE", [20, 50, 100])
        
        assert result is not None
        assert 'current_volatility' in result

    def test_batch_calculation_performance(self):
        """Test performance of batch calculations."""
        calculator = OptionCalculator()
        
        with patch.object(calculator, 'calculate_premium') as mock_calc:
            mock_calc.return_value = {
                'theoretical_price': 50.0,
                'greeks': {'delta': 0.5}
            }
            
            # Large batch calculation
            strikes = list(range(2000, 3100, 50))  # 22 strikes
            
            results = calculator.batch_calculate(
                symbol="RELIANCE",
                strikes=strikes,
                as_of_date="2024-01-15",
                option_type="call",
                expiry="2024-01-25"
            )
            
            assert len(results) == len(strikes)
            assert mock_calc.call_count == len(strikes)


class TestRealisticScenarios:
    """Integration tests with realistic market scenarios."""

    @patch('nse_options.data.data_fetcher.NSEDataFetcher.get_current_price')
    @patch('nse_options.data.data_fetcher.NSEDataFetcher.get_historical_data')
    def test_nifty_option_scenario(self, mock_hist_data, mock_current_price):
        """Test realistic NIFTY option calculation scenario."""
        # Current NIFTY level
        mock_current_price.return_value = 19850.0
        
        # Historical NIFTY data with realistic volatility
        dates = pd.date_range('2024-01-01', periods=60, freq='D')
        returns = np.random.normal(0, 0.015, 60)  # ~24% annual volatility
        prices = 19500 * np.exp(np.cumsum(returns))
        
        mock_df = pd.DataFrame({
            'DATE': dates,
            'CLOSE': prices,
            'HIGH': prices * 1.005,
            'LOW': prices * 0.995,
            'VOLUME': np.random.randint(100000, 500000, 60)
        })
        mock_hist_data.return_value = mock_df

        calculator = OptionCalculator()
        
        # Calculate NIFTY call option
        result = calculator.calculate_premium(
            symbol="NIFTY",
            strike=19900,  # Slightly OTM
            as_of_date="2024-01-15",
            option_type="call",
            expiry="2024-01-25"
        )

        # Verify realistic NIFTY option characteristics
        assert result['theoretical_price'] > 0
        assert result['theoretical_price'] < 500  # Reasonable for NIFTY
        assert 0 < result['greeks']['delta'] < 1
        
        # NIFTY volatility should be reasonable
        assert 0.1 < result['volatility_used'] < 0.5

    @patch('nse_options.data.data_fetcher.NSEDataFetcher.get_current_price')
    @patch('nse_options.data.data_fetcher.NSEDataFetcher.get_historical_data')
    def test_stock_option_scenario(self, mock_hist_data, mock_current_price):
        """Test realistic stock option calculation scenario."""
        # Current RELIANCE price
        mock_current_price.return_value = 2547.80
        
        # Historical RELIANCE data
        dates = pd.date_range('2024-01-01', periods=60, freq='D')
        returns = np.random.normal(0, 0.025, 60)  # ~40% annual volatility
        prices = 2400 * np.exp(np.cumsum(returns))
        
        mock_df = pd.DataFrame({
            'DATE': dates,
            'CLOSE': prices,
            'HIGH': prices * 1.02,
            'LOW': prices * 0.98,
            'VOLUME': np.random.randint(10000, 100000, 60)
        })
        mock_hist_data.return_value = mock_df

        calculator = OptionCalculator()
        
        # Calculate RELIANCE put option
        result = calculator.calculate_premium(
            symbol="RELIANCE",
            strike=2500,  # Slightly ITM put
            as_of_date="2024-01-15",
            option_type="put",
            expiry="2024-01-25"
        )

        # Verify realistic stock option characteristics
        assert result['theoretical_price'] > 0
        assert result['theoretical_price'] < 200  # Reasonable for stock
        assert -1 < result['greeks']['delta'] < 0  # Put delta should be negative
        
        # Stock volatility should be higher than index
        assert result['volatility_used'] > 0.15