# NSE Options Pricing CLI Commands Reference

This document provides a comprehensive reference for all available CLI commands in the NSE Options Pricing library.

## Table of Contents
- [Option Calculations](#option-calculations)
- [Market Data](#market-data)
- [Analysis Commands](#analysis-commands)
- [Monthly Analysis](#monthly-analysis)
- [Cache Management](#cache-management)
- [Simple Comparison Tool](#simple-comparison-tool)

---

## Simple Comparison Tool

### Quick Price Comparison (Recommended)
Generate beautiful HTML reports with one command.

```bash
# Basic comparison
python simple_compare.py NIFTY --start 2024-01-01 --end 2024-01-31

# Compare ITC stock options
python simple_compare.py ITC --start 2024-02-01 --end 2024-02-15

# Compare specific strike price
python simple_compare.py BAJFINANCE --start 2024-01-15 --end 2024-01-30 --strike 7500

# Compare PUT options
python simple_compare.py NIFTY --start 2024-01-01 --end 2024-01-31 --type put

# Save report with custom name
python simple_compare.py NIFTY --start 2024-01-01 --end 2024-01-31 --output my_analysis.html
```

**Features:**
- ✅ **Auto-opens in browser**: No need to hunt for files
- ✅ **Professional reports**: Summary cards, interactive charts, detailed tables
- ✅ **Smart defaults**: Auto-selects ATM strikes and appropriate expiries
- ✅ **Mobile friendly**: Works on all devices

---

## Option Calculations

### Calculate Option Premium
Calculate theoretical option premium using Black-Scholes model.

```bash
# Basic calculation
python -m nse_options.cli calculate --symbol RELIANCE --strike 2500 --target-date 2024-01-15 --expiry 2024-01-25 --type call

# With custom parameters
python -m nse_options.cli calculate --symbol RELIANCE --strike 2500 --target-date 2024-01-15 --expiry 2024-01-25 --type call --volatility 0.25 --risk-free-rate 0.06 --dividend-yield 0.02

# Save to file
python -m nse_options.cli calculate --symbol RELIANCE --strike 2500 --target-date 2024-01-15 --expiry 2024-01-25 --type call --output results.json
```

### Compare Theoretical vs Market Price
Compare calculated premium with actual market prices.

```bash
# Basic comparison
python -m nse_options.cli compare --symbol RELIANCE --strike 2500 --target-date 2024-01-15 --expiry 2024-01-25 --type call

# With custom volatility
python -m nse_options.cli compare --symbol RELIANCE --strike 2500 --target-date 2024-01-15 --expiry 2024-01-25 --type call --volatility 0.30
```

### Batch Calculate Multiple Strikes
Calculate premiums for multiple strike prices at once.

```bash
# Multiple strikes
python -m nse_options.cli batch --symbol RELIANCE --strikes 2400,2500,2600 --target-date 2024-01-15 --expiry 2024-01-25 --type call

# Save results
python -m nse_options.cli batch --symbol RELIANCE --strikes 2400,2500,2600 --target-date 2024-01-15 --expiry 2024-01-25 --type call --output batch_results.json
```

### Option Chain Analysis
Analyze entire option chain for a symbol and expiry.

```bash
# Full option chain
python -m nse_options.cli chain --symbol RELIANCE --target-date 2024-01-15 --expiry 2024-01-25

# Specific strikes only
python -m nse_options.cli chain --symbol RELIANCE --target-date 2024-01-15 --expiry 2024-01-25 --strikes 2400,2500,2600

# Save analysis
python -m nse_options.cli chain --symbol RELIANCE --target-date 2024-01-15 --expiry 2024-01-25 --output chain_analysis.json
```

---

## Market Data

### Get Current Stock Price
Fetch current market price for a symbol.

```bash
# Current price
python -m nse_options.cli price --symbol RELIANCE

# Index price
python -m nse_options.cli price --symbol NIFTY
```

### Get Lot Size Information
Get lot size and F&O availability for a symbol.

```bash
# Current lot size
python -m nse_options.cli lot-size --symbol RELIANCE

# Historical lot size
python -m nse_options.cli lot-size --symbol RELIANCE --date 2023-12-15

# Save to file
python -m nse_options.cli lot-size --symbol RELIANCE --output lot_info.json
```

### Get Strike Patterns
Get typical strike prices around current market price.

```bash
# Default strikes (±10% range)
python -m nse_options.cli strikes --symbol RELIANCE

# Custom range and count
python -m nse_options.cli strikes --symbol RELIANCE --range 15 --count 10

# With specific price
python -m nse_options.cli strikes --symbol RELIANCE --price 2500 --range 10

# Save results
python -m nse_options.cli strikes --symbol RELIANCE --output strikes.json
```

---

## Analysis Commands

### Volatility Impact Analysis
Analyze how volatility changes affect option premiums.

```bash
# Basic volatility analysis
python -m nse_options.cli volatility --symbol RELIANCE --strike 2500 --target-date 2024-01-15 --expiry 2024-01-25 --type call

# Custom volatility range
python -m nse_options.cli volatility --symbol RELIANCE --strike 2500 --target-date 2024-01-15 --expiry 2024-01-25 --type call --vol-min 0.15 --vol-max 0.45 --points 25

# Save analysis
python -m nse_options.cli volatility --symbol RELIANCE --strike 2500 --target-date 2024-01-15 --expiry 2024-01-25 --type call --output vol_analysis.json
```

### Comprehensive Volatility Analysis
Advanced volatility analysis with multiple timeframes.

```bash
# Basic volatility analysis
python -m nse_options.cli vol-analysis --symbol RELIANCE

# Multiple windows with trend
python -m nse_options.cli vol-analysis --symbol RELIANCE --windows 10,20,30,60 --trend

# Specific date and method
python -m nse_options.cli vol-analysis --symbol RELIANCE --date 2024-01-15 --method garch --trend

# Save detailed analysis
python -m nse_options.cli vol-analysis --symbol RELIANCE --windows 10,20,30 --trend --output vol_detailed.json
```

### Compare Volatilities Across Symbols
Compare volatility metrics across multiple symbols.

```bash
# Basic comparison
python -m nse_options.cli vol-compare --symbols RELIANCE,TCS,INFY --window 20

# Specific date and custom window
python -m nse_options.cli vol-compare --symbols RELIANCE,TCS,INFY,HDFC --window 30 --date 2024-01-15

# Save to CSV
python -m nse_options.cli vol-compare --symbols RELIANCE,TCS,INFY --window 20 --output vol_comparison.csv

# Save to JSON
python -m nse_options.cli vol-compare --symbols RELIANCE,TCS,INFY --window 20 --output vol_comparison.json
```

### Historical Accuracy Analysis
Analyze model accuracy over historical periods.

```bash
# Historical analysis
python -m nse_options.cli historical --symbol RELIANCE --start-date 2023-12-01 --end-date 2023-12-31 --strikes 2400,2500,2600 --expiry 2024-01-25

# Put options analysis
python -m nse_options.cli historical --symbol RELIANCE --start-date 2023-12-01 --end-date 2023-12-31 --strikes 2400,2500,2600 --expiry 2024-01-25 --type put

# Save analysis
python -m nse_options.cli historical --symbol RELIANCE --start-date 2023-12-01 --end-date 2023-12-31 --strikes 2400,2500,2600 --expiry 2024-01-25 --output historical_analysis.json
```

---

## Monthly Analysis

### Monthly High/Low Analysis
Analyze monthly high/low prices with automatic strike rounding for options trading strategies.

```bash
# Default: Previous month analysis with default stocks
python -m nse_options.cli monthly

# Specific symbols only
python -m nse_options.cli monthly --symbols RELIANCE,TCS,INFY

# Specific month (YYYY-MM format)
python -m nse_options.cli monthly --month 2024-07

# Go back specific number of months
python -m nse_options.cli monthly --months-back 2

# Include major indexes
python -m nse_options.cli monthly --include-indexes

# Show only indexes
python -m nse_options.cli monthly --indexes-only

# Filter high volatility stocks (>10% range)
python -m nse_options.cli monthly --min-range 10 --sort-by range

# Filter low volatility stocks (<5% range)
python -m nse_options.cli monthly --max-range 5 --sort-by range

# Save to CSV
python -m nse_options.cli monthly --output monthly_analysis.csv

# Save to JSON with detailed summary
python -m nse_options.cli monthly --output monthly_analysis.json

# Complex example: High volatility stocks from 3 months ago
python -m nse_options.cli monthly --months-back 3 --min-range 15 --sort-by range --output high_vol_analysis.json
```

**Features:**
- ✅ **Default stock list**: 25 major NSE stocks
- ✅ **Strike rounding**: Automatic rounding to nearest option strikes
- ✅ **Index support**: Major indexes (NIFTY, BANKNIFTY, etc.)  
- ✅ **Flexible dating**: Previous month, specific month, or months back
- ✅ **Filtering**: Min/max range filtering for volatility-based selection
- ✅ **Sorting**: By symbol, range, high, or low prices
- ✅ **Export**: CSV or JSON format with summary statistics
- ✅ **Statistics**: Volatility rankings and range analysis

---

## Cache Management

### Cache Statistics
View comprehensive cache statistics and contents.

```bash
# Basic cache stats
python -m nse_options.cli cache stats

# Detailed view with date ranges
python -m nse_options.cli cache stats --verbose

# Stats for specific symbol
python -m nse_options.cli cache stats --symbol RELIANCE

# Detailed stats for specific symbol
python -m nse_options.cli cache stats --symbol RELIANCE --verbose

# Export stats to JSON
python -m nse_options.cli cache stats --output cache_stats.json
```

### Cache Warming
Pre-populate cache with historical data.

```bash
# Warm cache for multiple symbols
python -m nse_options.cli cache warm --symbols RELIANCE,TCS --start-date 2024-01-01 --end-date 2024-12-31

# Single symbol with specific range
python -m nse_options.cli cache warm --symbols INFY --start-date 2023-01-01 --end-date 2023-12-31

# Save warming report
python -m nse_options.cli cache warm --symbols RELIANCE,TCS,INFY --start-date 2024-01-01 --end-date 2024-06-30 --output warm_report.json
```

### Cache Export/Import
Export and import cache data for distribution.

```bash
# Export cache data
python -m nse_options.cli cache export --symbols RELIANCE,TCS --start-date 2024-01-01 --end-date 2024-12-31 --output cache_backup.zip

# Import cache data
python -m nse_options.cli cache import --archive cache_backup.zip

# Import with overwrite
python -m nse_options.cli cache import --archive cache_backup.zip --overwrite

# Import with report
python -m nse_options.cli cache import --archive cache_backup.zip --output import_report.json
```

### Cache Maintenance
Clear and validate cache data.

```bash
# Clear specific symbol cache
python -m nse_options.cli cache clear --symbol RELIANCE

# Clear entire cache
python -m nse_options.cli cache clear

# Validate cache integrity
python -m nse_options.cli cache validate

# Validate with report
python -m nse_options.cli cache validate --output validation_report.json
```

---

## Help and Information

```bash
# Main help
python -m nse_options.cli --help

# Command-specific help
python -m nse_options.cli calculate --help
python -m nse_options.cli cache --help
python -m nse_options.cli vol-analysis --help

# Cache command help
python -m nse_options.cli cache stats --help
python -m nse_options.cli cache warm --help

# Simple tool help
python simple_compare.py --help
```

---

## Common Parameter Patterns

### Date Formats
All dates should be in `YYYY-MM-DD` format:
- `--target-date 2024-01-15`
- `--expiry 2024-01-25`
- `--start-date 2024-01-01`
- `--end-date 2024-12-31`

### Symbol Lists
Multiple symbols separated by commas (no spaces):
- `--symbols RELIANCE,TCS,INFY`
- `--strikes 2400,2500,2600`

### Option Types
- `--type call` for call options
- `--type put` for put options

### Output Formats
- `--output results.json` for JSON format
- `--output results.csv` for CSV format (where supported)

### Volatility Parameters
- `--volatility 0.25` (25% volatility)
- `--vol-min 0.10 --vol-max 0.50` (volatility range)
- `--windows 10,20,30` (multiple timeframes)

---

## Performance Tips

1. **Use Simple Tool for Quick Analysis**:
   ```bash
   python simple_compare.py NIFTY --start 2024-01-01 --end 2024-01-31
   ```

2. **Use Cache Warming**: Pre-populate cache for frequently used symbols
   ```bash
   python -m nse_options.cli cache warm --symbols RELIANCE,TCS,INFY --start-date 2024-01-01 --end-date 2024-12-31
   ```

3. **Check Cache Stats**: Monitor cache efficiency
   ```bash
   python -m nse_options.cli cache stats --verbose
   ```

4. **Batch Operations**: Use batch commands for multiple calculations
   ```bash
   python -m nse_options.cli batch --symbol RELIANCE --strikes 2400,2500,2600 --target-date 2024-01-15 --expiry 2024-01-25 --type call
   ```

5. **Export Results**: Save analysis for later use
   ```bash
   python -m nse_options.cli chain --symbol RELIANCE --target-date 2024-01-15 --expiry 2024-01-25 --output analysis.json
   ```

---

## Examples by Use Case

### Quick Analysis (Recommended)
```bash
# Get instant beautiful HTML report
python simple_compare.py NIFTY --start 2024-01-01 --end 2024-01-31
python simple_compare.py ITC --start 2024-02-01 --end 2024-02-15 --strike 500
```

### Portfolio Analysis
```bash
# Compare multiple symbols
python -m nse_options.cli vol-compare --symbols RELIANCE,TCS,INFY,HDFC --window 20 --output portfolio_vol.csv

# Get current prices
python -m nse_options.cli price --symbol RELIANCE
python -m nse_options.cli price --symbol TCS

# Analyze option chains
python -m nse_options.cli chain --symbol RELIANCE --target-date 2024-01-15 --expiry 2024-01-25 --output reliance_chain.json
```

### Strategy Development
```bash
# Historical accuracy analysis
python -m nse_options.cli historical --symbol RELIANCE --start-date 2023-01-01 --end-date 2023-12-31 --strikes 2400,2500,2600 --expiry 2024-01-25 --output accuracy.json

# Volatility impact analysis
python -m nse_options.cli volatility --symbol RELIANCE --strike 2500 --target-date 2024-01-15 --expiry 2024-01-25 --type call --output vol_impact.json

# Compare theoretical vs market
python -m nse_options.cli compare --symbol RELIANCE --strike 2500 --target-date 2024-01-15 --expiry 2024-01-25 --type call
```

### Data Management
```bash
# Setup and warm cache
python -m nse_options.cli cache warm --symbols RELIANCE,TCS,INFY,HDFC,ICICIBANK --start-date 2024-01-01 --end-date 2024-12-31

# Monitor cache
python -m nse_options.cli cache stats --verbose

# Backup cache
python -m nse_options.cli cache export --symbols RELIANCE,TCS,INFY --start-date 2024-01-01 --end-date 2024-12-31 --output cache_backup.zip

# Restore cache
python -m nse_options.cli cache import --archive cache_backup.zip
```

---

*Generated: 2025-09-03*
*Library: NSE Options Pricing with Advanced Caching and Simulated Option Chains*