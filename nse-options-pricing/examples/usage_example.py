#!/usr/bin/env python3
"""
NSE Options Pricing - Usage Examples

This file demonstrates how to use the NSE options pricing library
to calculate option premiums, compare with market prices, and perform analysis.
"""

import sys
import os
from datetime import datetime, date, timedelta

# Add parent directory to path to import our modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.option_calculator import OptionCalculator
from src.comparator import OptionPriceComparator
from src.data_fetcher import NSEDataFetcher
from src.volatility import VolatilityCalculator
from src.black_scholes import BlackScholesModel


def example_1_basic_calculation():
    """Example 1: Basic option premium calculation."""
    print("="*80)
    print("EXAMPLE 1: Basic Option Premium Calculation")
    print("="*80)
    
    try:
        calculator = OptionCalculator()
        
        # Calculate call option premium
        result = calculator.calculate_premium(
            symbol="RELIANCE",
            strike=2500,
            as_of_date="2024-02-15",
            option_type="call",
            expiry="2024-02-29"
        )
        
        print(f"Symbol: {result['symbol']}")
        print(f"Strike: ₹{result['strike']}")
        print(f"Stock Price: ₹{result['stock_price']:.2f}")
        print(f"Theoretical Call Premium: ₹{result['theoretical_price']:.4f}")
        print(f"Volatility Used: {result['volatility']:.4f} ({result['volatility']*100:.2f}%)")
        print(f"Time to Expiry: {result['time_to_expiry_days']} days")
        print(f"Delta: {result['greeks']['delta']:.4f}")
        print(f"Gamma: {result['greeks']['gamma']:.4f}")
        print(f"Theta: {result['greeks']['theta']:.4f}")
        print(f"Vega: {result['greeks']['vega']:.4f}")
        
    except Exception as e:
        print(f"Error in basic calculation: {e}")
        print("Note: This might fail if jugaad-data cannot fetch live data")


def example_2_batch_calculation():
    """Example 2: Batch calculation for multiple strikes."""
    print("\n" + "="*80)
    print("EXAMPLE 2: Batch Calculation for Multiple Strikes")
    print("="*80)
    
    try:
        calculator = OptionCalculator()
        
        # Calculate for multiple strikes
        strikes = [2400, 2450, 2500, 2550, 2600]
        results = calculator.batch_calculate(
            symbol="RELIANCE",
            strikes=strikes,
            as_of_date="2024-02-15",
            option_type="call",
            expiry="2024-02-29"
        )
        
        print(f"{'Strike':<10} {'Premium':<12} {'Delta':<8} {'Gamma':<8}")
        print("-" * 40)
        
        for result in results:
            if 'error' not in result:
                print(f"{result['strike']:<10.0f} "
                      f"₹{result['theoretical_price']:<11.4f} "
                      f"{result['greeks']['delta']:<8.4f} "
                      f"{result['greeks']['gamma']:<8.4f}")
            else:
                print(f"{result['strike']:<10.0f} ERROR")
                
    except Exception as e:
        print(f"Error in batch calculation: {e}")


def example_3_straddle_calculation():
    """Example 3: Straddle (call + put) calculation."""
    print("\n" + "="*80)
    print("EXAMPLE 3: Straddle (Call + Put) Calculation")
    print("="*80)
    
    try:
        calculator = OptionCalculator()
        
        # Calculate straddle
        result = calculator.calculate_straddle(
            symbol="RELIANCE",
            strike=2500,
            as_of_date="2024-02-15",
            expiry="2024-02-29"
        )
        
        call_premium = result['call_result']['theoretical_price']
        put_premium = result['put_result']['theoretical_price']
        straddle_premium = result['straddle_theoretical']
        
        print(f"Stock: {result['symbol']}")
        print(f"Strike: ₹{result['strike']}")
        print(f"Call Premium: ₹{call_premium:.4f}")
        print(f"Put Premium: ₹{put_premium:.4f}")
        print(f"Straddle Premium: ₹{straddle_premium:.4f}")
        
        # Calculate breakeven points
        stock_price = result['call_result']['stock_price']
        upper_breakeven = result['strike'] + straddle_premium
        lower_breakeven = result['strike'] - straddle_premium
        
        print(f"\nBreakeven Analysis:")
        print(f"Current Stock Price: ₹{stock_price:.2f}")
        print(f"Upper Breakeven: ₹{upper_breakeven:.2f}")
        print(f"Lower Breakeven: ₹{lower_breakeven:.2f}")
        
    except Exception as e:
        print(f"Error in straddle calculation: {e}")


def example_4_implied_volatility():
    """Example 4: Calculate implied volatility from market price."""
    print("\n" + "="*80)
    print("EXAMPLE 4: Implied Volatility Calculation")
    print("="*80)
    
    try:
        calculator = OptionCalculator()
        
        # Assume we have a market price of ₹45 for a call option
        market_price = 45.0
        
        result = calculator.calculate_implied_volatility(
            symbol="RELIANCE",
            strike=2500,
            as_of_date="2024-02-15",
            option_type="call",
            expiry="2024-02-29",
            market_price=market_price
        )
        
        print(f"Market Price: ₹{market_price}")
        print(f"Implied Volatility: {result['implied_volatility']:.4f} ({result['implied_volatility']*100:.2f}%)")
        print(f"Stock Price: ₹{result['stock_price']:.2f}")
        
    except Exception as e:
        print(f"Error in implied volatility calculation: {e}")


def example_5_volatility_analysis():
    """Example 5: Analyze impact of different volatilities."""
    print("\n" + "="*80)
    print("EXAMPLE 5: Volatility Impact Analysis")
    print("="*80)
    
    try:
        # Using Black-Scholes directly for demo purposes
        model = BlackScholesModel()
        
        # Parameters
        S = 2500  # Stock price
        K = 2500  # Strike price
        T = 14/365  # 14 days to expiry
        r = 0.06  # 6% risk-free rate
        
        print(f"{'Volatility':<12} {'Call Price':<12} {'Put Price':<12} {'Delta':<8}")
        print("-" * 48)
        
        for vol in [0.15, 0.20, 0.25, 0.30, 0.35]:
            call_price = model.call_price(S, K, T, r, vol)
            put_price = model.put_price(S, K, T, r, vol)
            greeks = model.option_greeks(S, K, T, r, vol, 'call')
            
            print(f"{vol*100:<12.1f}% "
                  f"₹{call_price:<11.2f} "
                  f"₹{put_price:<11.2f} "
                  f"{greeks['delta']:<8.4f}")
                  
    except Exception as e:
        print(f"Error in volatility analysis: {e}")


def example_6_historical_volatility():
    """Example 6: Calculate historical volatility."""
    print("\n" + "="*80)
    print("EXAMPLE 6: Historical Volatility Calculation")
    print("="*80)
    
    try:
        fetcher = NSEDataFetcher()
        vol_calc = VolatilityCalculator()
        
        # Get historical data
        end_date = date.today()
        start_date = end_date - timedelta(days=90)
        
        print(f"Fetching historical data for RELIANCE from {start_date} to {end_date}")
        hist_data = fetcher.get_historical_data("RELIANCE", start_date, end_date)
        
        if hist_data is not None and not hist_data.empty:
            import pandas as pd
            prices = pd.Series(hist_data['CLOSE'].values)
            
            # Calculate different volatilities
            vol_10d = vol_calc.historical_volatility(prices, window=10)
            vol_20d = vol_calc.historical_volatility(prices, window=20)
            vol_30d = vol_calc.historical_volatility(prices, window=30)
            
            print(f"\nHistorical Volatilities:")
            print(f"10-day: {vol_10d:.4f} ({vol_10d*100:.2f}%)")
            print(f"20-day: {vol_20d:.4f} ({vol_20d*100:.2f}%)")
            print(f"30-day: {vol_30d:.4f} ({vol_30d*100:.2f}%)")
            
        else:
            print("Could not fetch historical data")
            
    except Exception as e:
        print(f"Error in historical volatility calculation: {e}")


def example_7_live_data_demo():
    """Example 7: Demonstrate live data fetching."""
    print("\n" + "="*80)
    print("EXAMPLE 7: Live Data Fetching Demo")
    print("="*80)
    
    try:
        fetcher = NSEDataFetcher()
        
        # Test multiple symbols
        symbols = ["RELIANCE", "TCS", "INFY", "HDFC"]
        
        print(f"{'Symbol':<10} {'Price':<12} {'Status':<10}")
        print("-" * 35)
        
        for symbol in symbols:
            try:
                price = fetcher.get_current_price(symbol)
                if price:
                    print(f"{symbol:<10} ₹{price:<11.2f} {'Success':<10}")
                else:
                    print(f"{symbol:<10} {'N/A':<12} {'Failed':<10}")
            except Exception as e:
                print(f"{symbol:<10} {'N/A':<12} {'Error':<10}")
                
        # Test risk-free rate
        rf_rate = fetcher.get_risk_free_rate()
        print(f"\nRisk-free Rate: {rf_rate:.4f} ({rf_rate*100:.2f}%)")
        
    except Exception as e:
        print(f"Error in live data demo: {e}")


def example_8_option_chain_analysis():
    """Example 8: Option chain analysis."""
    print("\n" + "="*80)
    print("EXAMPLE 8: Option Chain Analysis")
    print("="*80)
    
    try:
        comparator = OptionPriceComparator()
        
        # Analyze option chain
        result = comparator.compare_option_chain(
            symbol="RELIANCE",
            as_of_date="2024-02-15",
            expiry="2024-02-29",
            strikes=[2400, 2450, 2500, 2550, 2600]
        )
        
        print(f"Option Chain Analysis for {result['symbol']}")
        print(f"Target Date: {result['as_of_date']}")
        print(f"Expiry: {result['expiry']}")
        
        # Print call options summary
        if result['call_summary']['valid_comparisons'] > 0:
            call_summary = result['call_summary']
            print(f"\nCall Options Summary:")
            print(f"Valid Comparisons: {call_summary['valid_comparisons']}")
            print(f"Average Absolute Error: {call_summary.get('avg_abs_percentage_difference', 'N/A')}")
        
        # Print put options summary
        if result['put_summary']['valid_comparisons'] > 0:
            put_summary = result['put_summary']
            print(f"\nPut Options Summary:")
            print(f"Valid Comparisons: {put_summary['valid_comparisons']}")
            print(f"Average Absolute Error: {put_summary.get('avg_abs_percentage_difference', 'N/A')}")
            
    except Exception as e:
        print(f"Error in option chain analysis: {e}")


def main():
    """Run all examples."""
    print("NSE OPTIONS PRICING LIBRARY - USAGE EXAMPLES")
    print("=" * 80)
    print("Note: Some examples may fail if live data is not available")
    print("This is normal for jugaad-data library depending on NSE website status")
    print("=" * 80)
    
    # Run all examples
    examples = [
        example_1_basic_calculation,
        example_2_batch_calculation,
        example_3_straddle_calculation,
        example_4_implied_volatility,
        example_5_volatility_analysis,
        example_6_historical_volatility,
        example_7_live_data_demo,
        example_8_option_chain_analysis
    ]
    
    for i, example_func in enumerate(examples, 1):
        try:
            example_func()
        except KeyboardInterrupt:
            print("\nExecution interrupted by user")
            break
        except Exception as e:
            print(f"\nExample {i} failed with error: {e}")
            continue
    
    print("\n" + "="*80)
    print("Examples completed!")
    print("For more advanced usage, check the CLI interface in main.py")
    print("="*80)


if __name__ == "__main__":
    main()