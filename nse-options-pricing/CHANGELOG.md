# Changelog

All notable changes to this project will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.0.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [1.0.0] - 2024-09-01

### Added
- Initial release of NSE Options Pricing library
- Black-Scholes option pricing model with complete Greeks calculation
- Real-time NSE data integration via jugaad-data
- Historical lot size lookup with date-aware functionality
- Strike pattern generation for stocks and indices
- Enhanced volatility service with multiple timeframes and regimes
- Comprehensive CLI interface with multiple commands
- Batch processing capabilities for multiple strikes/dates
- Option chain analysis and comparison tools
- Volatility impact analysis and forecasting
- Historical accuracy analysis and backtesting
- JSON/CSV export capabilities

### Features
- **Core Pricing Engine**: Black-Scholes implementation with Delta, Gamma, Theta, Vega, Rho
- **Data Integration**: Live NSE quotes, historical data, risk-free rates
- **Lot Size Management**: Historical lot sizes with automatic date-based lookup
- **Strike Generation**: NSE-compliant strike patterns for indices and stocks
- **Volatility Analysis**: Historical, GARCH, EWMA methods with regime classification
- **CLI Tools**: 14+ commands for comprehensive options analysis
- **Comparison Tools**: Theoretical vs market price analysis
- **Export Options**: Multiple output formats for data analysis

### CLI Commands
- `calculate` - Calculate single option premium
- `compare` - Compare theoretical vs market prices
- `chain` - Analyze entire option chain
- `batch` - Batch calculate multiple strikes
- `lot-size` - Get lot size information
- `strikes` - Generate typical strike prices
- `vol-analysis` - Comprehensive volatility analysis
- `vol-compare` - Compare volatilities across symbols
- `price` - Get current stock price
- `historical` - Historical accuracy analysis
- `volatility` - Volatility impact analysis

### Dependencies
- jugaad-data>=0.27 (NSE data access)
- numpy>=1.21.0 (Numerical computations)
- pandas>=1.3.0 (Data manipulation)
- scipy>=1.7.0 (Statistical functions)
- python-dateutil>=2.8.0 (Date handling)
- requests>=2.25.0 (HTTP requests)

### Optional Dependencies
- matplotlib>=3.3.0 (Visualization)
- seaborn>=0.11.0 (Statistical plots)
- arch>=5.0.0 (GARCH models)

## [Unreleased]

### Planned
- Real-time option chain data integration
- Advanced Greeks calculation (Charm, Vanna, Volga)
- Options strategy analysis (Straddle, Strangle, Iron Condor)
- Risk management tools and position sizing
- Paper trading simulation
- Web API interface
- Enhanced documentation with tutorials
- Performance optimizations
- Additional volatility models