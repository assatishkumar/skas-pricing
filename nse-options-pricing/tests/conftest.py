"""
Pytest configuration and shared fixtures.
"""

import pytest
import pandas as pd
from unittest.mock import Mock


@pytest.fixture
def sample_stock_data():
    """Sample stock price data for testing."""
    return pd.DataFrame({
        'DATE': pd.date_range('2023-01-01', periods=100, freq='D'),
        'OPEN': [2500 + i for i in range(100)],
        'HIGH': [2520 + i for i in range(100)],
        'LOW': [2480 + i for i in range(100)],
        'CLOSE': [2510 + i for i in range(100)],
        'VOLUME': [1000000 for _ in range(100)],
    })


@pytest.fixture
def sample_option_data():
    """Sample option data for testing."""
    return {
        'strike': 2500,
        'call_price': 50.0,
        'put_price': 45.0,
        'call_volume': 1000,
        'put_volume': 800,
    }


@pytest.fixture
def mock_nse_data_fetcher():
    """Mock NSE data fetcher for testing."""
    mock = Mock()
    mock.get_current_price.return_value = 2500.0
    mock.get_historical_data.return_value = pd.DataFrame({
        'CLOSE': [2400, 2450, 2500, 2550, 2600] * 20
    })
    mock.get_risk_free_rate.return_value = 0.06
    return mock


@pytest.fixture
def sample_volatility_data():
    """Sample volatility data for testing."""
    return {
        'symbol': 'TESTSTOCK',
        'current_volatility': 0.20,
        'regime': 'NORMAL',
        'percentile': 60.0,
        'timeframes': {
            '10D': 0.18,
            '20D': 0.20,
            '30D': 0.22
        }
    }


@pytest.fixture
def sample_greeks():
    """Sample Greeks for testing."""
    return {
        'delta': 0.5,
        'gamma': 0.05,
        'theta': -0.8,
        'vega': 1.2,
        'rho': 0.3
    }