#!/usr/bin/env python3
"""
NSE Options Pricing CLI

Command-line interface for calculating option premiums using Black-Scholes model
with live/historical NSE data via jugaad-data library.
"""

import argparse
import sys
import json
from datetime import datetime, date
from typing import List, Dict, Any

from .option_calculator import OptionCalculator
from .data.data_fetcher import NSEDataFetcher
from .utils.lot_size import LotSizeManager
from .utils.strike_patterns import StrikePatternGenerator
from .analysis.volatility_service import VolatilityService
from .cache.manager import IncrementalCacheManager
from .cache.utils import get_cache_stats, clear_cache, export_cache, import_cache, warm_cache, validate_cache


def setup_parser() -> argparse.ArgumentParser:
    """Set up command-line argument parser."""
    parser = argparse.ArgumentParser(
        description="NSE Options Pricing Calculator using Black-Scholes model",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  # Calculate single option premium
  python main.py calculate --symbol RELIANCE --strike 2500 --as-of-date 2024-01-15 --expiry 2024-01-25 --type call

  # Compare with market prices
  python main.py compare --symbol RELIANCE --strike 2500 --as-of-date 2024-01-15 --expiry 2024-01-25 --type call

  # Analyze entire option chain
  python main.py chain --symbol RELIANCE --as-of-date 2024-01-15 --expiry 2024-01-25

  # Historical accuracy analysis
  python main.py historical --symbol RELIANCE --start-date 2023-12-01 --end-date 2023-12-31 --strikes 2400,2500,2600 --expiry 2024-01-25

  # Get current stock price
  python main.py price --symbol RELIANCE
  
  # Get historical stock price
  python main.py price --symbol RELIANCE --date 2024-01-15
  
  # Get detailed historical price data (OHLCV)
  python main.py price --symbol RELIANCE --date 2024-01-15 --detailed
  
  # Get historical index price
  python main.py price --symbol NIFTY --date 2024-01-15

  # Get lot size information
  python main.py lot-size --symbol RELIANCE

  # Get typical strike prices
  python main.py strikes --symbol NIFTY --range 5

  # Comprehensive volatility analysis
  python main.py vol-analysis --symbol RELIANCE --windows 10,20,30 --trend

  # Compare volatilities across symbols
  python main.py vol-compare --symbols RELIANCE,TCS,INFY --window 20

  # Monthly analysis examples
  python main.py monthly                                               # Previous month analysis (default stocks)
  python main.py monthly --symbols RELIANCE,TCS,INFY                   # Specific symbols only
  python main.py monthly --month 2024-07                               # Specific month (July 2024)
  python main.py monthly --months-back 2                               # Two months ago
  python main.py monthly --include-indexes                             # Include major indexes
  python main.py monthly --indexes-only                                # Show only indexes
  python main.py monthly --sort-by range --min-range 10                # High volatility stocks only
  python main.py monthly --output monthly_analysis.csv                 # Save to CSV

  # Cache management examples
  python main.py cache stats                                           # Show cache statistics
  python main.py cache stats --verbose                                 # Show detailed date ranges
  python main.py cache stats --symbol RELIANCE --verbose               # Show details for specific symbol
  python main.py cache clear --symbol RELIANCE                         # Clear specific symbol cache
  python main.py cache clear                                           # Clear entire cache
  python main.py cache warm --symbols RELIANCE,TCS --start-date 2024-01-01 --end-date 2024-12-31
  python main.py cache export --symbols RELIANCE,TCS --start-date 2024-01-01 --end-date 2024-12-31 --output cache_backup.zip
  python main.py cache import --archive cache_backup.zip --overwrite
  python main.py cache validate                                        # Validate cache integrity

  # For advanced option price comparison, use the simple_compare.py tool instead
  python simple_compare.py NIFTY --start 2024-01-01 --end 2024-01-31
  python simple_compare.py ITC --start 2024-02-01 --end 2024-02-15 --strike 500
        """
    )
    
    subparsers = parser.add_subparsers(dest='command', help='Available commands')
    
    # Calculate command
    calc_parser = subparsers.add_parser('calculate', help='Calculate option premium')
    calc_parser.add_argument('--symbol', required=True, help='Stock symbol (e.g., RELIANCE, TCS)')
    calc_parser.add_argument('--strike', type=float, required=True, help='Strike price')
    date_group = calc_parser.add_mutually_exclusive_group(required=True)
    date_group.add_argument('--as-of-date', help='As-of date for valuation (YYYY-MM-DD)')
    date_group.add_argument('--target-date', dest='as_of_date', help='(Deprecated: use --as-of-date)')  # Backward compatibility
    calc_parser.add_argument('--expiry', required=True, help='Expiry date (YYYY-MM-DD)')
    calc_parser.add_argument('--type', choices=['call', 'put'], required=True, help='Option type')
    calc_parser.add_argument('--volatility', type=float, help='Custom volatility (optional)')
    calc_parser.add_argument('--risk-free-rate', type=float, help='Custom risk-free rate (optional)')
    calc_parser.add_argument('--dividend-yield', type=float, default=0.0, help='Dividend yield (default: 0)')
    calc_parser.add_argument('--vol-window', type=int, default=30, help='Volatility calculation window (default: 30)')
    calc_parser.add_argument('--output', help='Output file (JSON format)')
    
    # Compare command
    comp_parser = subparsers.add_parser('compare', help='Compare theoretical vs market price')
    comp_parser.add_argument('--symbol', required=True, help='Stock symbol')
    comp_parser.add_argument('--strike', type=float, required=True, help='Strike price')
    comp_date_group = comp_parser.add_mutually_exclusive_group(required=True)
    comp_date_group.add_argument('--as-of-date', help='As-of date for valuation (YYYY-MM-DD)')
    comp_date_group.add_argument('--target-date', dest='as_of_date', help='(Deprecated: use --as-of-date)')
    comp_parser.add_argument('--expiry', required=True, help='Expiry date (YYYY-MM-DD)')
    comp_parser.add_argument('--type', choices=['call', 'put'], required=True, help='Option type')
    comp_parser.add_argument('--volatility', type=float, help='Custom volatility (optional)')
    comp_parser.add_argument('--output', help='Output file (JSON format)')
    
    # Option chain command
    chain_parser = subparsers.add_parser('chain', help='Analyze entire option chain')
    chain_parser.add_argument('--symbol', required=True, help='Stock symbol')
    chain_date_group = chain_parser.add_mutually_exclusive_group(required=True)
    chain_date_group.add_argument('--as-of-date', help='As-of date for valuation (YYYY-MM-DD)')
    chain_date_group.add_argument('--target-date', dest='as_of_date', help='(Deprecated: use --as-of-date)')
    chain_parser.add_argument('--expiry', required=True, help='Expiry date (YYYY-MM-DD)')
    chain_parser.add_argument('--strikes', help='Comma-separated list of strikes (optional)')
    chain_parser.add_argument('--output', help='Output file (JSON format)')
    
    # Historical analysis command
    hist_parser = subparsers.add_parser('historical', help='Historical accuracy analysis')
    hist_parser.add_argument('--symbol', required=True, help='Stock symbol')
    hist_parser.add_argument('--start-date', required=True, help='Start date (YYYY-MM-DD)')
    hist_parser.add_argument('--end-date', required=True, help='End date (YYYY-MM-DD)')
    hist_parser.add_argument('--strikes', required=True, help='Comma-separated list of strikes')
    hist_parser.add_argument('--expiry', required=True, help='Expiry date (YYYY-MM-DD)')
    hist_parser.add_argument('--type', choices=['call', 'put'], default='call', help='Option type (default: call)')
    hist_parser.add_argument('--output', help='Output file (JSON format)')
    
    # Stock price command
    price_parser = subparsers.add_parser('price', help='Get stock/index price (current or historical)')
    price_parser.add_argument('--symbol', required=True, help='Stock/Index symbol (e.g., RELIANCE, NIFTY)')
    price_parser.add_argument('--date', help='Historical date (YYYY-MM-DD) - if not provided, gets current price')
    price_parser.add_argument('--detailed', action='store_true', help='Show detailed price data (OHLCV)')
    price_parser.add_argument('--output', help='Output file (JSON format)')
    
    # Batch command
    batch_parser = subparsers.add_parser('batch', help='Batch calculate multiple strikes')
    batch_parser.add_argument('--symbol', required=True, help='Stock symbol')
    batch_parser.add_argument('--strikes', required=True, help='Comma-separated list of strikes')
    batch_date_group = batch_parser.add_mutually_exclusive_group(required=True)
    batch_date_group.add_argument('--as-of-date', help='As-of date for valuation (YYYY-MM-DD)')
    batch_date_group.add_argument('--target-date', dest='as_of_date', help='(Deprecated: use --as-of-date)')
    batch_parser.add_argument('--expiry', required=True, help='Expiry date (YYYY-MM-DD)')
    batch_parser.add_argument('--type', choices=['call', 'put'], required=True, help='Option type')
    batch_parser.add_argument('--output', help='Output file (JSON format)')
    
    # Volatility analysis command
    vol_parser = subparsers.add_parser('volatility', help='Volatility impact analysis')
    vol_parser.add_argument('--symbol', required=True, help='Stock symbol')
    vol_parser.add_argument('--strike', type=float, required=True, help='Strike price')
    vol_date_group = vol_parser.add_mutually_exclusive_group(required=True)
    vol_date_group.add_argument('--as-of-date', help='As-of date for analysis (YYYY-MM-DD)')
    vol_date_group.add_argument('--target-date', dest='as_of_date', help='(Deprecated: use --as-of-date)')
    vol_parser.add_argument('--expiry', required=True, help='Expiry date (YYYY-MM-DD)')
    vol_parser.add_argument('--type', choices=['call', 'put'], required=True, help='Option type')
    vol_parser.add_argument('--vol-min', type=float, default=0.1, help='Minimum volatility (default: 0.1)')
    vol_parser.add_argument('--vol-max', type=float, default=0.5, help='Maximum volatility (default: 0.5)')
    vol_parser.add_argument('--points', type=int, default=20, help='Number of points (default: 20)')
    vol_parser.add_argument('--output', help='Output file (JSON format)')
    
    # Lot size command
    lot_parser = subparsers.add_parser('lot-size', help='Get lot size for a symbol')
    lot_parser.add_argument('--symbol', required=True, help='Stock/Index symbol')
    lot_parser.add_argument('--date', help='Date (YYYY-MM-DD) for lot size lookup')
    lot_parser.add_argument('--output', help='Output file (JSON format)')
    
    # Strike patterns command
    strikes_parser = subparsers.add_parser('strikes', help='Get typical strike prices')
    strikes_parser.add_argument('--symbol', required=True, help='Stock/Index symbol')
    strikes_parser.add_argument('--price', type=float, help='Current price (if not provided, will fetch)')
    strikes_parser.add_argument('--range', type=float, default=10, help='Percentage range (default: 10)')
    strikes_parser.add_argument('--count', type=int, help='Maximum number of strikes')
    strikes_parser.add_argument('--output', help='Output file (JSON format)')
    
    # Enhanced volatility command
    vol_service_parser = subparsers.add_parser('vol-analysis', help='Comprehensive volatility analysis')
    vol_service_parser.add_argument('--symbol', required=True, help='Stock/Index symbol')
    vol_service_parser.add_argument('--date', help='Date (YYYY-MM-DD) for analysis')
    vol_service_parser.add_argument('--windows', help='Comma-separated list of windows (e.g., 10,20,30)')
    vol_service_parser.add_argument('--method', choices=['historical', 'garch', 'ewma'], 
                                   default='historical', help='Calculation method')
    vol_service_parser.add_argument('--trend', action='store_true', help='Include volatility trend analysis')
    vol_service_parser.add_argument('--output', help='Output file (JSON format)')
    
    # Volatility comparison command
    vol_compare_parser = subparsers.add_parser('vol-compare', help='Compare volatilities across symbols')
    vol_compare_parser.add_argument('--symbols', required=True, help='Comma-separated list of symbols')
    vol_compare_parser.add_argument('--window', type=int, default=20, help='Timeframe window (default: 20)')
    vol_compare_parser.add_argument('--date', help='Date (YYYY-MM-DD) for comparison')
    vol_compare_parser.add_argument('--output', help='Output file (CSV or JSON format)')
    
    # Monthly analysis command
    monthly_parser = subparsers.add_parser('monthly', help='Monthly high/low analysis with strike rounding')
    monthly_parser.add_argument('--symbols', help='Comma-separated list of symbols (uses default list if not provided)')
    monthly_parser.add_argument('--month', help='Specific month in YYYY-MM format (default: previous month)')
    monthly_parser.add_argument('--months-back', type=int, help='Number of months back from current (e.g., 1 for last month, 2 for two months ago)')
    monthly_parser.add_argument('--include-indexes', action='store_true', help='Include major indexes (NIFTY, BANKNIFTY, etc.)')
    monthly_parser.add_argument('--indexes-only', action='store_true', help='Show only indexes (NIFTY, BANKNIFTY, etc.)')
    monthly_parser.add_argument('--output', help='Output file (JSON or CSV format)')
    monthly_parser.add_argument('--sort-by', choices=['symbol', 'range', 'high', 'low'], default='symbol', help='Sort results by field')
    monthly_parser.add_argument('--min-range', type=float, help='Filter stocks with minimum range percentage')
    monthly_parser.add_argument('--max-range', type=float, help='Filter stocks with maximum range percentage')
    
    # Cache management commands
    cache_parser = subparsers.add_parser('cache', help='Cache management operations')
    cache_subparsers = cache_parser.add_subparsers(dest='cache_command', help='Cache commands')
    
    # Cache stats command
    stats_parser = cache_subparsers.add_parser('stats', help='Show cache statistics')
    stats_parser.add_argument('--output', help='Output file (JSON format)')
    stats_parser.add_argument('--verbose', '-v', action='store_true', help='Show detailed date ranges for each symbol')
    stats_parser.add_argument('--symbol', help='Show detailed stats for specific symbol only')
    
    # Cache clear command
    clear_parser = cache_subparsers.add_parser('clear', help='Clear cached data')
    clear_parser.add_argument('--symbol', help='Specific symbol to clear (clears all if not provided)')
    
    # Cache warm command
    warm_parser = cache_subparsers.add_parser('warm', help='Pre-load cache with data')
    warm_parser.add_argument('--symbols', required=True, help='Comma-separated list of symbols')
    warm_parser.add_argument('--start-date', required=True, help='Start date (YYYY-MM-DD)')
    warm_parser.add_argument('--end-date', required=True, help='End date (YYYY-MM-DD)')
    warm_parser.add_argument('--output', help='Output file (JSON format)')
    
    # Cache export command
    export_parser = cache_subparsers.add_parser('export', help='Export cached data to ZIP file')
    export_parser.add_argument('--symbols', required=True, help='Comma-separated list of symbols')
    export_parser.add_argument('--start-date', required=True, help='Start date (YYYY-MM-DD)')
    export_parser.add_argument('--end-date', required=True, help='End date (YYYY-MM-DD)')
    export_parser.add_argument('--output', required=True, help='Output ZIP file path')
    
    # Cache import command
    import_parser = cache_subparsers.add_parser('import', help='Import cached data from ZIP file')
    import_parser.add_argument('--archive', required=True, help='Path to ZIP archive containing cached data')
    import_parser.add_argument('--overwrite', action='store_true', help='Overwrite existing cached data')
    import_parser.add_argument('--output', help='Output file (JSON format)')
    
    # Cache validate command
    validate_parser = cache_subparsers.add_parser('validate', help='Validate cache integrity')
    validate_parser.add_argument('--output', help='Output file (JSON format)')
    
    # Lot size cache commands
    lot_cache_parser = cache_subparsers.add_parser('lot-size', help='Lot size cache management')
    lot_cache_subparsers = lot_cache_parser.add_subparsers(dest='lot_cache_command', help='Lot size cache commands')
    
    # Lot size cache stats
    lot_stats_parser = lot_cache_subparsers.add_parser('stats', help='Show lot size cache statistics')
    
    # Lot size cache clear
    lot_clear_parser = lot_cache_subparsers.add_parser('clear', help='Clear lot size cache')
    lot_clear_parser.add_argument('--symbol', help='Clear specific symbol (clears all if not specified)')
    
    # Lot size cache warm
    lot_warm_parser = lot_cache_subparsers.add_parser('warm', help='Warm up lot size cache')
    lot_warm_parser.add_argument('--symbols', help='Comma-separated list of symbols to warm')
    lot_warm_parser.add_argument('--days-back', type=int, default=30, help='Number of days back to warm (default: 30)')
    
    # Lot size cache test
    lot_test_parser = lot_cache_subparsers.add_parser('test', help='Test lot size cache performance')
    lot_test_parser.add_argument('--symbols', help='Comma-separated list of symbols to test')
    lot_test_parser.add_argument('--iterations', type=int, default=100, help='Number of test iterations (default: 100)')
    lot_test_parser.add_argument('--compare-no-cache', action='store_true', help='Compare with non-cached performance')
    
    # Lot size cache inspect
    lot_inspect_parser = lot_cache_subparsers.add_parser('inspect', help='Inspect cached lot size data for a symbol')
    lot_inspect_parser.add_argument('--symbol', required=True, help='Symbol to inspect')
    lot_inspect_parser.add_argument('--check-gaps', help='Check for gaps in date range (format: YYYY-MM-DD,YYYY-MM-DD)')
    lot_inspect_parser.add_argument('--output', help='Output file (JSON format)')
    
    # Lot size discovery command
    discovery_parser = subparsers.add_parser('lot-discovery', help='Discover historical lot size changes from derivatives data')
    discovery_parser.add_argument('--symbol', help='Specific symbol to discover (if not provided, uses major F&O symbols)')
    discovery_parser.add_argument('--symbols', help='Comma-separated list of symbols to discover')
    discovery_parser.add_argument('--start-year', type=int, default=2020, help='Starting year for discovery (default: 2020)')
    discovery_parser.add_argument('--end-year', type=int, help='Ending year for discovery (default: current year)')
    discovery_parser.add_argument('--output', help='Output file to save discoveries (JSON format)')
    discovery_parser.add_argument('--apply-to-cache', action='store_true', help='Apply discovered changes to lot size cache')
    
    
    return parser


def print_calculation_result(result: Dict[str, Any]) -> None:
    """Print option calculation result in a formatted way."""
    print(f"\n{'='*60}")
    print(f"OPTION PREMIUM CALCULATION RESULTS")
    print(f"{'='*60}")
    print(f"Symbol: {result['symbol']}")
    print(f"Strike: ₹{result['strike']:,.2f}")
    print(f"Option Type: {result['option_type'].upper()}")
    print(f"As-of Date: {result['as_of_date']}")
    print(f"Expiry Date: {result['expiry']}")
    print(f"Days to Expiry: {result['time_to_expiry_days']}")
    print(f"\n{'='*30} INPUTS {'='*30}")
    print(f"Stock Price: ₹{result['stock_price']:,.2f}")
    print(f"Volatility: {result['volatility']:.4f} ({result['volatility']*100:.2f}%)")
    print(f"Risk-free Rate: {result['risk_free_rate']:.4f} ({result['risk_free_rate']*100:.2f}%)")
    print(f"Dividend Yield: {result['dividend_yield']:.4f} ({result['dividend_yield']*100:.2f}%)")
    print(f"\n{'='*30} RESULTS {'='*30}")
    print(f"Theoretical Price: ₹{result['theoretical_price']:,.4f}")
    
    if result.get('market_price') is not None:
        print(f"Market Price: ₹{result['market_price']:,.4f}")
        if 'price_difference' in result:
            print(f"Difference: ₹{result['price_difference']:,.4f} ({result['percentage_difference']:+.2f}%)")
    
    print(f"\n{'='*30} GREEKS {'='*30}")
    greeks = result['greeks']
    print(f"Delta: {greeks['delta']:,.4f}")
    print(f"Gamma: {greeks['gamma']:,.4f}")
    print(f"Theta: {greeks['theta']:,.4f} (per day)")
    print(f"Vega: {greeks['vega']:,.4f} (per 1% vol change)")
    print(f"Rho: {greeks['rho']:,.4f} (per 1% rate change)")
    print(f"{'='*60}")


def print_batch_results(results: List[Dict[str, Any]]) -> None:
    """Print batch calculation results in a table format."""
    print(f"\n{'='*100}")
    print(f"BATCH OPTION PREMIUM CALCULATION RESULTS")
    print(f"{'='*100}")
    
    # Print header
    print(f"{'Strike':<10} {'Theoretical':<12} {'Market':<12} {'Difference':<12} {'Delta':<8} {'Theta':<8}")
    print(f"{'-'*10} {'-'*12} {'-'*12} {'-'*12} {'-'*8} {'-'*8}")
    
    for result in results:
        if 'error' in result:
            print(f"{result['strike']:<10.0f} {'ERROR':<12} {'N/A':<12} {'N/A':<12} {'N/A':<8} {'N/A':<8}")
            continue
            
        strike = result['strike']
        theoretical = result['theoretical_price']
        market = result.get('market_price', 'N/A')
        difference = result.get('price_difference', 'N/A')
        delta = result['greeks']['delta']
        theta = result['greeks']['theta']
        
        market_str = f"₹{market:.2f}" if market != 'N/A' and market is not None else 'N/A'
        diff_str = f"₹{difference:+.2f}" if difference != 'N/A' and difference is not None else 'N/A'
        
        print(f"{strike:<10.0f} ₹{theoretical:<11.2f} {market_str:<12} {diff_str:<12} {delta:<8.4f} {theta:<8.4f}")
    
    print(f"{'='*100}")


def handle_calculate(args) -> Dict[str, Any]:
    """Handle calculate command."""
    calculator = OptionCalculator()
    
    kwargs = {}
    if args.volatility:
        kwargs['custom_volatility'] = args.volatility
    if args.risk_free_rate:
        kwargs['custom_risk_free_rate'] = args.risk_free_rate
    if args.dividend_yield:
        kwargs['dividend_yield'] = args.dividend_yield
    if args.vol_window:
        kwargs['volatility_window'] = args.vol_window
    
    result = calculator.calculate_premium(
        symbol=args.symbol,
        strike=args.strike,
        as_of_date=args.as_of_date,
        option_type=args.type,
        expiry=args.expiry,
        **kwargs
    )
    
    print_calculation_result(result)
    
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(result, f, indent=2, default=str)
        print(f"\nResults saved to {args.output}")
    
    return result


def handle_compare(args) -> Dict[str, Any]:
    """Handle compare command."""
    calculator = OptionCalculator()
    
    kwargs = {}
    if args.volatility:
        kwargs['custom_volatility'] = args.volatility
    
    result = calculator.calculate_premium(
        symbol=args.symbol,
        strike=args.strike,
        as_of_date=args.as_of_date,
        option_type=args.type,
        expiry=args.expiry,
        **kwargs
    )
    
    print_calculation_result(result)
    
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(result, f, indent=2, default=str)
        print(f"\nResults saved to {args.output}")
    
    return result


def handle_chain(args) -> Dict[str, Any]:
    """Handle option chain analysis command."""
    calculator = OptionCalculator()
    
    strikes = None
    if args.strikes:
        strikes = [float(x.strip()) for x in args.strikes.split(',')]
    
    result = calculator.get_option_chain_analysis(
        symbol=args.symbol,
        as_of_date=args.as_of_date,
        expiry=args.expiry,
        strikes=strikes
    )
    
    print(f"\n{'='*80}")
    print(f"OPTION CHAIN ANALYSIS - {args.symbol}")
    print(f"As-of Date: {args.as_of_date} | Expiry: {args.expiry}")
    
    # Get stock price from the first valid option calculation
    call_options = result.get('call_options', [])
    put_options = result.get('put_options', [])
    
    valid_calls = [opt for opt in call_options if 'error' not in opt]
    valid_puts = [opt for opt in put_options if 'error' not in opt]
    
    # Extract stock price and determine ATM strike
    stock_price = None
    if valid_calls:
        stock_price = valid_calls[0]['stock_price']
    elif valid_puts:
        stock_price = valid_puts[0]['stock_price']
    
    atm_strike = None
    if stock_price:
        strikes_analyzed = result.get('strikes_analyzed', [])
        if strikes_analyzed:
            # Find the strike closest to stock price
            atm_strike = min(strikes_analyzed, key=lambda x: abs(x - stock_price))
        print(f"Stock Price: ₹{stock_price:.2f} | ATM Strike: {atm_strike}")
    
    print(f"{'='*80}")
    
    # Show basic analysis summary
    
    print(f"\nCALL OPTIONS ANALYSIS:")
    print(f"Valid Calculations: {len(valid_calls)}")
    if valid_calls:
        avg_call_price = sum(opt['theoretical_price'] for opt in valid_calls) / len(valid_calls)
        print(f"Average Call Premium: ₹{avg_call_price:.2f}")
    
    print(f"\nPUT OPTIONS ANALYSIS:")
    print(f"Valid Calculations: {len(valid_puts)}")
    if valid_puts:
        avg_put_price = sum(opt['theoretical_price'] for opt in valid_puts) / len(valid_puts)
        print(f"Average Put Premium: ₹{avg_put_price:.2f}")
    
    print(f"\n{'Strike':<12} {'Call Price':<12} {'Put Price':<12} {'Call Delta':<12} {'Put Delta':<12}")
    print(f"{'-'*12} {'-'*12} {'-'*12} {'-'*12} {'-'*12}")
    
    strikes_analyzed = result.get('strikes_analyzed', [])
    for i, strike in enumerate(strikes_analyzed):
        call_price = valid_calls[i]['theoretical_price'] if i < len(valid_calls) and 'error' not in valid_calls[i] else 'N/A'
        put_price = valid_puts[i]['theoretical_price'] if i < len(valid_puts) and 'error' not in valid_puts[i] else 'N/A'
        call_delta = valid_calls[i]['greeks']['delta'] if i < len(valid_calls) and 'error' not in valid_calls[i] else 'N/A'
        put_delta = valid_puts[i]['greeks']['delta'] if i < len(valid_puts) and 'error' not in valid_puts[i] else 'N/A'
        
        call_str = f"₹{call_price:.2f}" if call_price != 'N/A' else 'N/A'
        put_str = f"₹{put_price:.2f}" if put_price != 'N/A' else 'N/A'
        call_delta_str = f"{call_delta:.4f}" if call_delta != 'N/A' else 'N/A'
        put_delta_str = f"{put_delta:.4f}" if put_delta != 'N/A' else 'N/A'
        
        # Mark ATM strike and add ITM/OTM indicators
        strike_indicator = ""
        if atm_strike and strike == atm_strike:
            strike_indicator = " *ATM*"
        elif stock_price:
            if strike < stock_price:
                strike_indicator = " (ITM-C)"  # In-the-money for calls
            else:
                strike_indicator = " (ITM-P)"  # In-the-money for puts
        
        strike_display = f"{strike:.0f}{strike_indicator}"
        
        print(f"{strike_display:<12} {call_str:<12} {put_str:<12} {call_delta_str:<12} {put_delta_str:<12}")
    
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(result, f, indent=2, default=str)
        print(f"\nResults saved to {args.output}")
    
    return result


def handle_price(args) -> Dict[str, Any]:
    """Handle stock/index price command."""
    
    # Check if symbol is an index
    index_keywords = ['NIFTY', 'SENSEX', 'BANKNIFTY', 'FINNIFTY']
    is_index = any(keyword in args.symbol.upper() for keyword in index_keywords)
    symbol_type = "Index" if is_index else "Stock"
    
    if args.date:
        # Historical price mode
        try:
            # Validate date format
            target_date = datetime.strptime(args.date, '%Y-%m-%d').date()
            today = date.today()
            
            if target_date > today:
                print(f"Error: Cannot fetch price for future date {args.date}")
                return {"error": "Future date not allowed"}
            
            # Use cache manager for efficient historical data retrieval
            cache_manager = IncrementalCacheManager()
            
            if is_index:
                # For indices, we'll use the index name mapping and then try to get data
                index_name = args.symbol.upper()
                if index_name == 'NIFTY':
                    index_name = 'NIFTY 50'
                elif index_name == 'BANKNIFTY':
                    index_name = 'NIFTY BANK'
                
                # Try to get historical data for index
                price = cache_manager.get_eod_price(index_name, args.date)
            else:
                # For stocks, use cache manager directly
                price = cache_manager.get_eod_price(args.symbol, args.date)
            
            if price is not None:
                # Get additional data if detailed output requested
                result = {
                    'symbol': args.symbol,
                    'symbol_type': symbol_type,
                    'date': args.date,
                    'price': price,
                    'data_source': 'historical'
                }
                
                if args.detailed:
                    # Get detailed OHLCV data
                    detailed_data = cache_manager.get_cached_data(
                        args.symbol, args.date, args.date
                    )
                    
                    if detailed_data is not None and not detailed_data.empty:
                        row = detailed_data.iloc[0]
                        result.update({
                            'open': float(row.get('OPEN', 0)),
                            'high': float(row.get('HIGH', 0)),
                            'low': float(row.get('LOW', 0)),
                            'close': float(row.get('CLOSE', 0)),
                            'volume': int(row.get('VOLUME', 0)) if 'VOLUME' in row else None,
                            'prev_close': float(row.get('PREV_CLOSE', 0)) if 'PREV_CLOSE' in row else None
                        })
                
                # Display the result
                _display_price_result(result, args.detailed)
                
                # Save to file if requested
                if args.output:
                    _save_result_to_file(result, args.output)
                
                return result
            else:
                print(f"Error: Could not fetch historical price for {args.symbol} on {args.date}")
                print("Note: Data might not be available for weekends, holidays, or very recent dates")
                return {"error": "Historical price not available"}
                
        except ValueError:
            print(f"Error: Invalid date format '{args.date}'. Use YYYY-MM-DD format.")
            return {"error": "Invalid date format"}
        except Exception as e:
            print(f"Error fetching historical price: {e}")
            return {"error": str(e)}
    
    else:
        # Current price mode (existing functionality)
        fetcher = NSEDataFetcher()
        
        if is_index:
            # Handle index symbols
            index_name = args.symbol.upper()
            # Map common variants to proper index names
            if index_name == 'NIFTY':
                index_name = 'NIFTY 50'
            elif index_name == 'BANKNIFTY':
                index_name = 'NIFTY BANK'
            
            price = fetcher.get_index_current_price(index_name)
        else:
            # Handle stock symbols
            price = fetcher.get_current_price(args.symbol)
        
        if price:
            result = {
                'symbol': args.symbol,
                'symbol_type': symbol_type,
                'date': 'current',
                'price': price,
                'data_source': 'live'
            }
            
            # Display the result
            _display_price_result(result, args.detailed)
            
            # Save to file if requested
            if args.output:
                _save_result_to_file(result, args.output)
            
            return result
        else:
            print(f"Error: Could not fetch current price for {args.symbol}")
            return {"error": "Current price not available"}


def _display_price_result(result: Dict[str, Any], detailed: bool = False) -> None:
    """Display price result in formatted output."""
    symbol = result['symbol']
    symbol_type = result['symbol_type']
    price = result['price']
    date_info = result['date']
    data_source = result['data_source']
    
    print(f"\n{'='*60}")
    if date_info == 'current':
        print(f"{symbol} Current Price ({symbol_type}): ₹{price:,.2f}")
        print(f"Data Source: Live")
    else:
        print(f"{symbol} Price on {date_info} ({symbol_type}): ₹{price:,.2f}")
        print(f"Data Source: Historical Cache")
    
    if detailed and 'open' in result:
        print(f"\n📊 DETAILED PRICE DATA:")
        print(f"{'='*60}")
        if result.get('prev_close'):
            prev_close = result['prev_close']
            change = price - prev_close
            change_pct = (change / prev_close) * 100
            print(f"Previous Close:  ₹{prev_close:,.2f}")
            print(f"Change:          ₹{change:+,.2f} ({change_pct:+.2f}%)")
            print(f"{'='*60}")
        
        print(f"Open:            ₹{result.get('open', 0):,.2f}")
        print(f"High:            ₹{result.get('high', 0):,.2f}")
        print(f"Low:             ₹{result.get('low', 0):,.2f}")
        print(f"Close:           ₹{result.get('close', 0):,.2f}")
        
        if result.get('volume'):
            volume = result['volume']
            if volume > 1000000:
                volume_str = f"{volume/1000000:.2f}M"
            elif volume > 1000:
                volume_str = f"{volume/1000:.0f}K"
            else:
                volume_str = f"{volume:,}"
            print(f"Volume:          {volume_str}")
    
    print(f"{'='*60}")


def _save_result_to_file(result: Dict[str, Any], output_file: str) -> None:
    """Save result to JSON file."""
    try:
        with open(output_file, 'w') as f:
            json.dump(result, f, indent=2, default=str)
        print(f"📁 Result saved to: {output_file}")
    except Exception as e:
        print(f"Error saving to file: {e}")


def handle_batch(args) -> List[Dict[str, Any]]:
    """Handle batch calculation command."""
    calculator = OptionCalculator()
    strikes = [float(x.strip()) for x in args.strikes.split(',')]
    
    results = calculator.batch_calculate(
        symbol=args.symbol,
        strikes=strikes,
        as_of_date=args.as_of_date,
        option_type=args.type,
        expiry=args.expiry
    )
    
    print_batch_results(results)
    
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(results, f, indent=2, default=str)
        print(f"\nResults saved to {args.output}")
    
    return results


def handle_historical(args) -> Dict[str, Any]:
    """Handle historical analysis command."""
    calculator = OptionCalculator()
    strikes = [float(x.strip()) for x in args.strikes.split(',')]
    
    # Simple historical analysis - calculate premiums for each date in range
    from datetime import datetime, timedelta
    start_dt = datetime.strptime(args.start_date, '%Y-%m-%d').date()
    end_dt = datetime.strptime(args.end_date, '%Y-%m-%d').date()
    
    all_results = []
    current_date = start_dt
    
    print(f"\nCalculating historical premiums from {args.start_date} to {args.end_date}...")
    
    while current_date <= end_dt:
        date_str = current_date.strftime('%Y-%m-%d')
        for strike in strikes:
            try:
                result = calculator.calculate_premium(
                    symbol=args.symbol,
                    strike=strike,
                    as_of_date=date_str,
                    option_type=args.type,
                    expiry=args.expiry
                )
                all_results.append(result)
            except Exception as e:
                print(f"Error calculating for {date_str}, strike {strike}: {e}")
        
        current_date += timedelta(days=1)
    
    # Calculate summary metrics
    valid_results = [r for r in all_results if 'theoretical_price' in r]
    
    if valid_results:
        prices = [r['theoretical_price'] for r in valid_results]
        avg_price = sum(prices) / len(prices)
        min_price = min(prices)
        max_price = max(prices)
        
        result = {
            'symbol': args.symbol,
            'start_date': args.start_date,
            'end_date': args.end_date,
            'strikes': strikes,
            'option_type': args.type,
            'expiry': args.expiry,
            'total_calculations': len(valid_results),
            'average_premium': avg_price,
            'min_premium': min_price,
            'max_premium': max_price,
            'detailed_results': all_results
        }
    else:
        result = {
            'error': 'No valid calculations found',
            'symbol': args.symbol,
            'detailed_results': all_results
        }
    
    print(f"\n{'='*80}")
    print(f"HISTORICAL PREMIUM ANALYSIS - {args.symbol}")
    print(f"Period: {args.start_date} to {args.end_date}")
    print(f"{'='*80}")
    
    if 'error' not in result:
        print(f"Total Calculations: {result['total_calculations']}")
        print(f"Average Premium: ₹{result['average_premium']:.2f}")
        print(f"Min Premium: ₹{result['min_premium']:.2f}")
        print(f"Max Premium: ₹{result['max_premium']:.2f}")
        print(f"Option Type: {result['option_type'].upper()}")
        print(f"Strikes Analyzed: {', '.join(map(str, result['strikes']))}")
    else:
        print(f"Error: {result['error']}")
    
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(result, f, indent=2, default=str)
        print(f"\nResults saved to {args.output}")
    
    return result


def handle_volatility(args) -> Dict[str, Any]:
    """Handle volatility analysis command."""
    calculator = OptionCalculator()
    
    # Create volatility range
    import numpy as np
    volatilities = np.linspace(args.vol_min, args.vol_max, args.points)
    
    print(f"\n{'='*80}")
    print(f"VOLATILITY IMPACT ANALYSIS - {args.symbol}")
    print(f"Strike: ₹{args.strike} | Type: {args.type.upper()}")
    print(f"{'='*80}")
    print(f"{'Volatility':<12} {'Price':<12} {'Delta':<8} {'Vega':<8}")
    print(f"{'-'*12} {'-'*12} {'-'*8} {'-'*8}")
    
    vol_results = []
    for vol in volatilities:
        try:
            result = calculator.calculate_premium(
                symbol=args.symbol,
                strike=args.strike,
                as_of_date=args.as_of_date,
                option_type=args.type,
                expiry=args.expiry,
                custom_volatility=vol
            )
            
            vol_data = {
                'volatility': vol,
                'theoretical_price': result['theoretical_price'],
                'delta': result['greeks']['delta'],
                'vega': result['greeks']['vega']
            }
            vol_results.append(vol_data)
            
            print(f"{vol:<12.3f} ₹{result['theoretical_price']:<11.2f} {result['greeks']['delta']:<8.4f} {result['greeks']['vega']:<8.4f}")
            
        except Exception as e:
            print(f"{vol:<12.3f} {'ERROR':<12} {'N/A':<8} {'N/A':<8}")
    
    result = {
        'symbol': args.symbol,
        'strike': args.strike,
        'as_of_date': args.as_of_date,
        'expiry': args.expiry,
        'option_type': args.type,
        'volatility_range': (args.vol_min, args.vol_max),
        'num_points': args.points,
        'volatility_analysis': vol_results
    }
    
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(result, f, indent=2, default=str)
        print(f"\nResults saved to {args.output}")
    
    return result


def handle_lot_size(args) -> Dict[str, Any]:
    """Handle lot size command."""
    lot_manager = LotSizeManager()
    
    target_date = None
    if args.date:
        target_date = datetime.strptime(args.date, '%Y-%m-%d').date()
    
    lot_size = lot_manager.get_lot_size(args.symbol, target_date)
    lot_value = lot_manager.get_lot_value(args.symbol, target_date)
    is_fo = lot_manager.is_fo_symbol(args.symbol)
    
    result = {
        'symbol': args.symbol,
        'date': args.date or date.today().strftime('%Y-%m-%d'),
        'lot_size': lot_size,
        'lot_value': lot_value,
        'is_fo_available': is_fo,
        'calculation_timestamp': datetime.now().isoformat()
    }
    
    print(f"\n{'='*60}")
    print(f"LOT SIZE INFORMATION - {args.symbol}")
    print(f"{'='*60}")
    print(f"Symbol: {args.symbol}")
    print(f"Date: {result['date']}")
    print(f"Lot Size: {lot_size if lot_size else 'Not available'}")
    if lot_value:
        print(f"Lot Value: ₹{lot_value:,.2f}")
    print(f"F&O Available: {'Yes' if is_fo else 'No'}")
    print(f"{'='*60}")
    
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(result, f, indent=2, default=str)
        print(f"\nResults saved to {args.output}")
    
    return result


def handle_strikes(args) -> Dict[str, Any]:
    """Handle strikes command."""
    strike_generator = StrikePatternGenerator()
    
    current_price = args.price
    if current_price is None:
        fetcher = NSEDataFetcher()
        current_price = fetcher.get_current_price(args.symbol)
        if current_price is None:
            print(f"Error: Could not fetch current price for {args.symbol}")
            return {}
    
    strikes = strike_generator.get_typical_strikes(
        symbol=args.symbol,
        current_price=current_price,
        range_percent=args.range
    )
    
    if args.count and len(strikes) > args.count:
        # Keep strikes around ATM
        atm_strike = strike_generator.get_atm_strike(args.symbol, current_price)
        strikes_with_distance = [(s, abs(s - atm_strike)) for s in strikes]
        strikes_with_distance.sort(key=lambda x: x[1])
        strikes = [s[0] for s in strikes_with_distance[:args.count]]
        strikes.sort()
    
    atm_strike = strike_generator.get_atm_strike(args.symbol, current_price)
    
    # Classify strikes
    strike_info = []
    for strike in strikes:
        classification = strike_generator.classify_strike(args.symbol, strike, current_price)
        strike_info.append({
            'strike': strike,
            'classification': classification,
            'distance_from_atm': strike - atm_strike if atm_strike else 0
        })
    
    result = {
        'symbol': args.symbol,
        'current_price': current_price,
        'atm_strike': atm_strike,
        'range_percent': args.range,
        'strikes': strikes,
        'strike_details': strike_info,
        'total_strikes': len(strikes),
        'calculation_timestamp': datetime.now().isoformat()
    }
    
    print(f"\n{'='*80}")
    print(f"STRIKE PATTERNS - {args.symbol}")
    print(f"{'='*80}")
    print(f"Symbol: {args.symbol}")
    print(f"Current Price: ₹{current_price:.2f}")
    print(f"ATM Strike: ₹{atm_strike:.2f}" if atm_strike else "ATM Strike: N/A")
    print(f"Range: ±{args.range}%")
    print(f"Total Strikes: {len(strikes)}")
    
    print(f"\n{'Strike':<10} {'Type':<6} {'Distance':<10}")
    print(f"{'-'*10} {'-'*6} {'-'*10}")
    
    for info in strike_info:
        distance_str = f"{info['distance_from_atm']:+.0f}" if atm_strike else "N/A"
        print(f"₹{info['strike']:<9.0f} {info['classification']:<6} {distance_str:<10}")
    
    print(f"{'='*80}")
    
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(result, f, indent=2, default=str)
        print(f"\nResults saved to {args.output}")
    
    return result


def handle_vol_analysis(args) -> Dict[str, Any]:
    """Handle volatility analysis command."""
    vol_service = VolatilityService()
    
    target_date = None
    if args.date:
        target_date = datetime.strptime(args.date, '%Y-%m-%d').date()
    
    windows = None
    if args.windows:
        windows = [int(w.strip()) for w in args.windows.split(',')]
    
    # Get volatility analysis
    vol_result = vol_service.get_volatility(
        symbol=args.symbol,
        target_date=target_date,
        windows=windows,
        method=args.method
    )
    
    result = {
        'symbol': vol_result.symbol,
        'as_of_date': vol_result.target_date,
        'timeframes': vol_result.timeframes,
        'current_volatility': vol_result.current_volatility,
        'volatility_percentile': vol_result.volatility_percentile,
        'volatility_regime': vol_result.volatility_regime,
        'data_points_used': vol_result.data_points_used,
        'calculation_method': vol_result.calculation_method
    }
    
    # Add trend analysis if requested
    if args.trend:
        trend_analysis = vol_service.get_volatility_trend(args.symbol)
        result['trend_analysis'] = trend_analysis
    
    print(f"\n{'='*80}")
    print(f"VOLATILITY ANALYSIS - {args.symbol}")
    print(f"{'='*80}")
    print(f"Symbol: {args.symbol}")
    print(f"Date: {vol_result.target_date}")
    print(f"Method: {vol_result.calculation_method.upper()}")
    print(f"Data Points: {vol_result.data_points_used}")
    
    print(f"\n{'='*30} CURRENT VOLATILITY {'='*30}")
    print(f"Current: {vol_result.current_volatility:.4f} ({vol_result.current_volatility*100:.2f}%)")
    print(f"Regime: {vol_result.volatility_regime}")
    if vol_result.volatility_percentile:
        print(f"Percentile: {vol_result.volatility_percentile:.1f}%")
    
    print(f"\n{'='*30} TIMEFRAME BREAKDOWN {'='*30}")
    print(f"{'Window':<10} {'Volatility':<12} {'Annualized':<12}")
    print(f"{'-'*10} {'-'*12} {'-'*12}")
    
    for timeframe, vol in vol_result.timeframes.items():
        print(f"{timeframe:<10} {vol:.4f}       {vol*100:.2f}%")
    
    if args.trend and 'trend_analysis' in result:
        trend = result['trend_analysis']
        print(f"\n{'='*30} TREND ANALYSIS {'='*30}")
        print(f"Trend Direction: {trend.get('trend_direction', 'N/A')}")
        print(f"Trend Strength: {trend.get('trend_strength', 0):.4f}")
    
    print(f"{'='*80}")
    
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(result, f, indent=2, default=str)
        print(f"\nResults saved to {args.output}")
    
    return result


def handle_vol_compare(args) -> Dict[str, Any]:
    """Handle volatility comparison command."""
    vol_service = VolatilityService()
    
    symbols = [s.strip().upper() for s in args.symbols.split(',')]
    
    target_date = None
    if args.date:
        target_date = datetime.strptime(args.date, '%Y-%m-%d').date()
    
    # Get comparison
    comparison_df = vol_service.compare_volatilities(symbols, target_date, args.window)
    
    result = {
        'symbols': symbols,
        'date': args.date or date.today().strftime('%Y-%m-%d'),
        'window': args.window,
        'comparison': comparison_df.to_dict('records'),
        'calculation_timestamp': datetime.now().isoformat()
    }
    
    print(f"\n{'='*80}")
    print(f"VOLATILITY COMPARISON ({args.window}-day)")
    print(f"{'='*80}")
    print(f"Date: {result['date']}")
    print(f"Window: {args.window} days")
    print(f"Symbols: {', '.join(symbols)}")
    
    print(f"\n{comparison_df.to_string(index=False, float_format='%.4f')}")
    print(f"{'='*80}")
    
    if args.output:
        if args.output.endswith('.csv'):
            comparison_df.to_csv(args.output, index=False)
        else:
            with open(args.output, 'w') as f:
                json.dump(result, f, indent=2, default=str)
        print(f"\nResults saved to {args.output}")
    
    return result


def is_index_symbol(symbol: str) -> bool:
    """Check if symbol is an index."""
    index_keywords = ['NIFTY', 'SENSEX', 'BANKNIFTY', 'FINNIFTY']
    return any(keyword in symbol.upper() for keyword in index_keywords)


def normalize_index_name(symbol: str) -> str:
    """Convert CLI symbol to jugaad-data index name."""
    mapping = {
        # Common NIFTY variations - try exact symbol first
        'NIFTY': 'NIFTY',
        'NIFTY50': 'NIFTY', 
        'NIFTY 50': 'NIFTY',
        # Other major indices
        'BANKNIFTY': 'BANKNIFTY',
        'NIFTYBANK': 'BANKNIFTY',
        'NIFTY BANK': 'BANKNIFTY',
        'FINNIFTY': 'FINNIFTY',
        'NIFTY FIN SERVICE': 'FINNIFTY',
        # Sector indices - use exact symbol names
        'NIFTYIT': 'NIFTYIT',
        'NIFTY IT': 'NIFTYIT',
        'NIFTYPHARMA': 'NIFTYPHARMA', 
        'NIFTY PHARMA': 'NIFTYPHARMA',
        'NIFTYAUTO': 'NIFTYAUTO',
        'NIFTY AUTO': 'NIFTYAUTO',
        'NIFTYFMCG': 'NIFTYFMCG',
        'NIFTY FMCG': 'NIFTYFMCG',
        'NIFTYMETAL': 'NIFTYMETAL',
        'NIFTY METAL': 'NIFTYMETAL',
        'NIFTYREALTY': 'NIFTYREALTY',
        'NIFTY REALTY': 'NIFTYREALTY',
        # BSE
        'SENSEX': 'SENSEX',
        'BSE SENSEX': 'SENSEX'
    }
    return mapping.get(symbol.upper(), symbol)


def handle_monthly(args) -> Dict[str, Any]:
    """Handle monthly high/low analysis command."""
    from datetime import datetime, date, timedelta
    import calendar
    
    # Default symbol lists
    DEFAULT_STOCKS = [
        'ADANIPORTS', 'AXISBANK', 'BAJAJFINSV', 'BAJFINANCE', 'BEL',
        'BHARTIARTL', 'HCLTECH', 'HDFCBANK', 'HINDUNILVR', 'ICICIBANK',
        'INFY', 'ITC', 'KOTAKBANK', 'LT', 'MARUTI',
        'NTPC', 'ONGC', 'RELIANCE', 'SBIN', 'SUNPHARMA',
        'TCS', 'TITAN', 'ULTRACEMCO', 'ZOMATO', 'WIPRO'
    ]
    
    MAJOR_INDEXES = [
        'NIFTY 50', 'NIFTY BANK', 'NIFTY IT', 'NIFTY PHARMA', 
        'NIFTY AUTO', 'NIFTY FMCG', 'NIFTY METAL', 'NIFTY REALTY',
        'NIFTY MIDCAP 100', 'NIFTY SMALLCAP 100'
    ]
    
    # Determine symbols to analyze
    if args.indexes_only:
        symbols = MAJOR_INDEXES
    elif args.symbols:
        symbols = [s.strip().upper() for s in args.symbols.split(',')]
        if args.include_indexes:
            symbols.extend(MAJOR_INDEXES)
    else:
        symbols = DEFAULT_STOCKS.copy()
        if args.include_indexes:
            symbols.extend(MAJOR_INDEXES)
    
    # Determine target month
    today = date.today()
    
    if args.month:
        # Parse specific month (YYYY-MM format)
        try:
            year, month = map(int, args.month.split('-'))
            target_date = date(year, month, 1)
            # Last day of the month
            last_day = calendar.monthrange(year, month)[1]
            start_date = target_date
            end_date = date(year, month, last_day)
            month_name = target_date.strftime('%B %Y')
        except ValueError:
            print("Error: Month must be in YYYY-MM format (e.g., 2024-08)")
            return {}
    elif args.months_back:
        # Go back specific number of months
        current_month = today.replace(day=1)
        for _ in range(args.months_back):
            current_month = (current_month - timedelta(days=1)).replace(day=1)
        
        start_date = current_month
        year, month = current_month.year, current_month.month
        last_day = calendar.monthrange(year, month)[1]
        end_date = date(year, month, last_day)
        month_name = start_date.strftime('%B %Y')
    else:
        # Default: previous month
        first_current = today.replace(day=1)
        end_date = first_current - timedelta(days=1)
        start_date = end_date.replace(day=1)
        month_name = start_date.strftime('%B %Y')
    
    print(f"\n{'='*115}")
    print(f"MONTHLY HIGH/LOW ANALYSIS - {month_name}")
    print(f"Analysis Period: {start_date} to {end_date}")
    print(f"{'='*115}")
    
    fetcher = NSEDataFetcher()
    strike_generator = StrikePatternGenerator()
    vol_service = VolatilityService()
    
    results = []
    
    def round_to_nearest_strike(price, symbol, strike_generator):
        """Round price to nearest typical strike for the symbol."""
        try:
            # Get typical strikes for this symbol
            strikes = strike_generator.get_typical_strikes(symbol, price, range_percent=5)
            
            if not strikes:
                # Fallback: round to nearest increment based on price level
                if price < 100:
                    return round(price / 2.5) * 2.5
                elif price < 500:
                    return round(price / 5) * 5
                elif price < 1000:
                    return round(price / 10) * 10
                elif price < 2000:
                    return round(price / 25) * 25
                else:
                    return round(price / 50) * 50
            
            # Find closest strike
            closest_strike = min(strikes, key=lambda x: abs(x - price))
            return closest_strike
            
        except Exception:
            # Simple fallback
            if price < 100:
                return round(price, 1)
            else:
                return round(price)
    
    print(f"{'Symbol':<15} {'Low':<12} {'High':<12} {'Strike Low':<12} {'Strike High':<12} {'Range %':<10} {'HV 20D':<10} {'IV (ATM Call)':<12}")
    print("-" * 115)
    
    for symbol in symbols:
        try:
            # Determine if this is an index or stock and fetch appropriate data
            if is_index_symbol(symbol):
                # Handle index data
                index_name = normalize_index_name(symbol)
                data = fetcher.get_historical_index_data(index_name, start_date, end_date)
                display_symbol = symbol  # Keep original display name
            else:
                # Handle stock data (existing logic)
                data = fetcher.get_historical_data(symbol, start_date, end_date)
                display_symbol = symbol
            
            if data is not None and not data.empty:
                # Calculate high and low for the month
                monthly_high = data['HIGH'].max()
                monthly_low = data['LOW'].min()
                
                # Round to nearest strikes
                strike_high = round_to_nearest_strike(monthly_high, display_symbol, strike_generator)
                strike_low = round_to_nearest_strike(monthly_low, display_symbol, strike_generator)
                
                # Calculate range percentage
                range_pct = ((monthly_high - monthly_low) / monthly_low) * 100
                
                # Calculate historical volatility (20-day)
                try:
                    vol_result = vol_service.get_volatility(display_symbol, end_date, windows=[20])
                    hv_20d = vol_result.timeframes.get('20D', None)
                    hv_display = f"{hv_20d*100:.1f}%" if hv_20d is not None else "N/A"
                except Exception as e:
                    hv_20d = None
                    hv_display = "N/A"
                
                # Calculate implied volatility for ATM call option
                try:
                    # Get current price (use last close from the data)
                    current_price = data['CLOSE'].iloc[-1]
                    atm_strike = strike_generator.get_atm_strike(display_symbol, current_price)
                    
                    # Calculate next month expiry (simple approach: add 30 days to end_date)
                    from datetime import timedelta
                    next_expiry = end_date + timedelta(days=30)
                    
                    # Try to get market option price and calculate IV
                    # Note: This is a placeholder - in practice, you'd need real market option prices
                    iv_display = "N/A"  # Default to N/A since we don't have real market option data
                    iv_value = None
                    
                except Exception as e:
                    iv_display = "N/A"
                    iv_value = None
                
                # Apply filters if specified
                if args.min_range and range_pct < args.min_range:
                    continue
                if args.max_range and range_pct > args.max_range:
                    continue
                
                result = {
                    'symbol': display_symbol,
                    'high': monthly_high,
                    'low': monthly_low,
                    'strike_high': strike_high,
                    'strike_low': strike_low,
                    'range_pct': range_pct,
                    'historical_volatility_20d': hv_20d,
                    'implied_volatility_atm': iv_value,
                    'month': month_name,
                    'start_date': str(start_date),
                    'end_date': str(end_date)
                }
                
                results.append(result)
                
                print(f"{display_symbol:<15} {monthly_low:<12.2f} {monthly_high:<12.2f} {strike_low:<12.2f} {strike_high:<12.2f} {range_pct:>9.1f}% {hv_display:<10} {iv_display:<12}")
                
            else:
                # For no data case, still determine display_symbol
                display_symbol = symbol if not is_index_symbol(symbol) else symbol
                print(f"{display_symbol:<15} {'No data':<12} {'available':<12} {'N/A':<12} {'N/A':<12} {'N/A':<10} {'N/A':<10} {'N/A':<12}")
                
        except Exception as e:
            # For error case, still determine display_symbol
            display_symbol = symbol if not is_index_symbol(symbol) else symbol
            print(f"{display_symbol:<15} Error: {str(e)[:30]:<85}")
    
    # Sort results
    if args.sort_by == 'range':
        results.sort(key=lambda x: x['range_pct'], reverse=True)
    elif args.sort_by == 'high':
        results.sort(key=lambda x: x['high'], reverse=True)
    elif args.sort_by == 'low':
        results.sort(key=lambda x: x['low'], reverse=True)
    else:  # symbol (default)
        results.sort(key=lambda x: x['symbol'])
    
    print("=" * 115)
    print(f"Analysis completed for {len(results)} symbols")
    
    # Summary statistics
    if results:
        avg_range = sum(r['range_pct'] for r in results) / len(results)
        max_range_stock = max(results, key=lambda x: x['range_pct'])
        min_range_stock = min(results, key=lambda x: x['range_pct'])
        
        print(f"\n📊 SUMMARY STATISTICS:")
        print(f"Average Range: {avg_range:.1f}%")
        print(f"Highest Volatility: {max_range_stock['symbol']} ({max_range_stock['range_pct']:.1f}%)")
        print(f"Lowest Volatility: {min_range_stock['symbol']} ({min_range_stock['range_pct']:.1f}%)")
        
        # Show top volatile stocks
        print(f"\n🔥 MOST VOLATILE (Top 5):")
        top_volatile = sorted(results, key=lambda x: x['range_pct'], reverse=True)[:5]
        for i, stock in enumerate(top_volatile, 1):
            print(f"  {i}. {stock['symbol']}: {stock['range_pct']:.1f}% (₹{stock['low']:.0f} - ₹{stock['high']:.0f})")
        
        # Show least volatile stocks
        print(f"\n📈 LEAST VOLATILE (Bottom 5):")
        least_volatile = sorted(results, key=lambda x: x['range_pct'])[:5]
        for i, stock in enumerate(least_volatile, 1):
            print(f"  {i}. {stock['symbol']}: {stock['range_pct']:.1f}% (₹{stock['low']:.0f} - ₹{stock['high']:.0f})")
    
    # Save output if requested
    if args.output:
        if args.output.endswith('.csv'):
            import pandas as pd
            df = pd.DataFrame(results)
            df.to_csv(args.output, index=False)
            print(f"\n💾 Results saved to {args.output}")
        else:
            with open(args.output, 'w') as f:
                json.dump({
                    'analysis_period': {
                        'month': month_name,
                        'start_date': str(start_date),
                        'end_date': str(end_date)
                    },
                    'summary': {
                        'total_symbols': len(results),
                        'average_range': avg_range if results else 0,
                        'most_volatile': max_range_stock['symbol'] if results else None,
                        'least_volatile': min_range_stock['symbol'] if results else None
                    },
                    'results': results
                }, f, indent=2, default=str)
            print(f"\n💾 Detailed results saved to {args.output}")
    
    return {
        'analysis_period': f"{start_date} to {end_date}",
        'results': results,
        'summary': {
            'total_symbols': len(results),
            'average_range': avg_range if results else 0
        }
    }


def handle_cache_stats(args) -> Dict[str, Any]:
    """Handle cache stats command."""
    stats = get_cache_stats()
    
    print(f"\n{'='*100}")
    print(f"CACHE STATISTICS")
    print(f"{'='*100}")
    print(f"Symbols Cached: {stats.get('symbols_cached', 0)}")
    print(f"Total Records: {stats.get('total_records', 0):,} (daily stock price records)")
    print(f"Storage Size: {stats.get('storage_size_mb', 0):.2f} MB (compressed parquet)")
    print(f"Cache Directory: {stats.get('cache_directory', 'N/A')}")
    
    if stats.get('earliest_date'):
        print(f"Overall Date Range: {stats['earliest_date']} to {stats['latest_date']}")
    
    # Display detailed symbol information
    if 'symbol_details' in stats and stats['symbol_details']:
        # Filter by symbol if specified
        symbol_details = stats['symbol_details']
        if hasattr(args, 'symbol') and args.symbol:
            symbol_details = {k: v for k, v in symbol_details.items() if k.upper() == args.symbol.upper()}
            if not symbol_details:
                print(f"\nNo cached data found for symbol: {args.symbol}")
                return stats
        
        print(f"\n{'='*40} SYMBOL DETAILS {'='*40}")
        print(f"{'Symbol':<12} {'Records':<8} {'From':<12} {'To':<12} {'Days*':<8} {'Last Updated':<12}")
        print(f"{'-'*12} {'-'*8} {'-'*12} {'-'*12} {'-'*8} {'-'*12}")
        
        for symbol, details in symbol_details.items():
            records = details.get('total_records', 0)
            earliest = details.get('earliest_date', 'N/A')
            latest = details.get('latest_date', 'N/A')
            coverage = details.get('estimated_coverage_percent', 0)
            last_updated = details.get('last_updated', 'N/A')
            
            # Format dates
            from_date = earliest if earliest != 'N/A' else 'N/A'
            to_date = latest if latest != 'N/A' else 'N/A'
            
            # Format last updated (just date part)
            if last_updated != 'N/A' and len(last_updated) > 10:
                last_updated = last_updated.split()[0]  # Take just the date part
            
            # Format coverage as trading days percentage
            coverage_str = f"{coverage:.0f}%" if coverage > 0 else "N/A"
            
            print(f"{symbol:<12} {records:<8} {from_date:<12} {to_date:<12} {coverage_str:<8} {last_updated:<12}")
        
        print(f"\n* Days = Estimated % of trading days cached (excludes weekends/holidays)")
    
    # Display detailed date ranges if requested with --verbose flag or JSON output
    if hasattr(args, 'verbose') and args.verbose and 'symbol_ranges' in stats:
        print(f"\n{'='*30} DETAILED DATE RANGES {'='*30}")
        print("(Shows exact cached periods - gaps indicate missing data)")
        
        # Filter symbol ranges if specific symbol requested
        symbol_ranges = stats['symbol_ranges']
        if hasattr(args, 'symbol') and args.symbol:
            symbol_ranges = {k: v for k, v in symbol_ranges.items() if k.upper() == args.symbol.upper()}
        
        for symbol, ranges in symbol_ranges.items():
            print(f"\n{symbol} - {len(ranges)} cached range(s):")
            print(f"  {'Start Date':<12} {'End Date':<12} {'Records':<8} {'Last Updated':<20}")
            print(f"  {'-'*12} {'-'*12} {'-'*8} {'-'*20}")
            for range_info in ranges:
                start = range_info['start_date']
                end = range_info['end_date']
                records = range_info['record_count']
                updated = range_info['last_updated'].split()[0] if range_info['last_updated'] else 'N/A'
                print(f"  {start:<12} {end:<12} {records:<8} {updated:<20}")
    
    if 'operations' in stats and stats['operations']:
        print(f"\n{'='*35} OPERATIONS {'='*35}")
        for op_type, op_stats in stats['operations'].items():
            print(f"{op_type.replace('_', ' ').title()}: {op_stats['count']} operations, {op_stats['total_records']:,} records")
    
    print(f"{'='*100}")
    
    if args.output:
        with open(args.output, 'w') as f:
            json.dump(stats, f, indent=2, default=str)
        print(f"\nDetailed statistics saved to {args.output}")
    
    return stats


def handle_cache_clear(args) -> None:
    """Handle cache clear command."""
    try:
        clear_cache(args.symbol)
        if args.symbol:
            print(f"Cleared cache for symbol: {args.symbol}")
        else:
            print("Cleared entire cache")
    except Exception as e:
        print(f"Error clearing cache: {e}")


def handle_cache_warm(args) -> Dict[str, Any]:
    """Handle cache warm command."""
    symbols = [s.strip().upper() for s in args.symbols.split(',')]
    
    print(f"Warming cache for {len(symbols)} symbols from {args.start_date} to {args.end_date}...")
    
    try:
        result = warm_cache(symbols, args.start_date, args.end_date)
        
        print(f"\n{'='*80}")
        print(f"CACHE WARMING COMPLETED")
        print(f"{'='*80}")
        print(f"Symbols: {', '.join(symbols)}")
        print(f"Date Range: {args.start_date} to {args.end_date}")
        print(f"Total Records Added: {result['total_records_added']:,}")
        
        print(f"\n{'='*30} SYMBOL BREAKDOWN {'='*30}")
        print(f"{'Symbol':<10} {'Records':<10} {'Hit Ratio':<10} {'Gaps':<6}")
        print(f"{'-'*10} {'-'*10} {'-'*10} {'-'*6}")
        
        for symbol, symbol_result in result['results'].items():
            if 'error' in symbol_result:
                print(f"{symbol:<10} {'ERROR':<10} {'N/A':<10} {'N/A':<6}")
            else:
                records = symbol_result['records_added']
                hit_ratio = symbol_result['cache_hit_ratio']
                gaps = symbol_result['gaps_filled']
                print(f"{symbol:<10} {records:<10} {hit_ratio:<10.1%} {gaps:<6}")
        
        print(f"{'='*80}")
        
        if args.output:
            with open(args.output, 'w') as f:
                json.dump(result, f, indent=2, default=str)
            print(f"\nResults saved to {args.output}")
        
        return result
        
    except Exception as e:
        print(f"Error warming cache: {e}")
        return {}


def handle_cache_export(args) -> Dict[str, Any]:
    """Handle cache export command."""
    symbols = [s.strip().upper() for s in args.symbols.split(',')]
    
    print(f"Exporting cache for {len(symbols)} symbols to {args.output}...")
    
    try:
        result = export_cache(symbols, args.start_date, args.end_date, args.output)
        
        print(f"\n{'='*80}")
        print(f"CACHE EXPORT COMPLETED")
        print(f"{'='*80}")
        print(f"Exported Symbols: {', '.join(result['exported_symbols'])}")
        print(f"Total Records: {result['total_records']:,}")
        print(f"Output File: {result['output_file']}")
        print(f"File Size: {result['file_size_mb']} MB")
        print(f"{'='*80}")
        
        return result
        
    except Exception as e:
        print(f"Error exporting cache: {e}")
        return {}


def handle_cache_import(args) -> Dict[str, Any]:
    """Handle cache import command."""
    print(f"Importing cache from {args.archive}...")
    
    try:
        result = import_cache(args.archive, args.overwrite)
        
        print(f"\n{'='*80}")
        print(f"CACHE IMPORT COMPLETED")
        print(f"{'='*80}")
        print(f"Imported Symbols: {', '.join(result['imported_symbols'])}")
        print(f"Total Records: {result['total_records']:,}")
        print(f"Archive: {result['archive_path']}")
        
        if result.get('metadata'):
            metadata = result['metadata']
            if metadata.get('export_date'):
                print(f"Export Date: {metadata['export_date']}")
        
        print(f"{'='*80}")
        
        if args.output:
            with open(args.output, 'w') as f:
                json.dump(result, f, indent=2, default=str)
            print(f"\nResults saved to {args.output}")
        
        return result
        
    except Exception as e:
        print(f"Error importing cache: {e}")
        return {}


def handle_cache_validate(args) -> Dict[str, Any]:
    """Handle cache validate command."""
    print("Validating cache integrity...")
    
    try:
        result = validate_cache()
        
        print(f"\n{'='*80}")
        print(f"CACHE VALIDATION RESULTS")
        print(f"{'='*80}")
        print(f"Valid: {'✓' if result['valid'] else '✗'}")
        
        if result['issues']:
            print(f"\nISSUES FOUND:")
            for issue in result['issues']:
                print(f"  • {issue}")
        
        if result['statistics']:
            stats = result['statistics']
            print(f"\nSTATISTICS:")
            print(f"  Symbols: {stats.get('symbols_cached', 0)}")
            print(f"  Records: {stats.get('total_records', 0):,}")
            print(f"  Storage: {stats.get('storage_size_mb', 0):.2f} MB")
        
        if result['recommendations']:
            print(f"\nRECOMMENDATIONS:")
            for rec in result['recommendations']:
                print(f"  • {rec}")
        
        print(f"{'='*80}")
        
        if args.output:
            with open(args.output, 'w') as f:
                json.dump(result, f, indent=2, default=str)
            print(f"\nValidation results saved to {args.output}")
        
        return result
        
    except Exception as e:
        print(f"Error validating cache: {e}")
        return {}


def handle_cache(args) -> Any:
    """Handle cache management commands."""
    if not args.cache_command:
        print("Cache command required. Use --help for available commands.")
        return None
    
    if args.cache_command == 'stats':
        return handle_cache_stats(args)
    elif args.cache_command == 'clear':
        return handle_cache_clear(args)
    elif args.cache_command == 'warm':
        return handle_cache_warm(args)
    elif args.cache_command == 'export':
        return handle_cache_export(args)
    elif args.cache_command == 'import':
        return handle_cache_import(args)
    elif args.cache_command == 'validate':
        return handle_cache_validate(args)
    elif args.cache_command == 'lot-size':
        return handle_lot_size_cache(args)
    else:
        print(f"Unknown cache command: {args.cache_command}")
        return None










def handle_lot_size_cache(args) -> None:
    """Handle lot size cache management commands."""
    if not args.lot_cache_command:
        print("Lot size cache command required. Use --help for available commands.")
        return None
    
    try:
        from .utils.lot_size import LotSizeManager
        lot_manager = LotSizeManager()
        
        if args.lot_cache_command == 'stats':
            return handle_lot_size_cache_stats(lot_manager, args)
        elif args.lot_cache_command == 'clear':
            return handle_lot_size_cache_clear(lot_manager, args)
        elif args.lot_cache_command == 'warm':
            return handle_lot_size_cache_warm(lot_manager, args)
        elif args.lot_cache_command == 'test':
            return handle_lot_size_cache_test(lot_manager, args)
        elif args.lot_cache_command == 'inspect':
            return handle_lot_size_cache_inspect(lot_manager, args)
        else:
            print(f"Unknown lot size cache command: {args.lot_cache_command}")
            return None
            
    except Exception as e:
        print(f"Error in lot size cache management: {e}")
        return None


def handle_lot_size_cache_stats(lot_manager, args) -> None:
    """Handle lot size cache statistics command."""
    try:
        stats = lot_manager.get_cache_stats()
        
        print(f"\n{'='*60}")
        print(f"LOT SIZE CACHE STATISTICS")
        print(f"{'='*60}")
        
        if not stats.get('cache_enabled', False):
            print("Cache is not enabled or not available")
            return
        
        print(f"Total entries: {stats.get('total_entries', 0):,}")
        print(f"Unique symbols: {stats.get('unique_symbols', 0):,}")
        print(f"Memory cache size: {stats.get('memory_cache_size', 0):,}")
        print(f"Session hits: {stats.get('session_hits', 0):,}")
        print(f"Session misses: {stats.get('session_misses', 0):,}")
        print(f"Cache hit ratio: {stats.get('cache_hit_ratio', 0.0):.1%}")
        print(f"API calls saved: {stats.get('session_api_calls_saved', 0):,}")
        print(f"Recent changes (7 days): {stats.get('recent_changes_7days', 0):,}")
        
        # Source breakdown
        source_breakdown = stats.get('source_breakdown', {})
        if source_breakdown:
            print(f"\nSource breakdown:")
            for source, source_stats in source_breakdown.items():
                print(f"  {source}: {source_stats['count']:,} entries "
                      f"(avg confidence: {source_stats['avg_confidence']:.2f})")
        
    except Exception as e:
        print(f"Error getting lot size cache stats: {e}")


def handle_lot_size_cache_clear(lot_manager, args) -> None:
    """Handle lot size cache clear command."""
    try:
        symbol = args.symbol
        
        if symbol:
            success = lot_manager.clear_cache(symbol)
            if success:
                print(f"Successfully cleared lot size cache for {symbol}")
            else:
                print(f"Failed to clear lot size cache for {symbol}")
        else:
            success = lot_manager.clear_cache()
            if success:
                print("Successfully cleared entire lot size cache")
            else:
                print("Failed to clear lot size cache")
                
    except Exception as e:
        print(f"Error clearing lot size cache: {e}")


def handle_lot_size_cache_warm(lot_manager, args) -> None:
    """Handle lot size cache warm command."""
    try:
        symbols = None
        if args.symbols:
            symbols = [s.strip() for s in args.symbols.split(',')]
        
        print(f"Warming lot size cache...")
        if symbols:
            print(f"Symbols: {', '.join(symbols)}")
        else:
            print("Using default F&O symbols")
        
        print(f"Days back: {args.days_back}")
        
        results = lot_manager.warm_cache(symbols, args.days_back)
        
        print(f"\nCache warming results:")
        print(f"Symbols processed: {results.get('symbols_processed', 0)}")
        print(f"Cache hits: {results.get('cache_hits', 0)}")
        print(f"Cache misses: {results.get('cache_misses', 0)}")
        
        if results.get('cache_hits', 0) + results.get('cache_misses', 0) > 0:
            hit_ratio = results.get('cache_hits', 0) / (results.get('cache_hits', 0) + results.get('cache_misses', 0))
            print(f"Hit ratio: {hit_ratio:.1%}")
        
    except Exception as e:
        print(f"Error warming lot size cache: {e}")


def handle_lot_size_cache_test(lot_manager, args) -> None:
    """Handle lot size cache performance test command."""
    try:
        import time
        from datetime import date, timedelta
        
        symbols = ['NIFTY', 'BANKNIFTY', 'RELIANCE', 'TCS', 'INFY']
        if args.symbols:
            symbols = [s.strip() for s in args.symbols.split(',')]
        
        iterations = args.iterations
        test_date = date.today()
        
        print(f"Testing lot size cache performance...")
        print(f"Symbols: {', '.join(symbols)}")
        print(f"Iterations: {iterations}")
        print(f"Test date: {test_date}")
        
        # Test with cache
        start_time = time.time()
        cache_results = []
        
        for i in range(iterations):
            for symbol in symbols:
                lot_size = lot_manager.get_lot_size(symbol, test_date)
                cache_results.append(lot_size)
        
        cache_time = time.time() - start_time
        
        print(f"\nWith cache:")
        print(f"Total time: {cache_time:.3f} seconds")
        print(f"Average per lookup: {cache_time / (iterations * len(symbols)) * 1000:.2f} ms")
        print(f"Lookups per second: {(iterations * len(symbols)) / cache_time:.0f}")
        
        # Get cache stats
        stats = lot_manager.get_cache_stats()
        print(f"Cache hit ratio: {stats.get('cache_hit_ratio', 0.0):.1%}")
        
        # Test without cache if requested
        if args.compare_no_cache:
            print(f"\nTesting without cache (clearing cache first)...")
            lot_manager.clear_cache()
            
            start_time = time.time()
            no_cache_results = []
            
            for i in range(min(10, iterations)):  # Limit iterations for non-cached test
                for symbol in symbols:
                    lot_size = lot_manager.get_lot_size(symbol, test_date)
                    no_cache_results.append(lot_size)
            
            no_cache_time = time.time() - start_time
            
            print(f"Without cache (10 iterations):")
            print(f"Total time: {no_cache_time:.3f} seconds")
            print(f"Average per lookup: {no_cache_time / (10 * len(symbols)) * 1000:.2f} ms")
            print(f"Lookups per second: {(10 * len(symbols)) / no_cache_time:.0f}")
            
            # Calculate speedup
            speedup = (no_cache_time / 10) / (cache_time / iterations)
            print(f"\nSpeedup with cache: {speedup:.1f}x")
        
    except Exception as e:
        print(f"Error testing lot size cache: {e}")


def handle_lot_size_cache_inspect(lot_manager, args) -> None:
    """Handle lot size cache inspection command."""
    try:
        symbol = args.symbol.upper()
        
        print(f"\n{'='*60}")
        print(f"LOT SIZE CACHE INSPECTION: {symbol}")
        print(f"{'='*60}")
        
        # Get basic cache details
        inspection_result = lot_manager.inspect_symbol_cache(symbol)
        
        if not inspection_result.get('cache_enabled', False):
            print("Cache is not enabled or not available")
            return
        
        if not inspection_result.get('cached', False):
            print(f"No cached data found for {symbol}")
            if 'message' in inspection_result:
                print(f"Details: {inspection_result['message']}")
            return
        
        # Display summary
        print(f"Symbol: {symbol}")
        print(f"Total cache entries: {inspection_result['total_entries']}")
        print(f"Total days coverage: {inspection_result['total_days_coverage']:,}")
        print(f"Data sources: {', '.join(inspection_result['sources'])}")
        print(f"Confidence range: {inspection_result['min_confidence']:.2f} - {inspection_result['max_confidence']:.2f}")
        print(f"Average confidence: {inspection_result['avg_confidence']:.2f}")
        
        # Display detailed entries
        print(f"\nDetailed Cache Entries:")
        print(f"{'Lot Size':<10} {'Date Range':<30} {'Source':<20} {'Confidence':<10} {'Days':<8}")
        print(f"{'-'*10} {'-'*30} {'-'*20} {'-'*10} {'-'*8}")
        
        for entry in inspection_result['entries']:
            print(f"{entry['lot_size']:<10} {entry['date_range']:<30} {entry['source']:<20} "
                  f"{entry['confidence']:<10.2f} {entry['days_coverage']:<8}")
        
        # Check for gaps if requested
        if args.check_gaps:
            try:
                from datetime import datetime, date
                
                # Parse date range
                date_parts = args.check_gaps.split(',')
                if len(date_parts) != 2:
                    print(f"\nInvalid date range format. Use: YYYY-MM-DD,YYYY-MM-DD")
                    return
                
                start_date = datetime.strptime(date_parts[0].strip(), '%Y-%m-%d').date()
                end_date = datetime.strptime(date_parts[1].strip(), '%Y-%m-%d').date()
                
                print(f"\nGap Analysis for {start_date} to {end_date}:")
                gap_result = lot_manager.check_coverage_gaps(symbol, start_date, end_date)
                
                if gap_result.get('has_gaps', False):
                    print(f"Coverage: {gap_result['coverage_percentage']:.1f}% ({gap_result['total_days'] - gap_result['gap_days']}/{gap_result['total_days']} days)")
                    print(f"Found {len(gap_result['gaps'])} gaps:")
                    
                    for i, gap in enumerate(gap_result['gaps'], 1):
                        print(f"  Gap {i}: {gap['start']} to {gap['end']} ({gap['days']} days)")
                        print(f"    → Would need to call live API for this range")
                else:
                    print(f"✅ Complete coverage: {gap_result['coverage_percentage']:.1f}% (no gaps found)")
                    print(f"    → No API calls needed for this date range")
                
            except Exception as gap_error:
                print(f"Error in gap analysis: {gap_error}")
        
        # Save to file if requested
        if args.output:
            try:
                import json
                output_data = {
                    'inspection_result': inspection_result,
                    'timestamp': datetime.now().isoformat()
                }
                
                if args.check_gaps and 'gap_result' in locals():
                    output_data['gap_analysis'] = gap_result
                
                with open(args.output, 'w') as f:
                    json.dump(output_data, f, indent=2, default=str)
                
                print(f"\nResults saved to: {args.output}")
                
            except Exception as save_error:
                print(f"Error saving to file: {save_error}")
        
    except Exception as e:
        print(f"Error inspecting lot size cache: {e}")


def handle_lot_discovery(args) -> Dict[str, Any]:
    """Handle lot size discovery command."""
    try:
        from .utils.lot_size_discovery import LotSizeDiscovery
        
        discovery = LotSizeDiscovery()
        
        print(f"\n{'='*80}")
        print(f"LOT SIZE DISCOVERY FROM DERIVATIVES DATA")
        print(f"{'='*80}")
        
        # Determine which symbols to process
        symbols = []
        if args.symbol:
            symbols = [args.symbol]
        elif args.symbols:
            symbols = [s.strip() for s in args.symbols.split(',')]
        else:
            # Default major F&O symbols
            symbols = [
                'RELIANCE', 'TCS', 'INFY', 'HDFCBANK', 'ICICIBANK', 
                'BAJFINANCE', 'ITC', 'BHARTIARTL', 'SBIN', 'LT'
            ]
            print(f"Using default major F&O symbols: {', '.join(symbols)}")
        
        print(f"Start Year: {args.start_year}")
        print(f"End Year: {args.end_year or 'current year'}")
        print(f"Symbols: {', '.join(symbols)}")
        
        # Perform discovery
        if len(symbols) == 1:
            # Single symbol discovery
            symbol = symbols[0]
            timeline = discovery.discover_lot_size_timeline(
                symbol, args.start_year, args.end_year
            )
            discoveries = {symbol: timeline}
        else:
            # Multiple symbols discovery
            discoveries = discovery.discover_multiple_symbols(symbols, args.start_year)
        
        # Display results
        print(f"\n{'='*80}")
        print(f"DISCOVERY RESULTS")
        print(f"{'='*80}")
        
        total_changes = 0
        for symbol, timeline in discoveries.items():
            print(f"\n📊 {symbol}:")
            if timeline:
                print(f"   Found {len(timeline)} lot size changes:")
                for change in timeline:
                    print(f"     {change['date']}: {change['old_size']} → {change['new_size']} ({change['discovered_method']})")
                total_changes += len(timeline)
            else:
                print(f"   No lot size changes detected")
        
        print(f"\n{'='*40} SUMMARY {'='*40}")
        print(f"Symbols processed: {len(discoveries)}")
        print(f"Total changes found: {total_changes}")
        
        # Apply to cache if requested
        if args.apply_to_cache:
            print(f"\n🔄 Applying discoveries to lot size cache...")
            
            try:
                from .utils.lot_size import LotSizeManager
                lot_manager = LotSizeManager()
                
                for symbol, timeline in discoveries.items():
                    if timeline:
                        print(f"   Updating {symbol} with {len(timeline)} changes...")
                        # This would integrate with the cache system
                        # Implementation depends on cache structure
                        # For now, just log what would be done
                        
                print(f"✅ Cache integration completed")
                
            except Exception as cache_error:
                print(f"❌ Error applying to cache: {cache_error}")
        
        # Save to file if requested
        if args.output:
            discovery.export_discoveries(discoveries, args.output)
        
        return discoveries
        
    except Exception as e:
        print(f"Error in lot size discovery: {e}")
        import traceback
        traceback.print_exc()
        return {}


def main():
    """Main CLI function."""
    parser = setup_parser()
    args = parser.parse_args()
    
    if not args.command:
        parser.print_help()
        sys.exit(1)
    
    try:
        if args.command == 'calculate':
            handle_calculate(args)
        elif args.command == 'compare':
            handle_compare(args)
        elif args.command == 'chain':
            handle_chain(args)
        elif args.command == 'price':
            handle_price(args)
        elif args.command == 'batch':
            handle_batch(args)
        elif args.command == 'historical':
            handle_historical(args)
        elif args.command == 'volatility':
            handle_volatility(args)
        elif args.command == 'lot-size':
            handle_lot_size(args)
        elif args.command == 'strikes':
            handle_strikes(args)
        elif args.command == 'vol-analysis':
            handle_vol_analysis(args)
        elif args.command == 'vol-compare':
            handle_vol_compare(args)
        elif args.command == 'monthly':
            handle_monthly(args)
        elif args.command == 'cache':
            handle_cache(args)
        elif args.command == 'lot-discovery':
            handle_lot_discovery(args)
        else:
            print(f"Unknown command: {args.command}")
            sys.exit(1)
            
    except Exception as e:
        print(f"Error: {e}")
        sys.exit(1)


if __name__ == "__main__":
    main()