#!/usr/bin/env python3
"""
NSE Options Pricing - New Features Examples

This file demonstrates the three new features:
1. Lot Size Lookup
2. Strike Pattern Generation  
3. Enhanced Volatility Service
"""

import sys
import os
from datetime import datetime, date, timedelta

# Add parent directory to path to import our modules
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.option_calculator import OptionCalculator
from src.lot_size import LotSizeManager, get_lot_size, get_lot_value
from src.strike_patterns import StrikePatternGenerator, get_typical_strikes, get_atm_strike
from src.volatility_service import VolatilityService, get_volatility, get_current_volatility


def example_1_lot_size_functionality():
    """Example 1: Lot Size Lookup for F&O stocks and indices."""
    print("=" * 80)
    print("EXAMPLE 1: Lot Size Functionality")
    print("=" * 80)
    
    lot_manager = LotSizeManager()
    
    # Test symbols
    symbols = ['NIFTY', 'BANKNIFTY', 'RELIANCE', 'TCS', 'INFY', 'UNKNOWN_STOCK']
    
    print(f"{'Symbol':<15} {'Lot Size':<10} {'Lot Value':<15} {'F&O Available':<15}")
    print("-" * 65)
    
    for symbol in symbols:
        try:
            lot_size = lot_manager.get_lot_size(symbol)
            lot_value = lot_manager.get_lot_value(symbol)
            is_fo = lot_manager.is_fo_symbol(symbol)
            
            lot_size_str = str(lot_size) if lot_size else 'N/A'
            lot_value_str = f"₹{lot_value:,.0f}" if lot_value else 'N/A'
            fo_str = 'Yes' if is_fo else 'No'
            
            print(f"{symbol:<15} {lot_size_str:<10} {lot_value_str:<15} {fo_str:<15}")
            
        except Exception as e:
            print(f"{symbol:<15} ERROR: {str(e)[:30]}")
    
    print(f"\n🎯 Key Insights:")
    print(f"• NIFTY lot size: {lot_manager.get_lot_size('NIFTY')} (Index)")
    print(f"• RELIANCE lot size: {lot_manager.get_lot_size('RELIANCE')} (High-value stock)")
    print(f"• Lot values help calculate total investment required")
    
    # Convenience functions demo
    print(f"\n📦 Using Convenience Functions:")
    print(f"• get_lot_size('TCS'): {get_lot_size('TCS')}")
    print(f"• get_lot_value('TCS'): ₹{get_lot_value('TCS'):,.0f}" if get_lot_value('TCS') else "N/A")


def example_2_strike_pattern_generation():
    """Example 2: Strike Pattern Generation for various symbols."""
    print("\n" + "=" * 80)
    print("EXAMPLE 2: Strike Pattern Generation")
    print("=" * 80)
    
    strike_generator = StrikePatternGenerator()
    
    # Test different types of symbols
    test_cases = [
        ('NIFTY', None, 5),      # Index with 5% range
        ('BANKNIFTY', None, 8),  # Bank index with 8% range
        ('RELIANCE', None, 10),  # High-value stock
        ('TCS', None, 12),       # Mid-value stock
    ]
    
    for symbol, price, range_pct in test_cases:
        print(f"\n{symbol} Strike Analysis (±{range_pct}%):")
        print("-" * 50)
        
        try:
            # Get current price if not provided
            if price is None:
                from src.data_fetcher import NSEDataFetcher
                fetcher = NSEDataFetcher()
                price = fetcher.get_current_price(symbol)
            
            if price:
                print(f"Current Price: ₹{price:.2f}")
                
                # Get ATM strike
                atm_strike = strike_generator.get_atm_strike(symbol, price)
                print(f"ATM Strike: ₹{atm_strike:.2f}")
                
                # Get typical strikes
                strikes = strike_generator.get_typical_strikes(symbol, price, range_pct)
                print(f"Generated {len(strikes)} strikes")
                
                # Show sample strikes with classification
                print(f"\nSample Strikes:")
                print(f"{'Strike':<10} {'Type':<6} {'Distance':<10}")
                print("-" * 28)
                
                sample_strikes = strikes[::max(1, len(strikes)//8)]  # Show ~8 strikes
                for strike in sample_strikes:
                    classification = strike_generator.classify_strike(symbol, strike, price)
                    distance = strike - atm_strike
                    print(f"₹{strike:<9.0f} {classification:<6} {distance:+.0f}")
                    
            else:
                print("Could not fetch current price")
                
        except Exception as e:
            print(f"Error: {e}")
    
    # Convenience functions demo
    print(f"\n🎯 Using Convenience Functions:")
    try:
        nifty_strikes = get_typical_strikes('NIFTY', range_percent=5)
        nifty_atm = get_atm_strike('NIFTY')
        print(f"• NIFTY ATM: ₹{nifty_atm:.0f}")
        print(f"• NIFTY strikes count: {len(nifty_strikes)}")
        print(f"• Sample strikes: {nifty_strikes[:5]} ...")
    except Exception as e:
        print(f"• Error: {e}")


def example_3_enhanced_volatility_service():
    """Example 3: Enhanced Volatility Service with multiple timeframes."""
    print("\n" + "=" * 80)
    print("EXAMPLE 3: Enhanced Volatility Service")
    print("=" * 80)
    
    vol_service = VolatilityService()
    
    # Test symbols
    symbols = ['RELIANCE', 'NIFTY', 'TCS']
    
    for symbol in symbols:
        print(f"\n{symbol} Volatility Analysis:")
        print("-" * 50)
        
        try:
            # Comprehensive volatility analysis
            vol_result = vol_service.get_volatility(
                symbol=symbol,
                windows=[10, 20, 30, 60],
                method='historical'
            )
            
            print(f"Current Volatility: {vol_result.current_volatility:.4f} ({vol_result.current_volatility*100:.2f}%)")
            print(f"Volatility Regime: {vol_result.volatility_regime}")
            if vol_result.volatility_percentile:
                print(f"Percentile: {vol_result.volatility_percentile:.1f}%")
            print(f"Data Points: {vol_result.data_points_used}")
            
            print(f"\nTimeframe Breakdown:")
            for timeframe, vol in vol_result.timeframes.items():
                print(f"  {timeframe}: {vol:.4f} ({vol*100:.2f}%)")
                
        except Exception as e:
            print(f"Error: {e}")
    
    # Volatility comparison across symbols
    print(f"\n📊 Volatility Comparison (20-day):")
    print("-" * 50)
    
    try:
        comparison = vol_service.compare_volatilities(
            symbols=['RELIANCE', 'TCS', 'INFY', 'NIFTY'],
            window=20
        )
        
        print(f"{'Symbol':<10} {'Volatility':<12} {'Regime':<10} {'Percentile':<12}")
        print("-" * 45)
        
        for _, row in comparison.iterrows():
            vol_str = f"{row['Volatility']:.4f}" if row['Volatility'] else 'N/A'
            pct_str = f"{row['Percentile']:.1f}%" if row['Percentile'] else 'N/A'
            print(f"{row['Symbol']:<10} {vol_str:<12} {row['Regime']:<10} {pct_str:<12}")
            
    except Exception as e:
        print(f"Error in comparison: {e}")
    
    # Volatility trend analysis
    print(f"\n📈 Volatility Trend Analysis:")
    print("-" * 50)
    
    try:
        trend_analysis = vol_service.get_volatility_trend('RELIANCE', days=30)
        
        if trend_analysis:
            print(f"Trend Direction: {trend_analysis.get('trend_direction', 'N/A')}")
            print(f"Trend Strength: {trend_analysis.get('trend_strength', 0):.4f}")
            print(f"Current Vol: {trend_analysis.get('current_volatility', 0):.4f}")
            
    except Exception as e:
        print(f"Error in trend analysis: {e}")
    
    # Convenience functions demo
    print(f"\n🎯 Using Convenience Functions:")
    try:
        reliance_vol = get_current_volatility('RELIANCE', window=20)
        nifty_vols = get_volatility('NIFTY', windows=[10, 20, 30])
        
        print(f"• RELIANCE 20D vol: {reliance_vol:.4f} ({reliance_vol*100:.2f}%)")
        print(f"• NIFTY volatilities: {list(nifty_vols.values())}")
        
    except Exception as e:
        print(f"• Error: {e}")


def example_4_integrated_option_calculator():
    """Example 4: Using integrated OptionCalculator with new features."""
    print("\n" + "=" * 80)
    print("EXAMPLE 4: Integrated Option Calculator")
    print("=" * 80)
    
    calculator = OptionCalculator()
    
    symbol = 'RELIANCE'
    as_of_date = (date.today() + timedelta(days=7)).strftime('%Y-%m-%d')
    expiry_date = (date.today() + timedelta(days=21)).strftime('%Y-%m-%d')
    
    print(f"Comprehensive Analysis for {symbol}")
    print(f"Target Date: {as_of_date}")
    print(f"Expiry Date: {expiry_date}")
    print("-" * 50)
    
    try:
        # 1. Get lot size information
        print("1️⃣ Lot Size Information:")
        lot_info = calculator.get_lot_size_info(symbol)
        print(f"   Lot Size: {lot_info.get('lot_size', 'N/A')}")
        print(f"   Lot Value: ₹{lot_info.get('lot_value', 0):,.0f}" if lot_info.get('lot_value') else "   Lot Value: N/A")
        print(f"   F&O Available: {lot_info.get('is_fo_available', False)}")
        
        # 2. Get strike suggestions
        print(f"\n2️⃣ Strike Suggestions:")
        strike_info = calculator.get_strike_suggestions(symbol, range_percent=8)
        print(f"   Current Price: ₹{strike_info.get('current_price', 0):.2f}")
        print(f"   ATM Strike: ₹{strike_info.get('atm_strike', 0):.2f}")
        print(f"   Total Strikes: {strike_info.get('total_strikes', 0)}")
        
        # Show a few sample strikes
        strikes = strike_info.get('strikes', [])
        if len(strikes) >= 5:
            print(f"   Sample Strikes: ₹{strikes[0]:.0f}, ₹{strikes[2]:.0f}, ₹{strikes[4]:.0f} ...")
        
        # 3. Get volatility analysis
        print(f"\n3️⃣ Volatility Analysis:")
        vol_info = calculator.get_comprehensive_volatility(symbol, windows=[10, 20, 30])
        print(f"   Current Vol: {vol_info.get('current_volatility', 0):.4f} ({vol_info.get('current_volatility', 0)*100:.2f}%)")
        print(f"   Vol Regime: {vol_info.get('volatility_regime', 'N/A')}")
        print(f"   Data Points: {vol_info.get('data_points_used', 0)}")
        
        # 4. Enhanced premium calculation
        print(f"\n4️⃣ Enhanced Premium Calculation:")
        if strikes:
            # Use ATM or close-to-ATM strike
            test_strike = strike_info.get('atm_strike', strikes[len(strikes)//2])
            
            enhanced_result = calculator.calculate_premium_with_lot_analysis(
                symbol=symbol,
                strike=test_strike,
                as_of_date=as_of_date,
                option_type='call',
                expiry=expiry_date,
                custom_volatility=0.20  # 20% volatility
            )
            
            print(f"   Strike: ₹{test_strike:.0f} ({enhanced_result.get('strike_classification', 'N/A')})")
            print(f"   Premium per share: ₹{enhanced_result.get('theoretical_price', 0):.4f}")
            print(f"   Total premium/lot: ₹{enhanced_result.get('total_premium_per_lot', 0):,.0f}" if enhanced_result.get('total_premium_per_lot') else "   Total premium/lot: N/A")
            print(f"   Est. margin req: ₹{enhanced_result.get('estimated_margin', 0):,.0f}" if enhanced_result.get('estimated_margin') else "   Est. margin req: N/A")
            
    except Exception as e:
        print(f"Error in integrated example: {e}")


def example_5_practical_trading_scenarios():
    """Example 5: Practical trading scenarios using all features."""
    print("\n" + "=" * 80)
    print("EXAMPLE 5: Practical Trading Scenarios")
    print("=" * 80)
    
    calculator = OptionCalculator()
    
    scenarios = [
        {
            'name': 'NIFTY Weekly Options',
            'symbol': 'NIFTY',
            'strategy': 'Short straddle on high volatility'
        },
        {
            'name': 'RELIANCE Earnings Play',
            'symbol': 'RELIANCE',
            'strategy': 'Long call before earnings'
        }
    ]
    
    for scenario in scenarios:
        print(f"\n📋 Scenario: {scenario['name']}")
        print(f"Strategy: {scenario['strategy']}")
        print("-" * 60)
        
        symbol = scenario['symbol']
        
        try:
            # Quick analysis using all features
            lot_info = calculator.get_lot_size_info(symbol)
            vol_info = calculator.get_comprehensive_volatility(symbol)
            strike_info = calculator.get_strike_suggestions(symbol, range_percent=5)
            
            print(f"Current Price: ₹{strike_info.get('current_price', 0):.2f}")
            print(f"Lot Size: {lot_info.get('lot_size', 'N/A')}")
            print(f"Current Volatility: {vol_info.get('current_volatility', 0)*100:.1f}% ({vol_info.get('volatility_regime', 'N/A')})")
            
            # Trading insights
            if vol_info.get('volatility_regime') == 'HIGH':
                print("💡 High volatility detected - Consider selling options")
            elif vol_info.get('volatility_regime') == 'LOW':
                print("💡 Low volatility detected - Consider buying options")
            else:
                print("💡 Normal volatility - Standard strategies applicable")
            
            # Strike suggestions
            atm_strike = strike_info.get('atm_strike')
            if atm_strike:
                print(f"ATM Strike: ₹{atm_strike:.0f}")
                print(f"Key strikes: ₹{atm_strike-50:.0f}, ₹{atm_strike:.0f}, ₹{atm_strike+50:.0f}")
                
        except Exception as e:
            print(f"Error in scenario analysis: {e}")


def main():
    """Run all new feature examples."""
    print("NSE OPTIONS PRICING - NEW FEATURES EXAMPLES")
    print("=" * 80)
    print("Demonstrating three new powerful features:")
    print("1. 📦 Lot Size Lookup")
    print("2. 🎯 Strike Pattern Generation")
    print("3. 📊 Enhanced Volatility Service")
    print("=" * 80)
    
    # Run all examples
    examples = [
        example_1_lot_size_functionality,
        example_2_strike_pattern_generation,
        example_3_enhanced_volatility_service,
        example_4_integrated_option_calculator,
        example_5_practical_trading_scenarios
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
    
    print("\n" + "=" * 80)
    print("🎉 NEW FEATURES EXAMPLES COMPLETED!")
    print("=" * 80)
    print("Try the CLI commands:")
    print("• python main.py lot-size --symbol RELIANCE")
    print("• python main.py strikes --symbol NIFTY --range 5")
    print("• python main.py vol-analysis --symbol RELIANCE --windows 10,20,30")
    print("• python main.py vol-compare --symbols RELIANCE,TCS,INFY")
    print("=" * 80)


if __name__ == "__main__":
    main()