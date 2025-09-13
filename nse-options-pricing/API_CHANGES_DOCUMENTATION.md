# NSE Options Pricing Library - API Changes Documentation

## Summary of Changes

This document outlines the new features and API changes made to support **date-aware option chain generation** and **NSE expiry date calculations**. These changes specifically address issues with backtesting where historical option calculations were incorrectly using today's date as reference.

---

## 🚀 New Features

### 1. Date-Aware Option Chain Generation

#### Enhanced `get_option_chain()` Method

**Previous signature:**
```python
def get_option_chain(symbol: str, expiry_date: Optional[str] = None) -> Optional[Dict[str, Any]]
```

**New signature:**
```python
def get_option_chain(symbol: str, expiry_date: Optional[str] = None, 
                    as_of_date: Optional[date] = None) -> Optional[Dict[str, Any]]
```

**New parameter:**
- `as_of_date`: Reference date for the option chain (for backtesting). If `None`, uses current date.

#### Benefits for Backtesting
- **Historical prices**: When `as_of_date` is in the past, uses historical stock prices
- **Correct expiries**: Calculates expiry dates relative to the backtest date, not today
- **No unnecessary API calls**: Eliminates fetching of current data during historical backtests

#### Example Usage

```python
from datetime import date
from nse_options import NSEDataFetcher

fetcher = NSEDataFetcher()

# For backtesting - use historical date
backtest_date = date(2025, 1, 1)
option_chain = fetcher.get_option_chain(
    symbol='RELIANCE',
    as_of_date=backtest_date  # This will use Jan 1, 2025 as reference
)

# The generated option chain will:
# 1. Use RELIANCE's price from Jan 1, 2025
# 2. Calculate expiry as next monthly expiry from Jan 1, 2025 (Jan 30, 2025)
# 3. Not fetch any current/today's data

print(f"Expiry dates: {option_chain['records']['expiryDates']}")
# Output: ['2025-01-30']  # Last Thursday of January 2025
```

### 2. NSE Expiry Date Calculation Utilities

#### New Module: `nse_options.utils.expiry_calendar`

This module provides comprehensive NSE F&O expiry date calculations following NSE conventions (last Thursday of the month).

#### Available Functions

##### `get_monthly_expiry(year: int, month: int) -> date`
Get the monthly expiry for a specific month and year.

```python
from nse_options import get_monthly_expiry

# Get January 2025 monthly expiry
expiry = get_monthly_expiry(2025, 1)
print(expiry)  # 2025-01-30 (Last Thursday of January)
```

##### `get_next_monthly_expiry(from_date: date) -> date`
Get the next monthly expiry from a given date.

```python
from datetime import date
from nse_options import get_next_monthly_expiry

# Get next expiry from January 1, 2025
next_expiry = get_next_monthly_expiry(date(2025, 1, 1))
print(next_expiry)  # 2025-01-30

# Get next expiry from January 31, 2025 (after Jan expiry)
next_expiry = get_next_monthly_expiry(date(2025, 1, 31))
print(next_expiry)  # 2025-02-27
```

##### `get_weekly_expiry(target_date: date) -> date`
Get the weekly expiry (Thursday) for a given week.

```python
from datetime import date
from nse_options import get_weekly_expiry

# Get Thursday of the week containing January 1, 2025
weekly_expiry = get_weekly_expiry(date(2025, 1, 1))
print(weekly_expiry)  # 2025-01-02 (First Thursday of 2025)
```

##### `get_expiry_dates_for_range(start_date: date, end_date: date, expiry_type: str = 'monthly') -> List[date]`
Get all expiry dates within a date range.

```python
from datetime import date
from nse_options import get_expiry_dates_for_range

# Get all monthly expiries for first half of 2025
expiries = get_expiry_dates_for_range(
    start_date=date(2025, 1, 1),
    end_date=date(2025, 6, 30),
    expiry_type='monthly'
)

for expiry in expiries:
    print(f"{expiry.strftime('%Y-%m-%d (%B)')}")

# Output:
# 2025-01-30 (January)
# 2025-02-27 (February)
# 2025-03-27 (March)
# 2025-04-24 (April)
# 2025-05-29 (May)
# 2025-06-26 (June)
```

##### `is_expiry_date(check_date: date, expiry_type: str = 'monthly') -> bool`
Check if a given date is an expiry date.

```python
from datetime import date
from nse_options import is_expiry_date

# Check if January 30, 2025 is a monthly expiry
is_expiry = is_expiry_date(date(2025, 1, 30), 'monthly')
print(is_expiry)  # True

# Check if January 31, 2025 is a monthly expiry
is_expiry = is_expiry_date(date(2025, 1, 31), 'monthly')
print(is_expiry)  # False
```

---

## 🔧 Integration Guide for Client Applications

### For Backtesting Applications

If your application performs backtesting, you should update your option chain calls to use the new `as_of_date` parameter:

#### Before (problematic for backtesting):
```python
# This would use today's date and prices
option_chain = fetcher.get_option_chain('RELIANCE')
```

#### After (correct for backtesting):
```python
# Use the backtest date as reference
backtest_date = date(2025, 1, 1)  # Your backtest date
option_chain = fetcher.get_option_chain(
    symbol='RELIANCE',
    as_of_date=backtest_date  # Add this parameter
)
```

### For Expiry Date Calculations

Replace manual expiry calculations with the new utility functions:

#### Before:
```python
# Manual calculation (error-prone)
import calendar
last_day = calendar.monthrange(2025, 1)[1]
# ... complex logic to find last Thursday
```

#### After:
```python
# Simple and accurate
from nse_options import get_monthly_expiry
expiry = get_monthly_expiry(2025, 1)
```

### For Strategy Development

Use the new expiry utilities to build more robust strategies:

```python
from datetime import date
from nse_options import OptionCalculator, get_next_monthly_expiry

# Initialize calculator
calc = OptionCalculator()

# Define strategy dates
entry_date = date(2025, 1, 15)
expiry_date = get_next_monthly_expiry(entry_date)  # Automatic expiry calculation

# Calculate option premium
result = calc.calculate_premium(
    symbol='RELIANCE',
    strike=2500,
    target_date=entry_date.strftime('%Y-%m-%d'),
    option_type='call',
    expiry=expiry_date.strftime('%Y-%m-%d')
)
```

---

## 📝 Migration Notes

### Backward Compatibility
- **All existing code continues to work** without changes
- The `as_of_date` parameter is optional and defaults to `None` (current behavior)
- New expiry functions are additions, not replacements

### Performance Benefits
- **Reduced API calls**: Historical backtests no longer fetch unnecessary current data
- **Cleaner logs**: Eliminated warnings about missing current data during historical calculations
- **Faster execution**: More efficient data fetching for historical scenarios

### Recommended Updates

1. **Add `as_of_date` to backtesting code**: Pass the backtest date when calling `get_option_chain()`

2. **Use expiry utilities**: Replace manual expiry calculations with the new utility functions

3. **Update expiry logic**: Use `get_next_monthly_expiry()` for automatic expiry selection in strategies

---

## 🐛 Bug Fixes Included

### Fixed Issues
1. **Unnecessary today's data fetching**: Historical backtests no longer attempt to fetch current data
2. **Incorrect expiry dates**: Option chains now calculate expiries relative to the specified date
3. **Performance degradation**: Reduced unnecessary API calls during backtesting

### Log Message Changes
- **Before**: "No data available for RELIANCE gap 2025-09-04 to 2025-09-04" (during historical backtests)
- **After**: Clean logs with appropriate historical data fetching

---

## 📊 Testing

The changes have been thoroughly tested with:
- Historical option chain generation
- Expiry date calculations for various months
- Backward compatibility verification
- Performance impact assessment

### Test Results
✅ Historical dates use correct historical prices  
✅ Expiry dates calculated correctly from reference date  
✅ No unnecessary current data fetching  
✅ All existing functionality preserved  
✅ NSE expiry conventions followed accurately  

---

## 🆕 Version Information

These changes are included in version **1.1.0** of the NSE Options Pricing library.

### Import Changes
```python
# New imports available
from nse_options import (
    get_monthly_expiry,
    get_next_monthly_expiry,
    get_weekly_expiry,
    get_expiry_dates_for_range,
    is_expiry_date
)
```

### Dependencies
No new external dependencies added. All functionality uses existing libraries.