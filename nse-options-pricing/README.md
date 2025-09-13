# NSE Options Pricing Library

[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)

A comprehensive Python library for calculating theoretical option premiums using the Black-Scholes model with real-time and historical NSE (National Stock Exchange of India) data, featuring intelligent caching and full support for both stocks and indices.

## 🚀 Features

- **📊 Option Premium Calculation**: Black-Scholes pricing with real NSE data
- **📈 Index Support**: Full support for NIFTY 50, BANKNIFTY, and other major indices
- **⚡ Intelligent Caching**: Automatic data caching with gap-filling for optimal performance
- **📉 Volatility Analysis**: Historical and implied volatility calculations
- **🎯 Strike Analysis**: ATM strike detection and realistic strike patterns
- **📦 Lot Size Management**: Historical lot size lookup for accurate position sizing
- **🖥️ CLI Interface**: Complete command-line interface for all operations
- **🎯 Simple Compare Tool**: One-command option price comparison with beautiful HTML reports

## 📦 Installation

### Prerequisites

```bash
pip install pandas numpy scipy jugaad-data duckdb pyarrow
```

### Install the Library

```bash
# Clone the repository
git clone https://github.com/your-username/nse-options-pricing.git
cd nse-options-pricing

# Install in development mode
pip install -e .
```

## 🚀 Quick Start

### 🎯 Simple Option Price Comparison (Recommended)

For quick analysis, use our simple comparison tool:

```bash
# Compare NIFTY options for January 2024
python simple_compare.py NIFTY --start 2024-01-01 --end 2024-01-31

# Compare ITC stock options
python simple_compare.py ITC --start 2024-02-01 --end 2024-02-15

# Compare specific strike price
python simple_compare.py BAJFINANCE --start 2024-01-15 --end 2024-01-30 --strike 7500

# Compare PUT options
python simple_compare.py NIFTY --start 2024-01-01 --end 2024-01-31 --type put
```

**Features of Simple Tool:**
- ✅ **One command**: Get beautiful HTML reports instantly
- ✅ **Auto-opens in browser**: No need to hunt for files
- ✅ **Professional reports**: Summary cards, interactive charts, detailed tables
- ✅ **Smart defaults**: Auto-selects ATM strikes and appropriate expiries
- ✅ **Mobile friendly**: Works on all devices

### Library Usage

```python
from nse_options import OptionCalculator

# Initialize calculator
calc = OptionCalculator()

# Calculate NIFTY call option premium
result = calc.calculate_premium(
    symbol="NIFTY",
    strike=24000,
    as_of_date="2024-01-15", 
    option_type="call",
    expiry="2024-01-25"
)

print(f"Premium: ₹{result['theoretical_price']:.2f}")
print(f"Delta: {result['greeks']['delta']:.4f}")
```

### CLI Usage

```bash
# Calculate option premium
python -m nse_options.cli calculate --symbol NIFTY --strike 24000 --as-of-date 2024-01-15 --expiry 2024-01-25 --type call

# Get current or historical stock/index price
python -m nse_options.cli price --symbol RELIANCE --date 2024-01-15 --detailed

# Monthly analysis
python -m nse_options.cli monthly --indexes-only

# Cache warming for faster performance
python -m nse_options.cli cache warm --symbols NIFTY --start-date 2024-01-01 --end-date 2024-12-31
```

## 📚 Comprehensive Guide

### 1. Option Premium Calculation

#### Basic Usage

```python
from nse_options import OptionCalculator

calc = OptionCalculator()

# For stocks
result = calc.calculate_premium(
    symbol="RELIANCE",
    strike=2500,
    as_of_date="2024-01-15",
    option_type="call",  # or "put"
    expiry="2024-01-25"
)

# For indices (NIFTY, BANKNIFTY, etc.)
result = calc.calculate_premium(
    symbol="NIFTY",
    strike=24000,
    as_of_date="2024-01-15",
    option_type="put",
    expiry="2024-01-25"
)
```

#### Advanced Options

```python
result = calc.calculate_premium(
    symbol="NIFTY",
    strike=24000,
    as_of_date="2024-01-15",
    option_type="call",
    expiry="2024-01-25",
    volatility_window=30,           # Days for volatility calculation
    custom_volatility=0.25,         # Override calculated volatility
    custom_risk_free_rate=0.065,    # Override default risk-free rate
    dividend_yield=0.0              # Dividend yield (default: 0 for indices)
)

# Access detailed results
print(f"Theoretical Price: ₹{result['theoretical_price']:.2f}")
print(f"Stock Price: ₹{result['stock_price']:.2f}")
print(f"Volatility: {result['volatility']:.2%}")

# Greeks
greeks = result['greeks']
print(f"Delta: {greeks['delta']:.4f}")
print(f"Gamma: {greeks['gamma']:.4f}")
print(f"Theta: {greeks['theta']:.4f}")
print(f"Vega: {greeks['vega']:.4f}")
print(f"Rho: {greeks['rho']:.4f}")
```

### 2. Volatility Analysis

```python
from nse_options import VolatilityService

vol_service = VolatilityService()

# Get comprehensive volatility analysis
vol_result = vol_service.get_volatility(
    symbol="NIFTY",
    as_of_date=date(2024, 1, 15),
    windows=[10, 20, 30, 60]  # Multiple timeframes
)

print(f"20-day volatility: {vol_result.timeframes['20D']:.2%}")
print(f"Volatility regime: {vol_result.volatility_regime}")
```

### 3. Data Fetching

```python
from nse_options import NSEDataFetcher
from datetime import date, timedelta

fetcher = NSEDataFetcher()

# Stock data
stock_data = fetcher.get_historical_data(
    symbol="RELIANCE",
    from_date=date(2024, 1, 1),
    to_date=date(2024, 1, 31)
)

# Index data (automatically cached)
nifty_data = fetcher.get_historical_index_data(
    index_name="NIFTY 50",
    from_date=date(2024, 1, 1),
    to_date=date(2024, 1, 31)
)

# Current prices
current_price = fetcher.get_current_price("RELIANCE")
nifty_price = fetcher.get_index_current_price("NIFTY 50")
```

### 4. Strike and Lot Size Utilities

```python
from nse_options import get_typical_strikes, get_atm_strike, get_lot_size

# Get typical strikes around current price
strikes = get_typical_strikes("NIFTY", current_price=24000)
print(f"Suggested strikes: {strikes}")

# Get ATM strike
atm_strike = get_atm_strike("NIFTY", current_price=24000)
print(f"ATM Strike: {atm_strike}")

# Get lot size for position sizing
lot_size = get_lot_size("NIFTY", date(2024, 1, 15))
print(f"Lot size: {lot_size}")
```

## 🖥️ Command Line Interface

The library provides two ways to use the CLI:

### 1. Simple Comparison Tool (Recommended)

```bash
# Basic usage - opens beautiful HTML report automatically
python simple_compare.py NIFTY --start 2024-01-01 --end 2024-01-31

# With custom options
python simple_compare.py ITC --start 2024-02-01 --end 2024-02-15 --strike 500 --type put --output my_report.html
```

### 2. Advanced CLI Commands

```bash
# Option calculations
python -m nse_options.cli calculate --symbol NIFTY --strike 24000 --as-of-date 2024-01-15 --expiry 2024-01-25 --type call

# Stock/Index price lookup (NEW)
python -m nse_options.cli price --symbol RELIANCE                              # Current price
python -m nse_options.cli price --symbol RELIANCE --date 2024-01-15           # Historical price  
python -m nse_options.cli price --symbol RELIANCE --date 2024-01-15 --detailed # OHLCV data
python -m nse_options.cli price --symbol NIFTY --date 2024-01-15              # Index price

# Batch analysis
python -m nse_options.cli batch --symbol NIFTY --strikes 23500,24000,24500 --as-of-date 2024-01-15 --expiry 2024-01-25 --type call

# Monthly analysis
python -m nse_options.cli monthly --symbols RELIANCE,TCS,INFY --month 2024-01

# Volatility analysis
python -m nse_options.cli vol-analysis --symbol NIFTY --windows 10,20,30 --trend

# Cache management
python -m nse_options.cli cache warm --symbols NIFTY,BANKNIFTY --start-date 2024-01-01 --end-date 2024-12-31
```

See [CLI_COMMANDS_REFERENCE.md](CLI_COMMANDS_REFERENCE.md) for complete command documentation.

## 📊 Simple Tool Report Features

The simple comparison tool generates professional HTML reports with:

### 📈 **Summary Cards**
- Average error between theoretical and market prices
- Error percentage and correlation
- Model accuracy score

### 📉 **Interactive Charts**
- Price comparison over time (theoretical vs market)
- Stock price movement during the period
- Hover for detailed values (powered by Plotly.js)

### 📋 **Detailed Table**
- Date-wise comparison with strike prices
- Theoretical vs market prices with differences
- Option Greeks (Delta, etc.)

## 📈 Supported Symbols

### Indices:
- `NIFTY` (NIFTY 50)
- `BANKNIFTY` (NIFTY BANK)  
- `FINNIFTY` (NIFTY FINANCIAL)

### Stocks:
- `ITC`, `RELIANCE`, `TCS`, `INFY`
- `BAJFINANCE`, `BAJAJFINSV`
- `HDFCBANK`, `ICICIBANK`, `SBIN`
- Any other NSE F&O stock

## Core Components

### 1. Black-Scholes Model
- European call/put option pricing
- Greeks calculation (Delta, Gamma, Theta, Vega, Rho)
- Simulated option chain generation for backtesting

### 2. Data Fetcher
- Live NSE stock quotes via jugaad-data
- Historical stock and index data retrieval
- Intelligent caching with automatic gap-filling
- Simulated option chains with realistic NSE strike intervals

### 3. Volatility Calculator
- Historical volatility calculation
- Multiple timeframe analysis
- Volatility regime identification

### 4. Option Calculator
- Main pricing engine integrating all components
- Handles live and historical calculations
- Supports custom parameters
- Comprehensive error handling

## Key Parameters

### Required Parameters
- `symbol`: NSE stock symbol (e.g., "RELIANCE", "TCS", "NIFTY")
- `strike`: Option strike price
- `as_of_date`: Calculation date (YYYY-MM-DD format)
- `expiry`: Option expiry date (YYYY-MM-DD format)
- `option_type`: "call" or "put"

### Optional Parameters
- `custom_volatility`: Override historical volatility
- `custom_risk_free_rate`: Override default risk-free rate
- `dividend_yield`: Annual dividend yield (default: 0)
- `volatility_window`: Days for volatility calculation (default: 30)

## Output Format

### Single Option Result
```json
{
  "symbol": "RELIANCE",
  "strike": 2500,
  "as_of_date": "2024-01-15",
  "expiry": "2024-01-25",
  "option_type": "call",
  "stock_price": 2485.50,
  "theoretical_price": 42.75,
  "volatility": 0.2156,
  "risk_free_rate": 0.06,
  "time_to_expiry_days": 10,
  "greeks": {
    "delta": 0.5234,
    "gamma": 0.0018,
    "theta": -2.45,
    "vega": 8.92,
    "rho": 6.78
  }
}
```

## Recent Updates

### 🆕 Enhanced Price Command (NEW)
- **Stock/Index Price Lookup**: Get current or historical prices for any NSE symbol
- **Historical Date Support**: Fetch EOD prices for specific dates with `--date YYYY-MM-DD`
- **Detailed OHLCV Data**: Use `--detailed` flag for comprehensive price information
- **Index Support**: Works with NIFTY, BANKNIFTY, and other major indices
- **Intelligent Caching**: Automatically caches data for faster subsequent lookups
- **JSON Export**: Save results to file with `--output` parameter

**Usage Examples:**
```bash
# Current price
python -m nse_options.cli price --symbol RELIANCE

# Historical price
python -m nse_options.cli price --symbol RELIANCE --date 2024-01-15

# Detailed OHLCV data with change percentages
python -m nse_options.cli price --symbol RELIANCE --date 2024-01-15 --detailed

# Index prices
python -m nse_options.cli price --symbol NIFTY --date 2024-01-15

# Export to JSON
python -m nse_options.cli price --symbol RELIANCE --date 2024-01-15 --detailed --output reliance_price.json
```

### ✅ Parameter Standardization
- **Breaking Change**: All APIs now use `as_of_date` instead of `target_date` for semantic clarity
- **CLI Backward Compatibility**: CLI maintains support for `--target-date` with deprecation warnings
- **Consistent Naming**: Unified parameter naming across library and CLI for better developer experience

### ✅ Fixed Option Chain Issues
- **Issue**: Library was trying to fetch non-existent option chain data from jugaad-data
- **Solution**: Implemented simulated option chains using Black-Scholes model
- **Benefits**: 
  - ✅ No more errors during backtesting
  - ✅ Realistic NSE-compliant strike intervals
  - ✅ Full option chain simulation for any historical date
  - ✅ Backward compatible - no client code changes needed

### ✅ Simplified Codebase
- Removed complex analysis modules that were causing confusion
- Consolidated documentation into single README
- Created simple comparison tool for easy usage
- Organized reports in dedicated `reports/` directory

## Error Handling

The library includes comprehensive error handling for:
- Network connectivity issues
- Invalid symbols or dates  
- Missing market data
- Calculation errors
- Graceful fallbacks for option chain data

## Limitations

1. **Data Dependency**: Relies on jugaad-data library for NSE data
2. **Market Hours**: Live data only available during market hours
3. **European Options**: Black-Scholes assumes European-style options
4. **Simulated Option Chains**: Market option prices are simulated for backtesting

## Performance Tips

1. **Use Cache Warming**: Pre-populate cache for frequently used symbols
2. **Use Simple Tool**: For quick analysis, use `simple_compare.py`
3. **Check Cache Stats**: Monitor cache efficiency with `cache stats` command
4. **Batch Operations**: Use batch commands for multiple calculations

## Examples

### Quick Analysis
```bash
# Get instant analysis with beautiful report
python simple_compare.py NIFTY --start 2024-01-01 --end 2024-01-31
```

### Comprehensive Analysis
```bash
# Run comprehensive examples
python examples/usage_example.py
```

## Disclaimer

This library is for educational and research purposes. The theoretical prices calculated may differ significantly from actual market prices due to various factors including market microstructure effects, liquidity constraints, transaction costs, and model assumptions.

Always validate results and use additional analysis before making trading decisions.

## License

This project is open source. Please ensure compliance with jugaad-data library terms and NSE data usage policies.

## Support

For issues and questions:
1. Check the examples and documentation
2. Use the simple comparison tool for quick analysis
3. Review error messages and logs
4. Ensure jugaad-data library is properly installed