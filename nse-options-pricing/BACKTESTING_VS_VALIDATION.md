# Backtesting vs Validation Architecture

This document explains the critical separation between backtesting and validation in the NSE Options Pricing library.

## ⚠️ CRITICAL CONCEPT: Look-Ahead Bias Prevention

**Look-ahead bias** occurs when you use future information (that wouldn't have been available at the time) in your analysis. In options trading, this means using actual historical option prices during backtesting.

## 🔄 Two Separate Flows

### 1. BACKTESTING FLOW (Safe for Trading Strategies)

**Purpose**: Test trading strategies using only information available at the time
**Module**: `OptionCalculator` 
**Key Feature**: **NEVER** uses actual historical option prices

```python
# ✅ SAFE FOR BACKTESTING
from nse_options import OptionCalculator

calc = OptionCalculator()
result = calc.calculate_premium(
    symbol="RELIANCE",
    strike=2500,
    as_of_date="2024-01-15",  # Historical date
    option_type="call",
    expiry="2024-01-25"
)

# result['market_price'] = None (for historical dates)
# result['theoretical_price'] = Black-Scholes calculated price
```

**What it does**:
- Uses Black-Scholes model with historical stock prices
- Uses historical volatility calculated from stock price movements
- **NEVER** fetches actual historical option prices
- Returns `market_price = None` for historical dates
- Only provides theoretical prices based on available information at the time

### 2. VALIDATION FLOW (For Model Assessment Only)

**Purpose**: Validate how well Black-Scholes model predicts actual option prices
**Module**: `HistoricalOptionsDataFetcher` + `simple_compare.py`
**Key Feature**: Uses actual historical option prices for comparison

```python
# ⚠️ WARNING: NOT FOR BACKTESTING - VALIDATION ONLY
from nse_options.data.historical_options import HistoricalOptionsDataFetcher

fetcher = HistoricalOptionsDataFetcher()  # Issues warnings
actual_price = fetcher.get_single_option_price(
    symbol="RELIANCE",
    target_date=date(2024, 1, 15),
    expiry_date=date(2024, 1, 25),
    strike=2500,
    option_type='CE'
)
```

**What it does**:
- Fetches actual NSE historical option prices using jugaad-data
- Compares with theoretical Black-Scholes prices
- Shows model accuracy and correlation
- **MUST NOT** be used for backtesting

## 🏗️ Architecture Safeguards

### 1. Module Separation
- `OptionCalculator`: Backtesting-safe, no historical option prices
- `HistoricalOptionsDataFetcher`: Validation-only, clearly marked with warnings

### 2. Runtime Warnings
```python
# When initializing HistoricalOptionsDataFetcher:
logger.warning("⚠️  HISTORICAL OPTIONS FETCHER INITIALIZED ⚠️")
logger.warning("This fetches ACTUAL historical option prices - DO NOT use for backtesting!")
```

### 3. Documentation Warnings
- Every method that fetches historical prices has warning docstrings
- Module-level warnings in both modules
- Clear separation in file names and purposes

### 4. Import Prevention
- `HistoricalOptionsDataFetcher` is NOT imported in `option_calculator.py`
- No cross-dependencies between backtesting and validation modules

## 📊 Usage Examples

### ✅ Correct Backtesting Usage

```python
# Backtest a strategy over time
from nse_options import OptionCalculator

calculator = OptionCalculator()
portfolio_value = 0

for date in trading_dates:
    # Calculate theoretical option price as of that date
    result = calculator.calculate_premium(
        symbol="NIFTY",
        strike=24000,
        as_of_date=date.strftime('%Y-%m-%d'),
        option_type="call",
        expiry="2024-01-25"
    )
    
    # Use only theoretical price (no look-ahead bias)
    option_price = result['theoretical_price']
    
    # Make trading decisions based on theoretical price
    if should_buy(option_price, result['greeks']):
        portfolio_value -= option_price  # Buy option
```

### ✅ Correct Validation Usage

```python
# Validate model accuracy (NOT for backtesting)
python simple_compare.py NIFTY --start 2024-01-01 --end 2024-01-31

# This compares:
# - Theoretical prices (from OptionCalculator)
# - Actual historical prices (from HistoricalOptionsDataFetcher)
# - Shows model accuracy, correlation, errors
```

### ❌ WRONG - Look-Ahead Bias

```python
# ❌ DON'T DO THIS - introduces look-ahead bias
from nse_options.data.historical_options import HistoricalOptionsDataFetcher

fetcher = HistoricalOptionsDataFetcher()

for date in trading_dates:
    # Getting actual historical price that occurred on that date
    actual_price = fetcher.get_single_option_price(...)
    
    # Using actual price for trading decisions = LOOK-AHEAD BIAS!
    if actual_price < theoretical_price:
        buy_option()  # This is cheating!
```

## 🛡️ Safety Checklist

Before using any option pricing functionality, ask yourself:

1. **Am I backtesting a strategy?**
   - ✅ Use only `OptionCalculator`
   - ❌ Never use `HistoricalOptionsDataFetcher`

2. **Am I validating model accuracy?**
   - ✅ Use `simple_compare.py` or `HistoricalOptionsDataFetcher`
   - ⚠️ Never use this data for trading decisions

3. **Does my code import `historical_options`?**
   - ⚠️ Make sure it's for validation only
   - ⚠️ Add clear warnings if sharing code

4. **Am I using `market_price` from historical dates?**
   - ✅ Should be `None` in backtesting
   - ❌ If it's not `None`, you may have look-ahead bias

## 📈 Benefits of This Architecture

1. **Backtesting Integrity**: Strategies tested with this approach reflect real-world performance
2. **Model Validation**: Can still assess Black-Scholes accuracy vs reality
3. **Clear Separation**: Impossible to accidentally introduce look-ahead bias
4. **Documentation**: Every potential pitfall is clearly marked

## 🎯 Summary

- **Backtesting**: Use `OptionCalculator` only → No look-ahead bias
- **Validation**: Use `simple_compare.py` → Understand model accuracy  
- **Never mix them**: Keep validation tools out of backtesting code
- **When in doubt**: If it fetches actual historical option prices, it's for validation only

This architecture ensures that your backtesting results are reliable and your model validation is comprehensive.