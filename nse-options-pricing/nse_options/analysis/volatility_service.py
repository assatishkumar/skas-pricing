"""
Enhanced Volatility Service Module

This module provides comprehensive volatility calculations for any stock/index
on any date with multiple timeframes and volatility models.
"""

import pandas as pd
import numpy as np
import math
import logging
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Any, Tuple
from dataclasses import dataclass

from .volatility import VolatilityCalculator
from ..data.data_fetcher import NSEDataFetcher

logger = logging.getLogger(__name__)


@dataclass
class VolatilityResult:
    """Data class for volatility calculation results."""
    symbol: str
    target_date: str
    timeframes: Dict[str, float]  # e.g., {"10D": 0.18, "20D": 0.22}
    current_volatility: float
    volatility_percentile: Optional[float]
    volatility_regime: str  # "LOW", "NORMAL", "HIGH", "EXTREME"
    data_points_used: int
    calculation_method: str


class VolatilityService:
    """
    Comprehensive volatility service for stocks and indices.
    """
    
    def __init__(self):
        """Initialize the volatility service."""
        self.data_fetcher = NSEDataFetcher()
        self.vol_calculator = VolatilityCalculator()
        
        # Standard timeframes for volatility calculation
        self.standard_windows = [5, 10, 15, 20, 30, 60, 90, 120, 252]
        
        # Volatility regime thresholds (percentiles)
        self.regime_thresholds = {
            'LOW': 25,      # Below 25th percentile
            'NORMAL': 75,   # 25th to 75th percentile
            'HIGH': 90,     # 75th to 90th percentile
            'EXTREME': 100  # Above 90th percentile
        }
    
    def get_volatility(self, symbol: str, target_date: Optional[date] = None,
                      windows: Optional[List[int]] = None,
                      method: str = 'historical') -> VolatilityResult:
        """
        Get comprehensive volatility analysis for a symbol.
        
        Args:
            symbol: Stock/Index symbol
            target_date: Date for volatility calculation (default: today)
            windows: List of timeframe windows in days (default: standard windows)
            method: Calculation method ('historical', 'garch', 'ewma')
            
        Returns:
            VolatilityResult object with comprehensive data
        """
        if target_date is None:
            target_date = date.today()
        
        if windows is None:
            windows = [10, 20, 30]  # Common windows for quick analysis
        
        symbol = symbol.upper()
        target_date_str = target_date.strftime('%Y-%m-%d')
        
        try:
            # Get historical data for volatility calculation
            end_date = target_date
            # Get extra data for longest window + buffer
            max_window = max(windows) if windows else 30
            start_date = end_date - timedelta(days=max_window + 30)
            
            # Determine if this is an index or stock and fetch appropriate data
            if self._is_index_symbol(symbol):
                index_name = self._normalize_index_name(symbol)
                hist_data = self.data_fetcher.get_historical_index_data(index_name, start_date, end_date)
            else:
                hist_data = self.data_fetcher.get_historical_data(symbol, start_date, end_date)
            
            if hist_data is None or hist_data.empty:
                logger.error(f"No historical data available for {symbol}")
                return self._create_empty_result(symbol, target_date_str)
            
            prices = pd.Series(hist_data['CLOSE'].values)
            
            # Calculate volatilities for different timeframes
            timeframe_vols = {}
            data_points_used = len(prices)
            
            for window in windows:
                try:
                    if len(prices) >= window + 1:
                        if method == 'historical':
                            vol = self.vol_calculator.historical_volatility(prices, window=window)
                        elif method == 'garch':
                            returns = self.vol_calculator.calculate_returns(prices)
                            if len(returns) >= window:
                                garch_vol = self.vol_calculator.garch_volatility(returns[-window:])
                                vol = garch_vol.iloc[-1] * math.sqrt(252)  # Annualize
                            else:
                                vol = self.vol_calculator.historical_volatility(prices, window=window)
                        elif method == 'ewma':
                            returns = self.vol_calculator.calculate_returns(prices)
                            if len(returns) >= window:
                                ewma_vol = self.vol_calculator.ewma_volatility(returns[-window:])
                                vol = ewma_vol.iloc[-1] * math.sqrt(252)  # Annualize
                            else:
                                vol = self.vol_calculator.historical_volatility(prices, window=window)
                        else:
                            vol = self.vol_calculator.historical_volatility(prices, window=window)
                        
                        timeframe_vols[f'{window}D'] = vol
                    else:
                        logger.warning(f"Insufficient data for {window}-day volatility")
                        
                except Exception as e:
                    logger.error(f"Error calculating {window}-day volatility: {e}")
                    continue
            
            if not timeframe_vols:
                return self._create_empty_result(symbol, target_date_str)
            
            # Use 20-day as current volatility (or closest available)
            current_vol = self._get_current_volatility(timeframe_vols)
            
            # Calculate volatility percentile and regime
            vol_percentile = self._calculate_volatility_percentile(symbol, current_vol, prices)
            vol_regime = self._determine_volatility_regime(vol_percentile)
            
            return VolatilityResult(
                symbol=symbol,
                target_date=target_date_str,
                timeframes=timeframe_vols,
                current_volatility=current_vol,
                volatility_percentile=vol_percentile,
                volatility_regime=vol_regime,
                data_points_used=data_points_used,
                calculation_method=method
            )
            
        except Exception as e:
            logger.error(f"Error in volatility service for {symbol}: {e}")
            return self._create_empty_result(symbol, target_date_str)
    
    def get_volatility_surface(self, symbol: str, target_date: Optional[date] = None) -> Dict[str, Any]:
        """
        Get comprehensive volatility surface with multiple windows and methods.
        
        Args:
            symbol: Stock/Index symbol
            target_date: Date for calculation
            
        Returns:
            Dictionary with volatility surface data
        """
        if target_date is None:
            target_date = date.today()
        
        try:
            # Calculate using different methods
            hist_result = self.get_volatility(symbol, target_date, self.standard_windows, 'historical')
            garch_result = self.get_volatility(symbol, target_date, [20, 30, 60], 'garch')
            ewma_result = self.get_volatility(symbol, target_date, [20, 30, 60], 'ewma')
            
            return {
                'symbol': symbol,
                'target_date': target_date.strftime('%Y-%m-%d'),
                'historical': hist_result.timeframes,
                'garch': garch_result.timeframes,
                'ewma': ewma_result.timeframes,
                'current_regime': hist_result.volatility_regime,
                'percentile': hist_result.volatility_percentile,
                'data_points': hist_result.data_points_used
            }
            
        except Exception as e:
            logger.error(f"Error creating volatility surface for {symbol}: {e}")
            return {}
    
    def compare_volatilities(self, symbols: List[str], target_date: Optional[date] = None,
                           window: int = 20) -> pd.DataFrame:
        """
        Compare volatilities across multiple symbols.
        
        Args:
            symbols: List of symbols to compare
            target_date: Date for comparison
            window: Timeframe window for comparison
            
        Returns:
            DataFrame with volatility comparison
        """
        if target_date is None:
            target_date = date.today()
        
        results = []
        
        for symbol in symbols:
            try:
                vol_result = self.get_volatility(symbol, target_date, [window])
                vol_key = f'{window}D'
                
                if vol_key in vol_result.timeframes:
                    results.append({
                        'Symbol': symbol,
                        'Volatility': vol_result.timeframes[vol_key],
                        'Regime': vol_result.volatility_regime,
                        'Percentile': vol_result.volatility_percentile,
                        'Data_Points': vol_result.data_points_used
                    })
                else:
                    results.append({
                        'Symbol': symbol,
                        'Volatility': None,
                        'Regime': 'UNKNOWN',
                        'Percentile': None,
                        'Data_Points': 0
                    })
                    
            except Exception as e:
                logger.error(f"Error getting volatility for {symbol}: {e}")
                results.append({
                    'Symbol': symbol,
                    'Volatility': None,
                    'Regime': 'ERROR',
                    'Percentile': None,
                    'Data_Points': 0
                })
        
        df = pd.DataFrame(results)
        if not df.empty and 'Volatility' in df.columns:
            df = df.sort_values('Volatility', ascending=False)
        
        return df
    
    def get_volatility_trend(self, symbol: str, days: int = 30) -> Dict[str, Any]:
        """
        Get volatility trend over time.
        
        Args:
            symbol: Stock/Index symbol
            days: Number of days to analyze
            
        Returns:
            Dictionary with trend analysis
        """
        try:
            end_date = date.today()
            start_date = end_date - timedelta(days=days + 60)  # Extra buffer for calculation
            
            # Determine if this is an index or stock and fetch appropriate data
            if self._is_index_symbol(symbol):
                index_name = self._normalize_index_name(symbol)
                hist_data = self.data_fetcher.get_historical_index_data(index_name, start_date, end_date)
            else:
                hist_data = self.data_fetcher.get_historical_data(symbol, start_date, end_date)
            
            if hist_data is None or hist_data.empty:
                return {}
            
            prices = pd.Series(hist_data['CLOSE'].values)
            
            # Calculate rolling volatility
            rolling_vol = self.vol_calculator.rolling_volatility(prices, window=20)
            
            # Get trend data
            trend_data = []
            dates = pd.date_range(end=end_date, periods=len(rolling_vol), freq='D')
            
            for i, (date_val, vol) in enumerate(zip(dates, rolling_vol)):
                if not np.isnan(vol):
                    trend_data.append({
                        'date': date_val.strftime('%Y-%m-%d'),
                        'volatility': vol
                    })
            
            # Calculate trend statistics
            if len(trend_data) > 1:
                recent_vols = [d['volatility'] for d in trend_data[-10:]]  # Last 10 days
                older_vols = [d['volatility'] for d in trend_data[-30:-10]]  # 10-30 days ago
                
                recent_avg = np.mean(recent_vols) if recent_vols else 0
                older_avg = np.mean(older_vols) if older_vols else 0
                
                trend_direction = 'UP' if recent_avg > older_avg else 'DOWN'
                trend_strength = abs(recent_avg - older_avg) / older_avg if older_avg > 0 else 0
            else:
                trend_direction = 'UNKNOWN'
                trend_strength = 0
            
            return {
                'symbol': symbol,
                'trend_data': trend_data,
                'trend_direction': trend_direction,
                'trend_strength': trend_strength,
                'current_volatility': trend_data[-1]['volatility'] if trend_data else None,
                'period_analyzed': days
            }
            
        except Exception as e:
            logger.error(f"Error getting volatility trend for {symbol}: {e}")
            return {}
    
    def _get_current_volatility(self, timeframe_vols: Dict[str, float]) -> float:
        """Get the most appropriate current volatility from available timeframes."""
        # Prefer 20D, then 30D, then 10D, then any available
        for preferred in ['20D', '30D', '10D']:
            if preferred in timeframe_vols:
                return timeframe_vols[preferred]
        
        # Return any available volatility
        return list(timeframe_vols.values())[0] if timeframe_vols else 0.0
    
    def _calculate_volatility_percentile(self, symbol: str, current_vol: float,
                                       prices: pd.Series) -> Optional[float]:
        """Calculate where current volatility ranks historically."""
        try:
            # Calculate 1-year rolling volatility for percentile calculation
            if len(prices) < 252:  # Less than 1 year of data
                return None
            
            rolling_vols = self.vol_calculator.rolling_volatility(prices, window=20)
            rolling_vols = rolling_vols.dropna()
            
            if len(rolling_vols) < 50:  # Need enough data points
                return None
            
            # Calculate percentile
            percentile = (rolling_vols < current_vol).sum() / len(rolling_vols) * 100
            return percentile
            
        except Exception as e:
            logger.error(f"Error calculating volatility percentile: {e}")
            return None
    
    def _determine_volatility_regime(self, percentile: Optional[float]) -> str:
        """Determine volatility regime based on percentile."""
        if percentile is None:
            return 'UNKNOWN'
        
        if percentile <= self.regime_thresholds['LOW']:
            return 'LOW'
        elif percentile <= self.regime_thresholds['NORMAL']:
            return 'NORMAL'
        elif percentile <= self.regime_thresholds['HIGH']:
            return 'HIGH'
        else:
            return 'EXTREME'
    
    def _create_empty_result(self, symbol: str, target_date: str) -> VolatilityResult:
        """Create empty result for error cases."""
        return VolatilityResult(
            symbol=symbol,
            target_date=target_date,
            timeframes={},
            current_volatility=0.0,
            volatility_percentile=None,
            volatility_regime='UNKNOWN',
            data_points_used=0,
            calculation_method='none'
        )
    
    def _is_index_symbol(self, symbol: str) -> bool:
        """Check if symbol is an index."""
        index_keywords = ['NIFTY', 'SENSEX', 'BANKNIFTY', 'FINNIFTY']
        return any(keyword in symbol.upper() for keyword in index_keywords)
    
    def _normalize_index_name(self, symbol: str) -> str:
        """Normalize index name for matching."""
        # Convert to upper case for consistent matching
        normalized = symbol.upper().strip()
        
        # Common mappings
        name_mappings = {
            'NIFTY': 'NIFTY 50',  # Default NIFTY to NIFTY 50
            'NIFTY50': 'NIFTY 50',
            'NIFTY_50': 'NIFTY 50',
            'BANKNIFTY': 'NIFTY BANK',
            'BANK_NIFTY': 'NIFTY BANK',
            'CNXNIFTY': 'NIFTY 50',
        }
        
        # Apply mappings
        if normalized in name_mappings:
            return name_mappings[normalized]
        
        # For exact matches, return as-is
        return symbol


def get_volatility(symbol: str, target_date: Optional[date] = None,
                  windows: Optional[List[int]] = None) -> Dict[str, float]:
    """
    Convenience function to get volatility for a symbol.
    
    Args:
        symbol: Stock/Index symbol
        target_date: Date for calculation
        windows: List of timeframe windows
        
    Returns:
        Dictionary of timeframe -> volatility
    """
    service = VolatilityService()
    result = service.get_volatility(symbol, target_date, windows)
    return result.timeframes


def get_current_volatility(symbol: str, window: int = 20) -> Optional[float]:
    """
    Convenience function to get current volatility for a symbol.
    
    Args:
        symbol: Stock/Index symbol
        window: Timeframe window
        
    Returns:
        Current volatility
    """
    service = VolatilityService()
    result = service.get_volatility(symbol, windows=[window])
    window_key = f'{window}D'
    return result.timeframes.get(window_key)


if __name__ == "__main__":
    # Example usage
    service = VolatilityService()
    
    # Test single symbol
    symbols = ['RELIANCE', 'NIFTY', 'TCS']
    
    for symbol in symbols:
        print(f"\n{symbol} Volatility Analysis:")
        print("=" * 50)
        
        try:
            # Get comprehensive volatility
            result = service.get_volatility(symbol, windows=[10, 20, 30, 60])
            
            print(f"Current Volatility: {result.current_volatility:.4f} ({result.current_volatility*100:.2f}%)")
            print(f"Volatility Regime: {result.volatility_regime}")
            if result.volatility_percentile:
                print(f"Percentile: {result.volatility_percentile:.1f}%")
            print(f"Data Points Used: {result.data_points_used}")
            
            print(f"\nTimeframe Breakdown:")
            for timeframe, vol in result.timeframes.items():
                print(f"  {timeframe}: {vol:.4f} ({vol*100:.2f}%)")
                
        except Exception as e:
            print(f"Error: {e}")
    
    # Test comparison
    print(f"\n\nVolatility Comparison (20-day):")
    print("=" * 50)
    comparison = service.compare_volatilities(['RELIANCE', 'TCS', 'INFY', 'NIFTY'])
    print(comparison.to_string(index=False))