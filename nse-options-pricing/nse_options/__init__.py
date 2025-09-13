"""
NSE Options Pricing Library

A comprehensive Python library for calculating theoretical option premiums using the 
Black-Scholes model with real-time and historical NSE data.

Main Classes:
    OptionCalculator: Primary interface for option pricing and analysis
    BlackScholesModel: Core Black-Scholes implementation
    VolatilityService: Advanced volatility analysis
    LotSizeManager: Historical lot size lookup
    StrikePatternGenerator: NSE-compliant strike generation

Quick Start:
    >>> from nse_options import OptionCalculator
    >>> calc = OptionCalculator()
    >>> result = calc.calculate_premium(
    ...     symbol="RELIANCE",
    ...     strike=2500,
    ...     as_of_date="2024-01-15", 
    ...     option_type="call",
    ...     expiry="2024-01-25"
    ... )
    >>> print(f"Premium: Rs{result['theoretical_price']:.2f}")

For more examples and documentation, visit:
https://github.com/your-username/nse-options-pricing
"""

__version__ = "1.0.0"
__author__ = "NSE Options Pricing Contributors"
__email__ = "noreply@example.com"
__license__ = "MIT"

# Main API exports
from .option_calculator import OptionCalculator

# Core models
from .models import (
    BlackScholesModel,
    calculate_option_price,
    calculate_implied_volatility,
)

# Data utilities
from .data import (
    NSEDataFetcher,
    OptionDataProcessor,
)

# Analysis tools
from .analysis import (
    VolatilityCalculator,
    VolatilityService,
    VolatilityResult,
    get_volatility,
    get_current_volatility,
    OptionPriceComparator,
)

# Utility functions
from .utils import (
    LotSizeManager,
    get_lot_size,
    get_lot_value,
    StrikePatternGenerator,
    get_typical_strikes,
    get_atm_strike,
)

# Expiry calculation utilities
from .utils.expiry_calendar import (
    get_monthly_expiry,
    get_next_monthly_expiry,
    get_weekly_expiry,
    get_expiry_dates_for_range,
    is_expiry_date,
)

# Public API - only expose what users should use
__all__ = [
    # Version info
    "__version__",
    
    # Main interface
    "OptionCalculator",
    
    # Core models
    "BlackScholesModel",
    "calculate_option_price",
    "calculate_implied_volatility",
    
    # Data access
    "NSEDataFetcher",
    "OptionDataProcessor",
    
    # Analysis tools
    "VolatilityCalculator",
    "VolatilityService", 
    "VolatilityResult",
    "get_volatility",
    "get_current_volatility",
    "OptionPriceComparator",
    
    # Utilities
    "LotSizeManager",
    "get_lot_size",
    "get_lot_value",
    "StrikePatternGenerator", 
    "get_typical_strikes",
    "get_atm_strike",
    
    # Expiry calculations
    "get_monthly_expiry",
    "get_next_monthly_expiry", 
    "get_weekly_expiry",
    "get_expiry_dates_for_range",
    "is_expiry_date",
]

# Library metadata
__package_info__ = {
    "name": "nse-options-pricing",
    "version": __version__,
    "description": "NSE Options Pricing using Black-Scholes with real-time data",
    "author": __author__,
    "license": __license__,
    "python_requires": ">=3.8",
    "homepage": "https://github.com/your-username/nse-options-pricing",
}