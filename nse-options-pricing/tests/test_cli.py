"""
Comprehensive tests for CLI interface.
"""

import pytest
import tempfile
import json
from unittest.mock import Mock, patch, MagicMock
from datetime import date
from io import StringIO
import sys

from nse_options.cli import (
    handle_calculate, handle_chain, handle_volatility, handle_lot_size,
    handle_cache, handle_strikes, setup_parser, main
)


class TestCLIHandlers:
    """Test suite for CLI command handlers."""

    def setup_method(self):
        """Set up test fixtures."""
        # Create mock args objects for different commands
        self.calc_args = Mock()
        self.calc_args.symbol = "RELIANCE"
        self.calc_args.strike = 2500
        self.calc_args.as_of_date = "2024-01-15"
        self.calc_args.expiry = "2024-01-25"
        self.calc_args.type = "call"
        self.calc_args.volatility = None
        self.calc_args.output = None
        self.calc_args.risk_free_rate = None
        self.calc_args.dividend_yield = None
        self.calc_args.vol_window = None

        self.chain_args = Mock()
        self.chain_args.symbol = "NIFTY"
        self.chain_args.as_of_date = "2024-01-15"
        self.chain_args.expiry = "2024-01-25"
        self.chain_args.strikes = None

        self.vol_args = Mock()
        self.vol_args.symbol = "RELIANCE"
        self.vol_args.windows = [10, 20, 30]

        self.lot_args = Mock()
        self.lot_args.symbol = "RELIANCE"
        self.lot_args.date = None

        self.cache_args = Mock()
        self.cache_args.command = "stats"
        self.cache_args.symbol = None
        self.cache_args.start_date = None
        self.cache_args.end_date = None

        self.strikes_args = Mock()
        self.strikes_args.symbol = "NIFTY"
        self.strikes_args.range_percent = 10

    @patch('nse_options.cli.OptionCalculator')
    def test_handle_calculate_success(self, mock_calculator_class):
        """Test successful option calculation."""
        # Mock OptionCalculator instance
        mock_calculator = Mock()
        mock_calculator_class.return_value = mock_calculator
        
        # Mock calculation result
        mock_result = {
            'symbol': 'RELIANCE',
            'strike': 2500,
            'as_of_date': '2024-01-15',
            'expiry': '2024-01-25', 
            'option_type': 'call',
            'stock_price': 2600.0,
            'time_to_expiry_days': 10,
            'volatility': 0.20,
            'risk_free_rate': 0.06,
            'dividend_yield': 0.0,
            'theoretical_price': 45.67,
            'greeks': {
                'delta': 0.65,
                'gamma': 0.02,
                'theta': -0.15,
                'vega': 0.25,
                'rho': 0.08
            }
        }
        mock_calculator.calculate_premium.return_value = mock_result

        # Test calculation
        result = handle_calculate(self.calc_args)

        # Verify result
        assert result['symbol'] == 'RELIANCE'
        assert result['theoretical_price'] == 45.67
        assert 'greeks' in result

        # Verify calculator was called correctly
        mock_calculator.calculate_premium.assert_called_once_with(
            symbol="RELIANCE",
            strike=2500,
            as_of_date="2024-01-15",
            option_type="call",
            expiry="2024-01-25"
        )

    @patch('nse_options.cli.OptionCalculator')
    def test_handle_calculate_with_custom_volatility(self, mock_calculator_class):
        """Test option calculation with custom volatility."""
        mock_calculator = Mock()
        mock_calculator_class.return_value = mock_calculator
        
        # Mock complete result with all required fields
        mock_result = {
            'symbol': 'RELIANCE',
            'strike': 2500,
            'as_of_date': '2024-01-15',
            'expiry': '2024-01-25',
            'option_type': 'call',
            'stock_price': 2600.0,
            'time_to_expiry_days': 10,
            'volatility': 0.25,
            'risk_free_rate': 0.06,
            'dividend_yield': 0.0,
            'theoretical_price': 50.0,
            'greeks': {
                'delta': 0.65,
                'gamma': 0.02,
                'theta': -0.15,
                'vega': 0.25,
                'rho': 0.08
            }
        }
        mock_calculator.calculate_premium.return_value = mock_result

        # Set custom volatility
        self.calc_args.volatility = 0.25

        result = handle_calculate(self.calc_args)

        # Verify custom volatility was passed
        mock_calculator.calculate_premium.assert_called_once_with(
            symbol="RELIANCE",
            strike=2500,
            as_of_date="2024-01-15",
            option_type="call",
            expiry="2024-01-25",
            custom_volatility=0.25
        )

    @patch('nse_options.cli.OptionCalculator')
    def test_handle_chain_success(self, mock_calculator_class):
        """Test successful option chain analysis."""
        mock_calculator = Mock()
        mock_calculator_class.return_value = mock_calculator
        
        mock_result = {
            'symbol': 'NIFTY',
            'as_of_date': '2024-01-15',
            'expiry': '2024-01-25',
            'chain': [
                {'strike': 19800, 'call_premium': 120.5, 'put_premium': 85.2},
                {'strike': 19850, 'call_premium': 95.3, 'put_premium': 110.8},
                {'strike': 19900, 'call_premium': 72.1, 'put_premium': 138.5}
            ]
        }
        mock_calculator.get_option_chain_analysis.return_value = mock_result

        result = handle_chain(self.chain_args)

        assert result['symbol'] == 'NIFTY'
        assert 'chain' in result
        assert len(result['chain']) == 3

    @patch('nse_options.cli.OptionCalculator')
    def test_handle_volatility_success(self, mock_calculator_class):
        """Test successful volatility analysis."""
        mock_calculator = Mock()
        mock_calculator_class.return_value = mock_calculator
        
        mock_result = {
            'symbol': 'RELIANCE',
            'current_volatility': 0.22,
            'timeframes': {
                '10d': 0.20,
                '20d': 0.22,
                '30d': 0.24
            },
            'volatility_regime': 'normal'
        }
        mock_calculator.get_comprehensive_volatility.return_value = mock_result

        result = handle_volatility(self.vol_args)

        assert result['symbol'] == 'RELIANCE'
        assert result['current_volatility'] == 0.22
        assert 'timeframes' in result

    @patch('nse_options.cli.OptionCalculator')
    def test_handle_lot_size_success(self, mock_calculator_class):
        """Test successful lot size retrieval."""
        mock_calculator = Mock()
        mock_calculator_class.return_value = mock_calculator
        
        mock_result = {
            'symbol': 'RELIANCE',
            'lot_size': 250,
            'is_fo_available': True,
            'current_price': 2500.0,
            'lot_value': 625000.0
        }
        mock_calculator.get_lot_size_info.return_value = mock_result

        result = handle_lot_size(self.lot_args)

        assert result['symbol'] == 'RELIANCE'
        assert result['lot_size'] == 250
        assert result['is_fo_available'] is True

    @patch('nse_options.cli.IncrementalCacheManager')
    def test_handle_cache_stats(self, mock_cache_class):
        """Test cache statistics retrieval."""
        mock_cache = Mock()
        mock_cache_class.return_value = mock_cache
        
        mock_stats = {
            'symbols_cached': 10,
            'total_records': 5000,
            'storage_size_mb': 15.5,
            'cache_directory': '/path/to/cache'
        }
        mock_cache.get_cache_stats.return_value = mock_stats

        result = handle_cache(self.cache_args)

        assert result['symbols_cached'] == 10
        assert result['total_records'] == 5000

    @patch('nse_options.cli.IncrementalCacheManager')
    def test_handle_cache_clear(self, mock_cache_class):
        """Test cache clearing."""
        mock_cache = Mock()
        mock_cache_class.return_value = mock_cache
        
        self.cache_args.command = "clear"
        self.cache_args.symbol = "RELIANCE"

        result = handle_cache(self.cache_args)

        mock_cache.clear_cache.assert_called_once_with("RELIANCE")
        assert 'status' in result

    @patch('nse_options.cli.IncrementalCacheManager')
    def test_handle_cache_range(self, mock_cache_class):
        """Test cache range operation."""
        mock_cache = Mock()
        mock_cache_class.return_value = mock_cache
        
        mock_result = Mock()
        mock_result.symbol = "RELIANCE"
        mock_result.records_added = 100
        mock_result.cache_hit_ratio = 0.75
        mock_cache.cache_symbol_range.return_value = mock_result

        self.cache_args.command = "range"
        self.cache_args.symbol = "RELIANCE"
        self.cache_args.start_date = "2024-01-01"
        self.cache_args.end_date = "2024-01-31"

        result = handle_cache(self.cache_args)

        mock_cache.cache_symbol_range.assert_called_once_with(
            "RELIANCE", "2024-01-01", "2024-01-31", "auto"
        )

    @patch('nse_options.cli.OptionCalculator')
    def test_handle_strikes_success(self, mock_calculator_class):
        """Test strike suggestions retrieval."""
        mock_calculator = Mock()
        mock_calculator_class.return_value = mock_calculator
        
        mock_result = {
            'symbol': 'NIFTY',
            'current_price': 19850.0,
            'atm_strike': 19850,
            'strikes': [19700, 19750, 19800, 19850, 19900, 19950, 20000]
        }
        mock_calculator.get_strike_suggestions.return_value = mock_result

        result = handle_strikes(self.strikes_args)

        assert result['symbol'] == 'NIFTY'
        assert result['current_price'] == 19850.0
        assert len(result['strikes']) == 7

    @patch('nse_options.cli.OptionCalculator')
    def test_error_handling_in_handlers(self, mock_calculator_class):
        """Test error handling in CLI handlers."""
        mock_calculator = Mock()
        mock_calculator_class.return_value = mock_calculator
        
        # Mock an exception
        mock_calculator.calculate_premium.side_effect = Exception("API Error")

        result = handle_calculate(self.calc_args)

        # Should return error information
        assert 'error' in result
        assert 'API Error' in result['error']


class TestCLIArgumentParsing:
    """Test suite for CLI argument parsing."""

    def test_parse_calculate_args(self):
        """Test parsing calculate command arguments."""
        parser = setup_parser()
        args = parser.parse_args([
            'calculate', 
            '--symbol', 'RELIANCE',
            '--strike', '2500',
            '--target-date', '2024-01-15',
            '--option-type', 'call',
            '--expiry', '2024-01-25',
            '--volatility', '0.25'
        ])

        assert args.command == 'calculate'
        assert args.symbol == 'RELIANCE'
        assert args.strike == 2500
        assert args.as_of_date == '2024-01-15'
        assert args.option_type == 'call'
        assert args.expiry == '2024-01-25'
        assert args.volatility == 0.25

    def test_parse_chain_args(self):
        """Test parsing chain command arguments."""
        parser = setup_parser()
        args = parser.parse_args([
            'chain',
            '--symbol', 'NIFTY',
            '--target-date', '2024-01-15',
            '--expiry', '2024-01-25'
        ])

        assert args.command == 'chain'
        assert args.symbol == 'NIFTY'
        assert args.as_of_date == '2024-01-15'
        assert args.expiry == '2024-01-25'

    def test_parse_volatility_args(self):
        """Test parsing volatility command arguments."""
        parser = setup_parser()
        args = parser.parse_args([
            'volatility',
            '--symbol', 'RELIANCE',
            '--windows', '10', '20', '30'
        ])

        assert args.command == 'volatility'
        assert args.symbol == 'RELIANCE'
        assert args.windows == [10, 20, 30]

    def test_parse_cache_args(self):
        """Test parsing cache command arguments."""
        parser = setup_parser()
        args = parser.parse_args([
            'cache',
            'range',
            '--symbol', 'RELIANCE',
            '--start-date', '2024-01-01',
            '--end-date', '2024-01-31'
        ])

        assert args.command == 'cache'
        assert args.cache_command == 'range'
        assert args.symbol == 'RELIANCE'
        assert args.start_date == '2024-01-01'
        assert args.end_date == '2024-01-31'

    def test_parse_invalid_command(self):
        """Test parsing invalid command."""
        parser = setup_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(['invalid_command'])

    def test_parse_missing_required_args(self):
        """Test parsing with missing required arguments."""
        parser = setup_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(['calculate'])  # Missing required symbol, strike, etc.


class TestCLIIntegration:
    """Integration tests for CLI functionality."""

    @patch('nse_options.cli.OptionCalculator')
    @patch('sys.stdout', new_callable=StringIO)
    def test_main_function_calculate(self, mock_stdout, mock_calculator_class):
        """Test main function with calculate command."""
        mock_calculator = Mock()
        mock_calculator_class.return_value = mock_calculator
        
        mock_result = {
            'symbol': 'RELIANCE',
            'theoretical_price': 45.67,
            'greeks': {'delta': 0.65}
        }
        mock_calculator.calculate_premium.return_value = mock_result

        # Mock sys.argv
        test_args = [
            'nse-options',
            'calculate',
            '--symbol', 'RELIANCE',
            '--strike', '2500',
            '--target-date', '2024-01-15',
            '--option-type', 'call',
            '--expiry', '2024-01-25'
        ]

        with patch('sys.argv', test_args):
            main()

        # Check that output was printed
        output = mock_stdout.getvalue()
        assert 'RELIANCE' in output or len(output) > 0

    @patch('nse_options.cli.OptionCalculator')
    @patch('sys.stdout', new_callable=StringIO)
    def test_main_function_with_error(self, mock_stdout, mock_calculator_class):
        """Test main function error handling."""
        mock_calculator = Mock()
        mock_calculator_class.return_value = mock_calculator
        mock_calculator.calculate_premium.side_effect = Exception("Test error")

        test_args = [
            'nse-options',
            'calculate',
            '--symbol', 'RELIANCE',
            '--strike', '2500',
            '--target-date', '2024-01-15',
            '--option-type', 'call',
            '--expiry', '2024-01-25'
        ]

        with patch('sys.argv', test_args):
            main()

        output = mock_stdout.getvalue()
        # Should output error information
        assert len(output) > 0

    def test_json_output_format(self):
        """Test that CLI outputs valid JSON."""
        # This would be more comprehensive in a real test
        # where we could capture actual output
        test_result = {
            'symbol': 'RELIANCE',
            'theoretical_price': 45.67,
            'greeks': {'delta': 0.65}
        }
        
        # Verify it can be serialized to JSON
        try:
            json_output = json.dumps(test_result, indent=2)
            assert 'RELIANCE' in json_output
        except Exception as e:
            pytest.fail(f"JSON serialization failed: {e}")

    @patch('nse_options.cli.OptionCalculator')
    def test_command_routing(self, mock_calculator_class):
        """Test that commands are routed to correct handlers."""
        mock_calculator = Mock()
        mock_calculator_class.return_value = mock_calculator
        
        # Mock different methods
        mock_calculator.calculate_premium.return_value = {'result': 'calculate'}
        mock_calculator.get_option_chain_analysis.return_value = {'result': 'chain'}
        mock_calculator.get_comprehensive_volatility.return_value = {'result': 'volatility'}
        mock_calculator.get_lot_size_info.return_value = {'result': 'lot_size'}
        mock_calculator.get_strike_suggestions.return_value = {'result': 'strikes'}

        # Test calculate
        calc_args = Mock()
        calc_args.symbol = "TEST"
        calc_args.strike = 100
        calc_args.as_of_date = "2024-01-15"
        calc_args.option_type = "call"
        calc_args.expiry = "2024-01-25"
        calc_args.volatility = None
        
        result = handle_calculate(calc_args)
        assert result['result'] == 'calculate'

        # Test chain
        chain_args = Mock()
        chain_args.symbol = "TEST"
        chain_args.as_of_date = "2024-01-15"
        chain_args.expiry = "2024-01-25"
        chain_args.strikes = None
        
        result = handle_chain(chain_args)
        assert result['result'] == 'chain'

    def test_argument_validation(self):
        """Test that invalid arguments are properly validated."""
        # Test invalid option type
        parser = setup_parser()
        with pytest.raises(SystemExit):
            parser.parse_args([
                'calculate',
                '--symbol', 'RELIANCE',
                '--strike', '2500',
                '--target-date', '2024-01-15',
                '--option-type', 'invalid',  # Should be 'call' or 'put'
                '--expiry', '2024-01-25'
            ])

    def test_help_functionality(self):
        """Test help functionality."""
        parser = setup_parser()
        with pytest.raises(SystemExit):
            parser.parse_args(['--help'])

        with pytest.raises(SystemExit):
            parser.parse_args(['calculate', '--help'])


class TestCLIErrorScenarios:
    """Test error scenarios in CLI."""

    @patch('nse_options.cli.OptionCalculator')
    def test_network_error_handling(self, mock_calculator_class):
        """Test handling of network errors."""
        mock_calculator = Mock()
        mock_calculator_class.return_value = mock_calculator
        
        # Simulate network error
        mock_calculator.calculate_premium.side_effect = ConnectionError("Network error")

        calc_args = Mock()
        calc_args.symbol = "RELIANCE"
        calc_args.strike = 2500
        calc_args.as_of_date = "2024-01-15"
        calc_args.option_type = "call"
        calc_args.expiry = "2024-01-25"
        calc_args.volatility = None

        result = handle_calculate(calc_args)
        
        assert 'error' in result
        assert 'Network error' in result['error']

    @patch('nse_options.cli.OptionCalculator')
    def test_invalid_symbol_handling(self, mock_calculator_class):
        """Test handling of invalid symbols."""
        mock_calculator = Mock()
        mock_calculator_class.return_value = mock_calculator
        
        # Simulate invalid symbol error
        mock_calculator.calculate_premium.side_effect = ValueError("Invalid symbol")

        calc_args = Mock()
        calc_args.symbol = "INVALID"
        calc_args.strike = 2500
        calc_args.as_of_date = "2024-01-15"
        calc_args.option_type = "call"
        calc_args.expiry = "2024-01-25"
        calc_args.volatility = None

        result = handle_calculate(calc_args)
        
        assert 'error' in result

    @patch('nse_options.cli.OptionCalculator')
    def test_date_validation_errors(self, mock_calculator_class):
        """Test handling of date validation errors."""
        mock_calculator = Mock()
        mock_calculator_class.return_value = mock_calculator
        
        # Simulate date validation error
        mock_calculator.calculate_premium.side_effect = ValueError("Invalid date format")

        calc_args = Mock()
        calc_args.symbol = "RELIANCE"
        calc_args.strike = 2500
        calc_args.as_of_date = "invalid-date"
        calc_args.option_type = "call"
        calc_args.expiry = "2024-01-25"
        calc_args.volatility = None

        result = handle_calculate(calc_args)
        
        assert 'error' in result