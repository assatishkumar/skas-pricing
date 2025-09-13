"""
Volatility Calculator Module

This module provides functions to calculate historical volatility from stock price data.
Volatility is a key parameter in the Black-Scholes option pricing model.
"""

import pandas as pd
import numpy as np
import math
from datetime import date, timedelta
from typing import Optional, List, Dict
import logging

logger = logging.getLogger(__name__)


class VolatilityCalculator:
    """
    Calculate various types of volatility from historical stock data.
    """
    
    @staticmethod
    def calculate_returns(prices: pd.Series, return_type: str = 'log') -> pd.Series:
        """
        Calculate returns from price series.
        
        Args:
            prices: Series of stock prices
            return_type: 'log' for log returns, 'simple' for simple returns
            
        Returns:
            Series of returns
        """
        if return_type == 'log':
            return np.log(prices / prices.shift(1)).dropna()
        elif return_type == 'simple':
            return (prices / prices.shift(1) - 1).dropna()
        else:
            raise ValueError("return_type must be 'log' or 'simple'")
    
    @staticmethod
    def historical_volatility(prices: pd.Series, window: int = 30, 
                            return_type: str = 'log', annualize: bool = True) -> float:
        """
        Calculate historical volatility from price series.
        
        Args:
            prices: Series of stock prices
            window: Number of periods to use for calculation
            return_type: 'log' for log returns, 'simple' for simple returns
            annualize: Whether to annualize the volatility
            
        Returns:
            Historical volatility
        """
        if len(prices) < window + 1:
            raise ValueError(f"Need at least {window + 1} price points")
        
        # Calculate returns
        returns = VolatilityCalculator.calculate_returns(prices[-window-1:], return_type)
        
        # Calculate volatility (standard deviation of returns)
        volatility = returns.std()
        
        # Annualize if requested (assuming 252 trading days per year)
        if annualize:
            volatility *= math.sqrt(252)
        
        return volatility
    
    @staticmethod
    def rolling_volatility(prices: pd.Series, window: int = 30, 
                          return_type: str = 'log', annualize: bool = True) -> pd.Series:
        """
        Calculate rolling volatility from price series.
        
        Args:
            prices: Series of stock prices
            window: Rolling window size
            return_type: 'log' for log returns, 'simple' for simple returns
            annualize: Whether to annualize the volatility
            
        Returns:
            Series of rolling volatility values
        """
        returns = VolatilityCalculator.calculate_returns(prices, return_type)
        rolling_vol = returns.rolling(window=window).std()
        
        if annualize:
            rolling_vol *= math.sqrt(252)
        
        return rolling_vol
    
    @staticmethod
    def garch_volatility(returns: pd.Series, alpha: float = 0.1, 
                        beta: float = 0.85) -> pd.Series:
        """
        Calculate GARCH(1,1) volatility.
        
        Args:
            returns: Series of returns
            alpha: Alpha parameter for GARCH
            beta: Beta parameter for GARCH
            
        Returns:
            Series of GARCH volatility estimates
        """
        # Initialize variance with unconditional variance
        omega = 1e-6  # Small constant
        var_series = [returns.var()]
        
        for i in range(1, len(returns)):
            # GARCH(1,1): var_t = omega + alpha * return_{t-1}^2 + beta * var_{t-1}
            var_t = omega + alpha * (returns.iloc[i-1] ** 2) + beta * var_series[i-1]
            var_series.append(var_t)
        
        volatility = pd.Series(np.sqrt(var_series), index=returns.index)
        return volatility
    
    @staticmethod
    def ewma_volatility(returns: pd.Series, lambda_param: float = 0.94) -> pd.Series:
        """
        Calculate Exponentially Weighted Moving Average (EWMA) volatility.
        
        Args:
            returns: Series of returns
            lambda_param: Decay parameter (RiskMetrics uses 0.94)
            
        Returns:
            Series of EWMA volatility estimates
        """
        var_series = [returns.iloc[0] ** 2]
        
        for i in range(1, len(returns)):
            var_t = lambda_param * var_series[i-1] + (1 - lambda_param) * (returns.iloc[i-1] ** 2)
            var_series.append(var_t)
        
        volatility = pd.Series(np.sqrt(var_series), index=returns.index)
        return volatility
    
    @staticmethod
    def parkinson_volatility(high: pd.Series, low: pd.Series, 
                           window: int = 30, annualize: bool = True) -> float:
        """
        Calculate Parkinson volatility estimator using high-low prices.
        
        Args:
            high: Series of high prices
            low: Series of low prices
            window: Number of periods
            annualize: Whether to annualize the volatility
            
        Returns:
            Parkinson volatility estimate
        """
        if len(high) != len(low) or len(high) < window:
            raise ValueError("High and low series must have same length and >= window")
        
        # Use last 'window' periods
        high_recent = high[-window:]
        low_recent = low[-window:]
        
        # Parkinson estimator: sum of (ln(H/L))^2
        parkinson_sum = np.sum(np.log(high_recent / low_recent) ** 2)
        volatility = math.sqrt(parkinson_sum / (4 * math.log(2) * window))
        
        if annualize:
            volatility *= math.sqrt(252)
        
        return volatility
    
    @staticmethod
    def garman_klass_volatility(open_prices: pd.Series, high: pd.Series, 
                              low: pd.Series, close: pd.Series,
                              window: int = 30, annualize: bool = True) -> float:
        """
        Calculate Garman-Klass volatility estimator using OHLC data.
        
        Args:
            open_prices: Series of opening prices
            high: Series of high prices
            low: Series of low prices
            close: Series of closing prices
            window: Number of periods
            annualize: Whether to annualize the volatility
            
        Returns:
            Garman-Klass volatility estimate
        """
        if not all(len(s) >= window for s in [open_prices, high, low, close]):
            raise ValueError("All price series must have length >= window")
        
        # Use last 'window' periods
        o = open_prices[-window:]
        h = high[-window:]
        l = low[-window:]
        c = close[-window:]
        
        # Garman-Klass estimator
        term1 = 0.5 * np.log(h / l) ** 2
        term2 = (2 * math.log(2) - 1) * np.log(c / o) ** 2
        
        gk_sum = np.sum(term1 - term2)
        volatility = math.sqrt(gk_sum / window)
        
        if annualize:
            volatility *= math.sqrt(252)
        
        return volatility
    
    @staticmethod
    def volatility_surface(prices_dict: Dict[str, pd.Series], windows: List[int],
                          return_type: str = 'log') -> pd.DataFrame:
        """
        Create volatility surface for multiple assets and time windows.
        
        Args:
            prices_dict: Dictionary of asset_name -> price series
            windows: List of windows to calculate volatility for
            return_type: Type of returns to use
            
        Returns:
            DataFrame with volatility surface
        """
        vol_data = {}
        
        for asset, prices in prices_dict.items():
            vol_data[asset] = []
            for window in windows:
                try:
                    vol = VolatilityCalculator.historical_volatility(
                        prices, window=window, return_type=return_type
                    )
                    vol_data[asset].append(vol)
                except ValueError:
                    vol_data[asset].append(np.nan)
        
        vol_df = pd.DataFrame(vol_data, index=[f"{w}D" for w in windows])
        return vol_df
    
    @staticmethod
    def volatility_cone(prices: pd.Series, windows: List[int],
                       quantiles: List[float] = [0.1, 0.25, 0.5, 0.75, 0.9]) -> pd.DataFrame:
        """
        Create volatility cone showing distribution of volatilities across different windows.
        
        Args:
            prices: Series of stock prices
            windows: List of windows to analyze
            quantiles: Quantiles to calculate
            
        Returns:
            DataFrame with volatility cone data
        """
        cone_data = []
        
        for window in windows:
            if len(prices) < window * 5:  # Need enough data
                continue
                
            rolling_vol = VolatilityCalculator.rolling_volatility(prices, window)
            rolling_vol = rolling_vol.dropna()
            
            if len(rolling_vol) > 0:
                vol_stats = {}
                vol_stats['window'] = window
                for q in quantiles:
                    vol_stats[f'p{int(q*100)}'] = rolling_vol.quantile(q)
                vol_stats['current'] = rolling_vol.iloc[-1]
                cone_data.append(vol_stats)
        
        return pd.DataFrame(cone_data)


class VolatilityForecaster:
    """
    Forecast future volatility using various models.
    """
    
    @staticmethod
    def simple_forecast(historical_vol: float, forecast_days: int,
                       mean_reversion_speed: float = 0.1,
                       long_term_vol: float = 0.2) -> List[float]:
        """
        Simple mean-reverting volatility forecast.
        
        Args:
            historical_vol: Current historical volatility
            forecast_days: Number of days to forecast
            mean_reversion_speed: Speed of mean reversion
            long_term_vol: Long-term average volatility
            
        Returns:
            List of forecasted volatilities
        """
        forecasts = []
        current_vol = historical_vol
        
        for day in range(forecast_days):
            # Mean reversion formula: vol_t+1 = vol_t + speed * (long_term - vol_t)
            current_vol = current_vol + mean_reversion_speed * (long_term_vol - current_vol)
            forecasts.append(current_vol)
        
        return forecasts
    
    @staticmethod
    def regime_switching_forecast(returns: pd.Series, forecast_days: int) -> Dict[str, List[float]]:
        """
        Simple regime-switching volatility forecast.
        
        Args:
            returns: Historical returns
            forecast_days: Number of days to forecast
            
        Returns:
            Dictionary with high/low regime forecasts
        """
        # Simple implementation: classify periods by volatility level
        rolling_vol = returns.rolling(30).std() * math.sqrt(252)
        median_vol = rolling_vol.median()
        
        high_regime_vol = rolling_vol[rolling_vol > median_vol].mean()
        low_regime_vol = rolling_vol[rolling_vol <= median_vol].mean()
        
        # Assume current regime continues (simplified)
        current_vol = rolling_vol.iloc[-1]
        if current_vol > median_vol:
            forecast = [high_regime_vol] * forecast_days
            regime = 'high'
        else:
            forecast = [low_regime_vol] * forecast_days
            regime = 'low'
        
        return {
            'regime': regime,
            'forecast': forecast,
            'high_regime_vol': high_regime_vol,
            'low_regime_vol': low_regime_vol
        }


if __name__ == "__main__":
    # Example usage
    import numpy as np
    
    # Generate sample price data
    np.random.seed(42)
    dates = pd.date_range('2023-01-01', periods=100, freq='D')
    prices = pd.Series(100 * np.exp(np.cumsum(np.random.normal(0, 0.02, 100))), index=dates)
    
    calc = VolatilityCalculator()
    
    # Calculate different types of volatility
    hist_vol = calc.historical_volatility(prices, window=30)
    print(f"30-day Historical Volatility: {hist_vol:.4f}")
    
    # Rolling volatility
    rolling_vol = calc.rolling_volatility(prices, window=20)
    print(f"Current 20-day Rolling Volatility: {rolling_vol.iloc[-1]:.4f}")
    
    # Volatility cone
    cone = calc.volatility_cone(prices, windows=[10, 20, 30, 60])
    print("\nVolatility Cone:")
    print(cone)