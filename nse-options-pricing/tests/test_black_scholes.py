"""
Tests for Black-Scholes model implementation.
"""

import pytest
import numpy as np
from nse_options.models.black_scholes import BlackScholesModel, calculate_option_price


class TestBlackScholesModel:
    """Test suite for BlackScholesModel class."""

    def setup_method(self):
        """Set up test fixtures."""
        self.bs = BlackScholesModel()
        
        # Standard test parameters
        self.S = 100.0  # Stock price
        self.K = 105.0  # Strike price
        self.T = 0.25   # Time to expiry (3 months)
        self.r = 0.05   # Risk-free rate (5%)
        self.sigma = 0.2  # Volatility (20%)
        self.q = 0.0    # Dividend yield

    def test_call_option_price(self):
        """Test call option pricing."""
        price, greeks = calculate_option_price(
            S=self.S, K=self.K, T=self.T, r=self.r, 
            sigma=self.sigma, option_type='call', q=self.q
        )
        
        # Basic sanity checks
        assert price > 0, "Call option price should be positive"
        assert price < self.S, "Call option price should be less than stock price for OTM"
        
        # Greeks checks
        assert 0 < greeks['delta'] < 1, "Call delta should be between 0 and 1"
        assert greeks['gamma'] > 0, "Gamma should be positive"
        assert greeks['theta'] < 0, "Theta should be negative"
        assert greeks['vega'] > 0, "Vega should be positive"

    def test_put_option_price(self):
        """Test put option pricing."""
        price, greeks = calculate_option_price(
            S=self.S, K=self.K, T=self.T, r=self.r,
            sigma=self.sigma, option_type='put', q=self.q
        )
        
        # Basic sanity checks  
        assert price > 0, "Put option price should be positive"
        assert price < self.K, "Put option price should be less than strike for OTM"
        
        # Greeks checks
        assert -1 < greeks['delta'] < 0, "Put delta should be between -1 and 0"
        assert greeks['gamma'] > 0, "Gamma should be positive"
        assert greeks['theta'] < 0, "Theta should be negative"
        assert greeks['vega'] > 0, "Vega should be positive"

    def test_put_call_parity(self):
        """Test put-call parity relationship."""
        call_price, _ = calculate_option_price(
            S=self.S, K=self.K, T=self.T, r=self.r,
            sigma=self.sigma, option_type='call', q=self.q
        )
        
        put_price, _ = calculate_option_price(
            S=self.S, K=self.K, T=self.T, r=self.r,
            sigma=self.sigma, option_type='put', q=self.q
        )
        
        # Put-call parity: C - P = S - K * e^(-rT)
        parity_diff = call_price - put_price
        expected_diff = self.S - self.K * np.exp(-self.r * self.T)
        
        assert abs(parity_diff - expected_diff) < 1e-10, "Put-call parity violated"

    def test_implied_volatility(self):
        """Test implied volatility calculation."""
        # Calculate theoretical price
        target_price, _ = calculate_option_price(
            S=self.S, K=self.K, T=self.T, r=self.r,
            sigma=self.sigma, option_type='call', q=self.q
        )
        
        # Calculate implied volatility
        implied_vol = self.bs.implied_volatility(
            market_price=target_price,
            S=self.S, K=self.K, T=self.T, r=self.r,
            option_type='call', q=self.q
        )
        
        # Should match original volatility
        assert abs(implied_vol - self.sigma) < 1e-6, "Implied volatility calculation failed"

    def test_edge_cases(self):
        """Test edge cases and boundary conditions."""
        # Zero time to expiry
        price, _ = calculate_option_price(
            S=self.S, K=self.K, T=0.0, r=self.r,
            sigma=self.sigma, option_type='call', q=self.q
        )
        expected = max(self.S - self.K, 0)
        assert abs(price - expected) < 1e-10, "Zero time to expiry failed"
        
        # Very high volatility
        price, _ = calculate_option_price(
            S=self.S, K=self.K, T=self.T, r=self.r,
            sigma=2.0, option_type='call', q=self.q
        )
        assert price > 0, "High volatility case failed"

    def test_invalid_inputs(self):
        """Test handling of invalid inputs."""
        with pytest.raises(ValueError):
            calculate_option_price(
                S=-100, K=self.K, T=self.T, r=self.r,
                sigma=self.sigma, option_type='call', q=self.q
            )
        
        with pytest.raises(ValueError):
            calculate_option_price(
                S=self.S, K=self.K, T=-0.1, r=self.r,
                sigma=self.sigma, option_type='call', q=self.q
            )
        
        with pytest.raises(ValueError):
            calculate_option_price(
                S=self.S, K=self.K, T=self.T, r=self.r,
                sigma=-0.1, option_type='call', q=self.q
            )

    def test_moneyness_effects(self):
        """Test how moneyness affects option pricing."""
        # ITM call should be more expensive than OTM call
        itm_price, _ = calculate_option_price(
            S=110, K=100, T=self.T, r=self.r,
            sigma=self.sigma, option_type='call', q=self.q
        )
        
        otm_price, _ = calculate_option_price(
            S=90, K=100, T=self.T, r=self.r,
            sigma=self.sigma, option_type='call', q=self.q
        )
        
        assert itm_price > otm_price, "ITM call should be more expensive than OTM call"