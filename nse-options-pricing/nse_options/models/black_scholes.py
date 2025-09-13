"""
Black-Scholes Option Pricing Model Implementation

This module provides functions to calculate option prices using the Black-Scholes model.
The model calculates theoretical prices for European-style options.
"""

import math
from typing import Tuple
from scipy.stats import norm
import numpy as np


class BlackScholesModel:
    """
    Black-Scholes option pricing model implementation.
    
    The Black-Scholes model is used to calculate the theoretical price of options.
    It assumes the stock price follows a geometric Brownian motion with constant
    drift and volatility.
    """
    
    @staticmethod
    def d1(S: float, K: float, T: float, r: float, sigma: float) -> float:
        """
        Calculate d1 parameter for Black-Scholes formula.
        
        Args:
            S: Current stock price
            K: Strike price
            T: Time to expiration (in years)
            r: Risk-free interest rate
            sigma: Volatility of the underlying asset
            
        Returns:
            d1 value
        """
        return (math.log(S / K) + (r + 0.5 * sigma ** 2) * T) / (sigma * math.sqrt(T))
    
    @staticmethod
    def d2(S: float, K: float, T: float, r: float, sigma: float) -> float:
        """
        Calculate d2 parameter for Black-Scholes formula.
        
        Args:
            S: Current stock price
            K: Strike price
            T: Time to expiration (in years)
            r: Risk-free interest rate
            sigma: Volatility of the underlying asset
            
        Returns:
            d2 value
        """
        return BlackScholesModel.d1(S, K, T, r, sigma) - sigma * math.sqrt(T)
    
    @staticmethod
    def call_price(S: float, K: float, T: float, r: float, sigma: float, q: float = 0) -> float:
        """
        Calculate European call option price using Black-Scholes formula.
        
        Args:
            S: Current stock price
            K: Strike price
            T: Time to expiration (in years)
            r: Risk-free interest rate
            sigma: Volatility of the underlying asset
            q: Dividend yield (default: 0)
            
        Returns:
            Call option price
        """
        if T <= 0:
            return max(S - K, 0)
        
        # Adjust stock price for dividends
        S_adj = S * math.exp(-q * T)
        
        d1_val = BlackScholesModel.d1(S_adj, K, T, r, sigma)
        d2_val = BlackScholesModel.d2(S_adj, K, T, r, sigma)
        
        call_price = (S_adj * norm.cdf(d1_val) - 
                     K * math.exp(-r * T) * norm.cdf(d2_val))
        
        return call_price
    
    @staticmethod
    def put_price(S: float, K: float, T: float, r: float, sigma: float, q: float = 0) -> float:
        """
        Calculate European put option price using Black-Scholes formula.
        
        Args:
            S: Current stock price
            K: Strike price
            T: Time to expiration (in years)
            r: Risk-free interest rate
            sigma: Volatility of the underlying asset
            q: Dividend yield (default: 0)
            
        Returns:
            Put option price
        """
        if T <= 0:
            return max(K - S, 0)
        
        # Adjust stock price for dividends
        S_adj = S * math.exp(-q * T)
        
        d1_val = BlackScholesModel.d1(S_adj, K, T, r, sigma)
        d2_val = BlackScholesModel.d2(S_adj, K, T, r, sigma)
        
        put_price = (K * math.exp(-r * T) * norm.cdf(-d2_val) - 
                    S_adj * norm.cdf(-d1_val))
        
        return put_price
    
    @staticmethod
    def option_greeks(S: float, K: float, T: float, r: float, sigma: float, 
                     option_type: str = 'call', q: float = 0) -> dict:
        """
        Calculate option Greeks (Delta, Gamma, Theta, Vega, Rho).
        
        Args:
            S: Current stock price
            K: Strike price
            T: Time to expiration (in years)
            r: Risk-free interest rate
            sigma: Volatility of the underlying asset
            option_type: 'call' or 'put'
            q: Dividend yield (default: 0)
            
        Returns:
            Dictionary containing Greeks values
        """
        if T <= 0:
            return {'delta': 0, 'gamma': 0, 'theta': 0, 'vega': 0, 'rho': 0}
        
        # Adjust stock price for dividends
        S_adj = S * math.exp(-q * T)
        
        d1_val = BlackScholesModel.d1(S_adj, K, T, r, sigma)
        d2_val = BlackScholesModel.d2(S_adj, K, T, r, sigma)
        
        # Delta
        if option_type.lower() == 'call':
            delta = math.exp(-q * T) * norm.cdf(d1_val)
        else:
            delta = math.exp(-q * T) * (norm.cdf(d1_val) - 1)
        
        # Gamma (same for calls and puts)
        gamma = (math.exp(-q * T) * norm.pdf(d1_val)) / (S * sigma * math.sqrt(T))
        
        # Theta
        term1 = -(S * norm.pdf(d1_val) * sigma * math.exp(-q * T)) / (2 * math.sqrt(T))
        term2 = q * S * math.exp(-q * T)
        term3 = r * K * math.exp(-r * T)
        
        if option_type.lower() == 'call':
            theta = term1 - term2 * norm.cdf(d1_val) - term3 * norm.cdf(d2_val)
        else:
            theta = term1 + term2 * norm.cdf(-d1_val) + term3 * norm.cdf(-d2_val)
        
        # Convert to per day
        theta = theta / 365
        
        # Vega (same for calls and puts)
        vega = S * math.exp(-q * T) * norm.pdf(d1_val) * math.sqrt(T) / 100
        
        # Rho
        if option_type.lower() == 'call':
            rho = K * T * math.exp(-r * T) * norm.cdf(d2_val) / 100
        else:
            rho = -K * T * math.exp(-r * T) * norm.cdf(-d2_val) / 100
        
        return {
            'delta': delta,
            'gamma': gamma,
            'theta': theta,
            'vega': vega,
            'rho': rho
        }
    
    @staticmethod
    def implied_volatility(market_price: float, S: float, K: float, T: float, 
                          r: float, option_type: str = 'call', q: float = 0,
                          max_iterations: int = 100, tolerance: float = 1e-6) -> float:
        """
        Calculate implied volatility using Newton-Raphson method.
        
        Args:
            market_price: Market price of the option
            S: Current stock price
            K: Strike price
            T: Time to expiration (in years)
            r: Risk-free interest rate
            option_type: 'call' or 'put'
            q: Dividend yield (default: 0)
            max_iterations: Maximum number of iterations
            tolerance: Convergence tolerance
            
        Returns:
            Implied volatility
        """
        if T <= 0:
            return 0
        
        # Initial guess for volatility
        sigma = 0.3
        
        for i in range(max_iterations):
            if option_type.lower() == 'call':
                price = BlackScholesModel.call_price(S, K, T, r, sigma, q)
            else:
                price = BlackScholesModel.put_price(S, K, T, r, sigma, q)
            
            # Calculate vega (derivative of price with respect to volatility)
            vega = S * math.exp(-q * T) * norm.pdf(BlackScholesModel.d1(S * math.exp(-q * T), K, T, r, sigma)) * math.sqrt(T)
            
            if abs(vega) < tolerance:
                break
            
            # Newton-Raphson update
            sigma_new = sigma - (price - market_price) / vega
            
            if abs(sigma_new - sigma) < tolerance:
                return sigma_new
            
            sigma = max(sigma_new, 0.001)  # Ensure volatility stays positive
        
        return sigma


def calculate_option_price(S: float, K: float, T: float, r: float, sigma: float,
                          option_type: str = 'call', q: float = 0) -> Tuple[float, dict]:
    """
    Convenience function to calculate option price and Greeks.
    
    Args:
        S: Current stock price
        K: Strike price
        T: Time to expiration (in years)
        r: Risk-free interest rate
        sigma: Volatility of the underlying asset
        option_type: 'call' or 'put'
        q: Dividend yield (default: 0)
        
    Returns:
        Tuple of (option_price, greeks_dict)
        
    Raises:
        ValueError: If input parameters are invalid
    """
    # Input validation
    if S <= 0:
        raise ValueError("Stock price must be positive")
    if K <= 0:
        raise ValueError("Strike price must be positive")
    if T < 0:
        raise ValueError("Time to expiration cannot be negative")
    if sigma < 0:
        raise ValueError("Volatility cannot be negative")
    if option_type.lower() not in ['call', 'put']:
        raise ValueError("Option type must be 'call' or 'put'")
    
    model = BlackScholesModel()
    
    if option_type.lower() == 'call':
        price = model.call_price(S, K, T, r, sigma, q)
    else:
        price = model.put_price(S, K, T, r, sigma, q)
    
    greeks = model.option_greeks(S, K, T, r, sigma, option_type, q)
    
    return price, greeks


def calculate_implied_volatility(market_price: float, S: float, K: float, T: float, 
                               r: float, option_type: str = 'call', q: float = 0,
                               max_iterations: int = 100, tolerance: float = 1e-6) -> float:
    """
    Convenience function to calculate implied volatility.
    
    Args:
        market_price: Market price of the option
        S: Current stock price
        K: Strike price
        T: Time to expiration (in years)
        r: Risk-free interest rate
        option_type: 'call' or 'put'
        q: Dividend yield (default: 0)
        max_iterations: Maximum number of iterations
        tolerance: Convergence tolerance
        
    Returns:
        Implied volatility
    """
    model = BlackScholesModel()
    return model.implied_volatility(market_price, S, K, T, r, option_type, q, max_iterations, tolerance)


if __name__ == "__main__":
    # Example usage
    S = 100    # Current stock price
    K = 105    # Strike price
    T = 0.25   # Time to expiration (3 months)
    r = 0.05   # Risk-free rate (5%)
    sigma = 0.2  # Volatility (20%)
    
    call_price, call_greeks = calculate_option_price(S, K, T, r, sigma, 'call')
    put_price, put_greeks = calculate_option_price(S, K, T, r, sigma, 'put')
    
    print(f"Call Price: {call_price:.4f}")
    print(f"Put Price: {put_price:.4f}")
    print(f"Call Delta: {call_greeks['delta']:.4f}")
    print(f"Put Delta: {put_greeks['delta']:.4f}")