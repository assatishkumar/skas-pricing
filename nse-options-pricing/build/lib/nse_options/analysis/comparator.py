"""
Comparison and Analysis Tools

This module provides tools to compare theoretical option prices with actual market prices
and perform various analyses on option pricing accuracy and market behavior.
"""

import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import seaborn as sns
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Any, Tuple
import logging
import json

logger = logging.getLogger(__name__)


class OptionPriceComparator:
    """
    Compare theoretical and market option prices and analyze differences.
    """
    
    def __init__(self, calculator=None):
        """
        Initialize the comparator.
        
        Args:
            calculator: OptionCalculator instance (will be created if not provided)
        """
        self.calculator = calculator
    
    def compare_single_option(self, symbol: str, strike: float, target_date: str,
                            option_type: str, expiry: str, **kwargs) -> Dict[str, Any]:
        """
        Compare theoretical vs market price for a single option.
        
        Args:
            symbol: Stock symbol
            strike: Strike price
            target_date: Target date
            option_type: 'call' or 'put'
            expiry: Expiry date
            **kwargs: Additional parameters for calculation
            
        Returns:
            Comparison results
        """
        if self.calculator is None:
            # Lazy import to avoid circular dependency
            from ..option_calculator import OptionCalculator
            self.calculator = OptionCalculator()
            
        try:
            result = self.calculator.calculate_premium(
                symbol=symbol,
                strike=strike,
                target_date=target_date,
                option_type=option_type,
                expiry=expiry,
                **kwargs
            )
            
            if result.get('market_price') is not None:
                comparison = self._analyze_price_difference(
                    result['theoretical_price'],
                    result['market_price']
                )
                result.update(comparison)
            
            return result
            
        except Exception as e:
            logger.error(f"Error in single option comparison: {e}")
            raise
    
    def compare_option_chain(self, symbol: str, target_date: str, expiry: str,
                           strikes: Optional[List[float]] = None) -> Dict[str, Any]:
        """
        Compare theoretical vs market prices for entire option chain.
        
        Args:
            symbol: Stock symbol
            target_date: Target date
            expiry: Expiry date
            strikes: List of strikes (optional)
            
        Returns:
            Option chain comparison results
        """
        try:
            chain_analysis = self.calculator.get_option_chain_analysis(
                symbol, target_date, expiry, strikes
            )
            
            # Process call options
            call_comparisons = []
            for call_result in chain_analysis['call_options']:
                if 'error' not in call_result and call_result.get('market_price'):
                    comparison = self._analyze_price_difference(
                        call_result['theoretical_price'],
                        call_result['market_price']
                    )
                    call_result.update(comparison)
                call_comparisons.append(call_result)
            
            # Process put options
            put_comparisons = []
            for put_result in chain_analysis['put_options']:
                if 'error' not in put_result and put_result.get('market_price'):
                    comparison = self._analyze_price_difference(
                        put_result['theoretical_price'],
                        put_result['market_price']
                    )
                    put_result.update(comparison)
                put_comparisons.append(put_result)
            
            # Calculate summary statistics
            call_summary = self._calculate_chain_summary(call_comparisons, 'call')
            put_summary = self._calculate_chain_summary(put_comparisons, 'put')
            
            return {
                'symbol': symbol,
                'target_date': target_date,
                'expiry': expiry,
                'call_comparisons': call_comparisons,
                'put_comparisons': put_comparisons,
                'call_summary': call_summary,
                'put_summary': put_summary,
                'overall_summary': self._calculate_overall_summary(call_summary, put_summary),
                'comparison_timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error in option chain comparison: {e}")
            raise
    
    def historical_accuracy_analysis(self, symbol: str, start_date: str, end_date: str,
                                   strikes: List[float], expiry: str,
                                   option_type: str = 'call') -> Dict[str, Any]:
        """
        Analyze historical accuracy of Black-Scholes model.
        
        Args:
            symbol: Stock symbol
            start_date: Start date for analysis
            end_date: End date for analysis
            strikes: List of strikes to analyze
            expiry: Option expiry date
            option_type: 'call' or 'put'
            
        Returns:
            Historical accuracy analysis results
        """
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d').date()
            end_dt = datetime.strptime(end_date, '%Y-%m-%d').date()
            
            # Generate date range (only trading days)
            date_range = []
            current_date = start_dt
            while current_date <= end_dt:
                if self.calculator.data_fetcher.is_trading_day(current_date):
                    date_range.append(current_date)
                current_date += timedelta(days=1)
            
            historical_results = []
            
            for analysis_date in date_range:
                date_str = analysis_date.strftime('%Y-%m-%d')
                
                for strike in strikes:
                    try:
                        result = self.compare_single_option(
                            symbol=symbol,
                            strike=strike,
                            target_date=date_str,
                            option_type=option_type,
                            expiry=expiry
                        )
                        historical_results.append(result)
                        
                    except Exception as e:
                        logger.warning(f"Error for {symbol} {strike} on {date_str}: {e}")
                        continue
            
            # Analyze results
            accuracy_metrics = self._analyze_historical_accuracy(historical_results)
            
            return {
                'symbol': symbol,
                'analysis_period': {'start': start_date, 'end': end_date},
                'expiry': expiry,
                'option_type': option_type,
                'strikes_analyzed': strikes,
                'total_comparisons': len(historical_results),
                'historical_results': historical_results,
                'accuracy_metrics': accuracy_metrics,
                'analysis_timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error in historical accuracy analysis: {e}")
            raise
    
    def volatility_impact_analysis(self, symbol: str, strike: float, target_date: str,
                                 option_type: str, expiry: str,
                                 volatility_range: Tuple[float, float] = (0.1, 0.5),
                                 num_points: int = 20) -> Dict[str, Any]:
        """
        Analyze impact of volatility on option pricing.
        
        Args:
            symbol: Stock symbol
            strike: Strike price
            target_date: Target date
            option_type: 'call' or 'put'
            expiry: Expiry date
            volatility_range: Range of volatilities to test
            num_points: Number of volatility points to test
            
        Returns:
            Volatility impact analysis results
        """
        try:
            volatilities = np.linspace(volatility_range[0], volatility_range[1], num_points)
            vol_results = []
            
            for vol in volatilities:
                result = self.calculator.calculate_premium(
                    symbol=symbol,
                    strike=strike,
                    target_date=target_date,
                    option_type=option_type,
                    expiry=expiry,
                    custom_volatility=vol
                )
                
                vol_results.append({
                    'volatility': vol,
                    'theoretical_price': result['theoretical_price'],
                    'delta': result['greeks']['delta'],
                    'gamma': result['greeks']['gamma'],
                    'theta': result['greeks']['theta'],
                    'vega': result['greeks']['vega']
                })
            
            return {
                'symbol': symbol,
                'strike': strike,
                'target_date': target_date,
                'option_type': option_type,
                'expiry': expiry,
                'volatility_range': volatility_range,
                'volatility_analysis': vol_results,
                'analysis_timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error in volatility impact analysis: {e}")
            raise
    
    def _analyze_price_difference(self, theoretical: float, market: float) -> Dict[str, float]:
        """Analyze difference between theoretical and market prices."""
        difference = theoretical - market
        percentage_diff = (difference / market) * 100 if market != 0 else 0
        
        return {
            'price_difference': difference,
            'percentage_difference': percentage_diff,
            'abs_price_difference': abs(difference),
            'abs_percentage_difference': abs(percentage_diff),
            'theoretical_over_market': theoretical > market,
            'mispricing_severity': self._classify_mispricing(abs(percentage_diff))
        }
    
    def _classify_mispricing(self, abs_percentage_diff: float) -> str:
        """Classify severity of mispricing."""
        if abs_percentage_diff <= 5:
            return 'low'
        elif abs_percentage_diff <= 15:
            return 'medium'
        elif abs_percentage_diff <= 30:
            return 'high'
        else:
            return 'extreme'
    
    def _calculate_chain_summary(self, option_results: List[Dict], option_type: str) -> Dict[str, Any]:
        """Calculate summary statistics for option chain."""
        valid_results = [r for r in option_results if 'price_difference' in r]
        
        if not valid_results:
            return {'valid_comparisons': 0}
        
        price_diffs = [r['price_difference'] for r in valid_results]
        pct_diffs = [r['percentage_difference'] for r in valid_results]
        abs_pct_diffs = [r['abs_percentage_difference'] for r in valid_results]
        
        return {
            'option_type': option_type,
            'valid_comparisons': len(valid_results),
            'avg_price_difference': np.mean(price_diffs),
            'avg_percentage_difference': np.mean(pct_diffs),
            'avg_abs_percentage_difference': np.mean(abs_pct_diffs),
            'median_abs_percentage_difference': np.median(abs_pct_diffs),
            'max_abs_percentage_difference': np.max(abs_pct_diffs),
            'std_percentage_difference': np.std(pct_diffs),
            'theoretical_overpriced_count': sum(1 for r in valid_results if r['theoretical_over_market']),
            'mispricing_distribution': {
                'low': sum(1 for r in valid_results if r['mispricing_severity'] == 'low'),
                'medium': sum(1 for r in valid_results if r['mispricing_severity'] == 'medium'),
                'high': sum(1 for r in valid_results if r['mispricing_severity'] == 'high'),
                'extreme': sum(1 for r in valid_results if r['mispricing_severity'] == 'extreme')
            }
        }
    
    def _calculate_overall_summary(self, call_summary: Dict, put_summary: Dict) -> Dict[str, Any]:
        """Calculate overall summary across calls and puts."""
        total_comparisons = call_summary.get('valid_comparisons', 0) + put_summary.get('valid_comparisons', 0)
        
        if total_comparisons == 0:
            return {'total_comparisons': 0}
        
        # Weighted averages
        call_weight = call_summary.get('valid_comparisons', 0) / total_comparisons
        put_weight = put_summary.get('valid_comparisons', 0) / total_comparisons
        
        weighted_avg_abs_pct_diff = (
            call_weight * call_summary.get('avg_abs_percentage_difference', 0) +
            put_weight * put_summary.get('avg_abs_percentage_difference', 0)
        )
        
        return {
            'total_comparisons': total_comparisons,
            'call_comparisons': call_summary.get('valid_comparisons', 0),
            'put_comparisons': put_summary.get('valid_comparisons', 0),
            'weighted_avg_abs_percentage_difference': weighted_avg_abs_pct_diff,
            'model_accuracy_score': max(0, 100 - weighted_avg_abs_pct_diff)  # Simple accuracy score
        }
    
    def _analyze_historical_accuracy(self, historical_results: List[Dict]) -> Dict[str, Any]:
        """Analyze historical accuracy of the model."""
        valid_results = [r for r in historical_results if 'price_difference' in r]
        
        if not valid_results:
            return {'valid_comparisons': 0}
        
        abs_pct_diffs = [r['abs_percentage_difference'] for r in valid_results]
        pct_diffs = [r['percentage_difference'] for r in valid_results]
        
        # Time series analysis
        dates = [r['target_date'] for r in valid_results]
        df = pd.DataFrame({
            'date': pd.to_datetime(dates),
            'abs_pct_diff': abs_pct_diffs,
            'pct_diff': pct_diffs
        }).sort_values('date')
        
        # Calculate trends
        correlation_with_time = df['abs_pct_diff'].corr(pd.to_numeric(df['date']))
        
        return {
            'total_comparisons': len(valid_results),
            'average_abs_error': np.mean(abs_pct_diffs),
            'median_abs_error': np.median(abs_pct_diffs),
            'std_error': np.std(abs_pct_diffs),
            'max_error': np.max(abs_pct_diffs),
            'min_error': np.min(abs_pct_diffs),
            'error_correlation_with_time': correlation_with_time,
            'accuracy_percentiles': {
                '75th': np.percentile(abs_pct_diffs, 75),
                '90th': np.percentile(abs_pct_diffs, 90),
                '95th': np.percentile(abs_pct_diffs, 95)
            },
            'bias_analysis': {
                'avg_bias': np.mean(pct_diffs),
                'positive_bias_count': sum(1 for x in pct_diffs if x > 0),
                'negative_bias_count': sum(1 for x in pct_diffs if x < 0)
            }
        }
    
    def export_results(self, results: Dict[str, Any], filename: str, format: str = 'json') -> None:
        """
        Export comparison results to file.
        
        Args:
            results: Results dictionary to export
            filename: Output filename
            format: Export format ('json', 'csv', 'excel')
        """
        try:
            if format.lower() == 'json':
                with open(filename, 'w') as f:
                    json.dump(results, f, indent=2, default=str)
            
            elif format.lower() == 'csv':
                # Convert results to DataFrame for CSV export
                if 'historical_results' in results:
                    df = pd.DataFrame(results['historical_results'])
                    df.to_csv(filename, index=False)
                else:
                    # For single results, create a simple DataFrame
                    df = pd.DataFrame([results])
                    df.to_csv(filename, index=False)
            
            elif format.lower() == 'excel':
                with pd.ExcelWriter(filename, engine='openpyxl') as writer:
                    if 'historical_results' in results:
                        df = pd.DataFrame(results['historical_results'])
                        df.to_excel(writer, sheet_name='Historical_Results', index=False)
                    
                    # Add summary sheet if available
                    if 'accuracy_metrics' in results:
                        summary_df = pd.DataFrame([results['accuracy_metrics']])
                        summary_df.to_excel(writer, sheet_name='Summary', index=False)
            
            logger.info(f"Results exported to {filename}")
            
        except Exception as e:
            logger.error(f"Error exporting results: {e}")
            raise


class PerformanceAnalyzer:
    """
    Analyze performance and accuracy of the option pricing model.
    """
    
    @staticmethod
    def calculate_rmse(theoretical_prices: List[float], market_prices: List[float]) -> float:
        """Calculate Root Mean Square Error."""
        if len(theoretical_prices) != len(market_prices):
            raise ValueError("Price lists must have same length")
        
        squared_errors = [(t - m) ** 2 for t, m in zip(theoretical_prices, market_prices)]
        return np.sqrt(np.mean(squared_errors))
    
    @staticmethod
    def calculate_mae(theoretical_prices: List[float], market_prices: List[float]) -> float:
        """Calculate Mean Absolute Error."""
        if len(theoretical_prices) != len(market_prices):
            raise ValueError("Price lists must have same length")
        
        absolute_errors = [abs(t - m) for t, m in zip(theoretical_prices, market_prices)]
        return np.mean(absolute_errors)
    
    @staticmethod
    def calculate_mape(theoretical_prices: List[float], market_prices: List[float]) -> float:
        """Calculate Mean Absolute Percentage Error."""
        if len(theoretical_prices) != len(market_prices):
            raise ValueError("Price lists must have same length")
        
        percentage_errors = [abs((t - m) / m) * 100 for t, m in zip(theoretical_prices, market_prices) if m != 0]
        return np.mean(percentage_errors) if percentage_errors else float('inf')


if __name__ == "__main__":
    # Example usage
    comparator = OptionPriceComparator()
    
    try:
        # Single option comparison
        result = comparator.compare_single_option(
            symbol="RELIANCE",
            strike=2500,
            target_date="2024-01-15",
            option_type="call",
            expiry="2024-01-25"
        )
        
        print("Single Option Comparison:")
        print(f"Theoretical Price: ₹{result.get('theoretical_price', 'N/A'):.2f}")
        print(f"Market Price: ₹{result.get('market_price', 'N/A')}")
        if result.get('price_difference') is not None:
            print(f"Difference: ₹{result['price_difference']:.2f} ({result['percentage_difference']:.2f}%)")
        
    except Exception as e:
        print(f"Error in comparison example: {e}")