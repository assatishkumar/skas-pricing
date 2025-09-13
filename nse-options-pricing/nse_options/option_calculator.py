"""
Option Calculator - Main pricing engine (BACKTESTING SAFE)

⚠️  IMPORTANT: This module is designed for BACKTESTING and does NOT introduce look-ahead bias.

BACKTESTING SAFETY FEATURES:
- Never fetches actual historical option prices for past dates
- Only returns theoretical prices calculated using Black-Scholes model
- For historical dates, market_price is always None (preventing look-ahead bias)
- Only fetches live prices for current/future dates

FOR MODEL VALIDATION (not backtesting):
- Use HistoricalOptionsDataFetcher in validation scripts
- Use simple_compare.py to compare theoretical vs actual historical prices
- These tools are clearly marked with warnings about look-ahead bias

This module provides the main OptionCalculator class that integrates:
- Black-Scholes pricing model
- NSE data fetching
- Volatility calculations
- Option premium calculations for specific dates and strikes
"""

import pandas as pd
import numpy as np
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Tuple, Any
import logging

from .models.black_scholes import BlackScholesModel, calculate_option_price
from .data.data_fetcher import NSEDataFetcher, OptionDataProcessor
from .analysis.volatility import VolatilityCalculator
from .utils.lot_size import LotSizeManager
from .utils.strike_patterns import StrikePatternGenerator
from .analysis.volatility_service import VolatilityService

logger = logging.getLogger(__name__)


class OptionCalculator:
    """
    Main option pricing calculator that integrates all components.
    """
    
    def __init__(self):
        """Initialize the option calculator."""
        self.data_fetcher = NSEDataFetcher()
        self.vol_calculator = VolatilityCalculator()
        self.bs_model = BlackScholesModel()
        self.option_processor = OptionDataProcessor()
        self.lot_manager = LotSizeManager()
        self.strike_generator = StrikePatternGenerator()
        self.vol_service = VolatilityService()
    
    def _is_index_symbol(self, symbol: str) -> bool:
        """Check if symbol is an index."""
        index_keywords = ['NIFTY', 'SENSEX', 'BANKNIFTY', 'FINNIFTY']
        return any(keyword in symbol.upper() for keyword in index_keywords)
    
    def _normalize_index_name(self, symbol: str) -> str:
        """Normalize index name for matching."""
        # Convert to upper case for consistent matching
        normalized = symbol.upper().strip()
        
        # Common mappings
        name_mappings = {
            'NIFTY': 'NIFTY 50',  # Default NIFTY to NIFTY 50
            'NIFTY50': 'NIFTY 50',
            'NIFTY_50': 'NIFTY 50',
            'BANKNIFTY': 'NIFTY BANK',
            'BANK_NIFTY': 'NIFTY BANK',
            'CNXNIFTY': 'NIFTY 50',
        }
        
        # Apply mappings
        if normalized in name_mappings:
            return name_mappings[normalized]
        
        # For exact matches, return as-is
        return symbol
    
    def _get_historical_data_unified(self, symbol: str, from_date: date, to_date: date) -> Optional[pd.DataFrame]:
        """Get historical data for either stocks or indices."""
        try:
            if self._is_index_symbol(symbol):
                index_name = self._normalize_index_name(symbol)
                return self.data_fetcher.get_historical_index_data(index_name, from_date, to_date)
            else:
                return self.data_fetcher.get_historical_data(symbol, from_date, to_date)
        except Exception as e:
            logger.error(f"Error fetching historical data for {symbol}: {e}")
            return None
    
    def _get_current_price_unified(self, symbol: str) -> Optional[float]:
        """Get current price for either stocks or indices."""
        try:
            if self._is_index_symbol(symbol):
                index_name = self._normalize_index_name(symbol)
                return self.data_fetcher.get_index_current_price(index_name)
            else:
                return self.data_fetcher.get_current_price(symbol)
        except Exception as e:
            logger.error(f"Error fetching current price for {symbol}: {e}")
            return None
    
    def calculate_premium(self, symbol: str, strike: float, as_of_date: str,
                         option_type: str, expiry: str, 
                         volatility_window: int = 30,
                         dividend_yield: float = 0.0,
                         custom_volatility: Optional[float] = None,
                         custom_risk_free_rate: Optional[float] = None) -> Dict[str, Any]:
        """
        Calculate option premium for a specific stock, strike, and date.
        
        Args:
            symbol: Stock symbol (e.g., 'RELIANCE', 'TCS')
            strike: Strike price
            as_of_date: As-of date for valuation in 'YYYY-MM-DD' format
            option_type: 'call' or 'put'
            expiry: Expiry date in 'YYYY-MM-DD' format
            volatility_window: Days for historical volatility calculation
            dividend_yield: Annual dividend yield (default: 0)
            custom_volatility: Custom volatility to use (optional)
            custom_risk_free_rate: Custom risk-free rate (optional)
            
        Returns:
            Dictionary containing calculation results
        """
        try:
            # Parse dates
            as_of_dt = datetime.strptime(as_of_date, '%Y-%m-%d').date()
            expiry_dt = datetime.strptime(expiry, '%Y-%m-%d').date()
            
            # Validate inputs
            if expiry_dt <= as_of_dt:
                raise ValueError("Expiry date must be after as-of date")
            
            # Calculate time to expiration in years
            time_to_expiry = (expiry_dt - as_of_dt).days / 365.25
            
            # Get stock price for as-of date
            stock_price = self._get_stock_price_for_date(symbol, as_of_dt)
            if stock_price is None:
                raise ValueError(f"Could not get stock price for {symbol} as of {as_of_date}")
            if stock_price <= 0:
                raise ValueError(f"Invalid stock price {stock_price} for {symbol} as of {as_of_date} - stock price must be positive")
            
            # Get volatility
            volatility = self._get_volatility(symbol, as_of_dt, volatility_window, custom_volatility)
            if volatility is None:
                raise ValueError(f"Could not calculate volatility for {symbol}")
            
            # Get risk-free rate
            risk_free_rate = custom_risk_free_rate or self.data_fetcher.get_risk_free_rate()
            if risk_free_rate is None:
                risk_free_rate = 0.06  # Default 6%
            
            # Calculate theoretical price
            theoretical_price, greeks = calculate_option_price(
                S=stock_price,
                K=strike,
                T=time_to_expiry,
                r=risk_free_rate,
                sigma=volatility,
                option_type=option_type,
                q=dividend_yield
            )
            
            # Try to get actual market price
            market_price = self._get_market_option_price(symbol, strike, as_of_dt, option_type, expiry_dt)
            
            # Prepare results
            result = {
                'symbol': symbol,
                'strike': strike,
                'as_of_date': as_of_date,
                'expiry': expiry,
                'option_type': option_type,
                'stock_price': stock_price,
                'time_to_expiry_years': time_to_expiry,
                'time_to_expiry_days': (expiry_dt - as_of_dt).days,
                'volatility': volatility,
                'risk_free_rate': risk_free_rate,
                'dividend_yield': dividend_yield,
                'theoretical_price': theoretical_price,
                'market_price': market_price,
                'greeks': greeks,
                'calculation_timestamp': datetime.now().isoformat()
            }
            
            # Add comparison metrics if market price available
            if market_price is not None:
                result.update(self._calculate_comparison_metrics(theoretical_price, market_price))
            
            return result
            
        except Exception as e:
            logger.error(f"Error calculating option premium: {e}")
            raise
    
    def batch_calculate(self, symbol: str, strikes: List[float], as_of_date: str,
                       option_type: str, expiry: str, **kwargs) -> List[Dict[str, Any]]:
        """
        Calculate premiums for multiple strikes.
        
        Args:
            symbol: Stock symbol
            strikes: List of strike prices
            as_of_date: As-of date for valuation
            option_type: 'call' or 'put'
            expiry: Expiry date
            **kwargs: Additional parameters for calculate_premium
            
        Returns:
            List of calculation results
        """
        results = []
        for strike in strikes:
            try:
                result = self.calculate_premium(
                    symbol=symbol,
                    strike=strike,
                    as_of_date=as_of_date,
                    option_type=option_type,
                    expiry=expiry,
                    **kwargs
                )
                results.append(result)
            except Exception as e:
                logger.error(f"Error calculating for strike {strike}: {e}")
                # Add error result
                results.append({
                    'symbol': symbol,
                    'strike': strike,
                    'as_of_date': as_of_date,
                    'expiry': expiry,
                    'option_type': option_type,
                    'error': str(e)
                })
        
        return results
    
    def calculate_straddle(self, symbol: str, strike: float, as_of_date: str,
                          expiry: str, **kwargs) -> Dict[str, Any]:
        """
        Calculate straddle (call + put) premium.
        
        Args:
            symbol: Stock symbol
            strike: Strike price
            as_of_date: As-of date for valuation
            expiry: Expiry date
            **kwargs: Additional parameters
            
        Returns:
            Straddle calculation results
        """
        call_result = self.calculate_premium(symbol, strike, as_of_date, 'call', expiry, **kwargs)
        put_result = self.calculate_premium(symbol, strike, as_of_date, 'put', expiry, **kwargs)
        
        straddle_theoretical = call_result['theoretical_price'] + put_result['theoretical_price']
        straddle_market = None
        if call_result.get('market_price') and put_result.get('market_price'):
            straddle_market = call_result['market_price'] + put_result['market_price']
        
        return {
            'symbol': symbol,
            'strike': strike,
            'as_of_date': as_of_date,
            'expiry': expiry,
            'strategy': 'straddle',
            'call_result': call_result,
            'put_result': put_result,
            'straddle_theoretical': straddle_theoretical,
            'straddle_market': straddle_market,
            'calculation_timestamp': datetime.now().isoformat()
        }
    
    def calculate_implied_volatility(self, symbol: str, strike: float, as_of_date: str,
                                   option_type: str, expiry: str, market_price: float,
                                   dividend_yield: float = 0.0) -> Dict[str, Any]:
        """
        Calculate implied volatility from market price.
        
        Args:
            symbol: Stock symbol
            strike: Strike price
            as_of_date: As-of date for valuation
            option_type: 'call' or 'put'
            expiry: Expiry date
            market_price: Market price of the option
            dividend_yield: Dividend yield
            
        Returns:
            Implied volatility calculation results
        """
        try:
            # Parse dates
            as_of_dt = datetime.strptime(as_of_date, '%Y-%m-%d').date()
            expiry_dt = datetime.strptime(expiry, '%Y-%m-%d').date()
            
            # Calculate time to expiration
            time_to_expiry = (expiry_dt - as_of_dt).days / 365.25
            
            # Get stock price
            stock_price = self._get_stock_price_for_date(symbol, as_of_dt)
            if stock_price is None:
                raise ValueError(f"Could not get stock price for {symbol}")
            
            # Get risk-free rate
            risk_free_rate = self.data_fetcher.get_risk_free_rate()
            if risk_free_rate is None:
                risk_free_rate = 0.06
            
            # Calculate implied volatility
            implied_vol = self.bs_model.implied_volatility(
                market_price=market_price,
                S=stock_price,
                K=strike,
                T=time_to_expiry,
                r=risk_free_rate,
                option_type=option_type,
                q=dividend_yield
            )
            
            return {
                'symbol': symbol,
                'strike': strike,
                'as_of_date': as_of_date,
                'expiry': expiry,
                'option_type': option_type,
                'market_price': market_price,
                'stock_price': stock_price,
                'implied_volatility': implied_vol,
                'risk_free_rate': risk_free_rate,
                'calculation_timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error calculating implied volatility: {e}")
            raise
    
    def _get_stock_price_for_date(self, symbol: str, as_of_date: date) -> Optional[float]:
        """Get stock price for a specific date."""
        try:
            logger.debug(f"Getting stock price for {symbol} as of {as_of_date}")
            
            # If as-of date is today or in the future, get live quote
            if as_of_date >= date.today():
                logger.debug(f"As-of date {as_of_date} is today or future, getting live price for {symbol}")
                price = self._get_current_price_unified(symbol)
                if price is not None:
                    if price <= 0:
                        logger.error(f"Invalid live price {price} for {symbol} as of {as_of_date} - must be positive")
                        return None
                    logger.debug(f"Live price for {symbol}: ₹{price}")
                return price
            
            # For historical dates, get historical data
            logger.debug(f"As-of date {as_of_date} is historical, fetching historical data for {symbol}")
            from_date = as_of_date - timedelta(days=5)
            to_date = as_of_date + timedelta(days=5)
            
            hist_data = self._get_historical_data_unified(symbol, from_date, to_date)
            if hist_data is not None and not hist_data.empty:
                logger.debug(f"Found {len(hist_data)} historical records for {symbol}")
                
                # Find the closest date
                hist_data['DATE'] = pd.to_datetime(hist_data['DATE']).dt.date
                as_of_data = hist_data[hist_data['DATE'] == as_of_date]
                
                if not as_of_data.empty:
                    price = float(as_of_data['CLOSE'].iloc[0])
                    logger.debug(f"Exact date match for {symbol} as of {as_of_date}: ₹{price}")
                    
                    if price <= 0:
                        logger.error(f"Invalid historical price {price} for {symbol} as of {as_of_date} - must be positive")
                        return None
                    return price
                else:
                    # Look for previous trading days only (max 3 days back)
                    # This handles holidays, weekends, and data gaps gracefully
                    for days_back in range(1, 4):  # 1, 2, 3 days back
                        fallback_date = as_of_date - timedelta(days=days_back)
                        fallback_data = hist_data[hist_data['DATE'] == fallback_date]
                        
                        if not fallback_data.empty:
                            price = float(fallback_data['CLOSE'].iloc[0])
                            if price > 0:
                                logger.info(f"No data for {symbol} as of {as_of_date}, using previous trading day {fallback_date}: ₹{price}")
                                return price
                            else:
                                logger.warning(f"Invalid price {price} for {symbol} on fallback date {fallback_date}")
                    
                    # If no valid data found within 3 days, return None
                    logger.warning(f"No valid historical data found for {symbol} within 3 days of {as_of_date}")
                    return None
            else:
                logger.warning(f"No historical data found for {symbol} around {as_of_date}")
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting stock price for {symbol} as of {as_of_date}: {e}")
            return None
    
    def _get_volatility(self, symbol: str, as_of_date: date, window: int,
                       custom_volatility: Optional[float]) -> Optional[float]:
        """Get volatility for calculation."""
        if custom_volatility is not None:
            return custom_volatility
        
        try:
            # Get historical data for volatility calculation
            from_date = as_of_date - timedelta(days=window + 10)  # Extra days for weekends
            to_date = as_of_date
            
            hist_data = self._get_historical_data_unified(symbol, from_date, to_date)
            if hist_data is not None and not hist_data.empty:
                prices = pd.Series(hist_data['CLOSE'].values)
                
                # Try with requested window first
                if len(prices) >= window + 1:
                    return self.vol_calculator.historical_volatility(prices, window=window)
                
                # If not enough data, try with smaller windows
                for smaller_window in [20, 15, 10, 5]:
                    if len(prices) >= smaller_window + 1:
                        logger.debug(f"Using {smaller_window}-day volatility window due to limited data")
                        return self.vol_calculator.historical_volatility(prices, window=smaller_window)
                
                # If still not enough data, use default volatility
                logger.debug(f"Insufficient data for volatility calculation, using default 20%")
                return 0.20
            
            # No historical data available, use default
            logger.debug(f"No historical data available, using default volatility of 20%")
            return 0.20
            
        except Exception as e:
            logger.error(f"Error calculating volatility: {e}")
            logger.debug(f"Using default volatility of 20%")
            return 0.20
    
    def _get_market_option_price(self, symbol: str, strike: float, as_of_date: date,
                               option_type: str, expiry_date: date) -> Optional[float]:
        """
        Get market option price if available.
        
        IMPORTANT: This method is designed for BACKTESTING and does NOT fetch 
        historical option prices to avoid look-ahead bias. It only returns:
        - Live option prices for current/future dates
        - None for historical dates (forcing use of theoretical prices only)
        
        For model validation (comparing with actual historical prices), 
        use HistoricalOptionsDataFetcher in validation scripts only.
        """
        try:
            # Only try to get market prices for current/future dates
            # We don't have historical option chain data, so avoid unnecessary API calls
            if as_of_date >= date.today():
                # Try to get live option chain for current/future dates
                option_chain = self.data_fetcher.get_option_chain(symbol, as_of_date)
                if option_chain:
                    return self.option_processor.extract_option_price(
                        option_chain, strike, option_type
                    )
            
            # For historical dates, we don't have actual market option prices
            # This is INTENTIONAL to prevent look-ahead bias in backtesting
            # Return None immediately to avoid unnecessary current price fetching
            logger.debug(f"Skipping market option price lookup for historical date {as_of_date} - backtesting mode")
            return None
            
        except Exception as e:
            logger.error(f"Error getting market option price: {e}")
            return None
    
    def _calculate_comparison_metrics(self, theoretical: float, market: float) -> Dict[str, float]:
        """Calculate comparison metrics between theoretical and market prices."""
        difference = theoretical - market
        percentage_diff = (difference / market) * 100 if market != 0 else 0
        
        return {
            'price_difference': difference,
            'percentage_difference': percentage_diff,
            'theoretical_over_market': theoretical > market,
            'abs_percentage_difference': abs(percentage_diff)
        }
    
    def get_option_chain_analysis(self, symbol: str, as_of_date: str, expiry: str,
                                 strikes: Optional[List[float]] = None) -> Dict[str, Any]:
        """
        Analyze entire option chain for given expiry.
        
        Args:
            symbol: Stock symbol
            as_of_date: As-of date for valuation
            expiry: Expiry date
            strikes: List of strikes to analyze (optional)
            
        Returns:
            Option chain analysis results
        """
        try:
            # Get available strikes if not provided
            if strikes is None:
                # Get stock price for the as-of date (not current price)
                as_of_dt = datetime.strptime(as_of_date, '%Y-%m-%d').date()
                as_of_price = self._get_stock_price_for_date(symbol, as_of_dt)
                
                if as_of_price:
                    # Generate strikes around as-of date price
                    strikes = self.strike_generator.get_typical_strikes(symbol, as_of_price, range_percent=20)
                else:
                    # Fallback to current price if as-of date price not available
                    current_price = self._get_current_price_unified(symbol)
                    if current_price:
                        strikes = self.strike_generator.get_typical_strikes(symbol, current_price, range_percent=20)
                    else:
                        raise ValueError("Could not determine strikes to analyze")
            
            # Calculate for calls and puts
            call_results = self.batch_calculate(symbol, strikes, as_of_date, 'call', expiry)
            put_results = self.batch_calculate(symbol, strikes, as_of_date, 'put', expiry)
            
            return {
                'symbol': symbol,
                'as_of_date': as_of_date,
                'expiry': expiry,
                'strikes_analyzed': strikes,
                'call_options': call_results,
                'put_options': put_results,
                'analysis_timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error in option chain analysis: {e}")
            raise
    
    def get_lot_size_info(self, symbol: str, as_of_date: Optional[date] = None) -> Dict[str, Any]:
        """
        Get lot size information for a symbol.
        
        Args:
            symbol: Stock/Index symbol
            as_of_date: As-of date for lot size lookup
            
        Returns:
            Dictionary with lot size information
        """
        try:
            if isinstance(as_of_date, str):
                as_of_date = datetime.strptime(as_of_date, '%Y-%m-%d').date()
            
            lot_size = self.lot_manager.get_lot_size(symbol, as_of_date)
            lot_value = self.lot_manager.get_lot_value(symbol, as_of_date)
            is_fo = self.lot_manager.is_fo_symbol(symbol)
            
            return {
                'symbol': symbol,
                'as_of_date': as_of_date.strftime('%Y-%m-%d') if as_of_date else date.today().strftime('%Y-%m-%d'),
                'lot_size': lot_size,
                'lot_value': lot_value,
                'is_fo_available': is_fo,
                'calculation_timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting lot size info for {symbol}: {e}")
            raise
    
    def get_strike_suggestions(self, symbol: str, current_price: Optional[float] = None,
                              range_percent: float = 10) -> Dict[str, Any]:
        """
        Get strike price suggestions for a symbol.
        
        Args:
            symbol: Stock/Index symbol
            current_price: Current market price
            range_percent: Percentage range around current price
            
        Returns:
            Dictionary with strike suggestions
        """
        try:
            if current_price is None:
                current_price = self._get_current_price_unified(symbol)
                if current_price is None:
                    raise ValueError(f"Could not fetch current price for {symbol}")
            
            strikes = self.strike_generator.get_typical_strikes(symbol, current_price, range_percent)
            atm_strike = self.strike_generator.get_atm_strike(symbol, current_price)
            
            # Classify strikes
            strike_details = []
            for strike in strikes:
                classification = self.strike_generator.classify_strike(symbol, strike, current_price)
                strike_details.append({
                    'strike': strike,
                    'classification': classification,
                    'distance_from_atm': strike - atm_strike if atm_strike else 0
                })
            
            return {
                'symbol': symbol,
                'current_price': current_price,
                'atm_strike': atm_strike,
                'range_percent': range_percent,
                'strikes': strikes,
                'strike_details': strike_details,
                'total_strikes': len(strikes),
                'calculation_timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting strike suggestions for {symbol}: {e}")
            raise
    
    def get_comprehensive_volatility(self, symbol: str, as_of_date: Optional[date] = None,
                                   windows: Optional[List[int]] = None) -> Dict[str, Any]:
        """
        Get comprehensive volatility analysis for a symbol.
        
        Args:
            symbol: Stock/Index symbol
            as_of_date: As-of date for volatility analysis
            windows: List of timeframe windows
            
        Returns:
            Dictionary with comprehensive volatility data
        """
        try:
            if isinstance(as_of_date, str):
                as_of_date = datetime.strptime(as_of_date, '%Y-%m-%d').date()
            
            if windows is None:
                windows = [10, 20, 30]
            
            vol_result = self.vol_service.get_volatility(symbol, as_of_date, windows)
            
            return {
                'symbol': vol_result.symbol,
                'as_of_date': vol_result.target_date,
                'timeframes': vol_result.timeframes,
                'current_volatility': vol_result.current_volatility,
                'volatility_percentile': vol_result.volatility_percentile,
                'volatility_regime': vol_result.volatility_regime,
                'data_points_used': vol_result.data_points_used,
                'calculation_method': vol_result.calculation_method,
                'calculation_timestamp': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Error getting comprehensive volatility for {symbol}: {e}")
            raise
    
    def calculate_premium_with_lot_analysis(self, symbol: str, strike: float, as_of_date: str,
                                          option_type: str, expiry: str, **kwargs) -> Dict[str, Any]:
        """
        Calculate option premium with additional lot size and strike analysis.
        
        Args:
            symbol: Stock/Index symbol
            strike: Strike price
            as_of_date: As-of date for valuation
            option_type: 'call' or 'put'
            expiry: Expiry date
            **kwargs: Additional parameters for premium calculation
            
        Returns:
            Enhanced calculation results with lot analysis
        """
        try:
            # Get basic premium calculation
            premium_result = self.calculate_premium(symbol, strike, as_of_date, option_type, expiry, **kwargs)
            
            # Add lot size information
            as_of_dt = datetime.strptime(as_of_date, '%Y-%m-%d').date()
            lot_info = self.get_lot_size_info(symbol, as_of_dt)
            
            # Add strike analysis
            current_price = premium_result['stock_price']
            strike_classification = self.strike_generator.classify_strike(symbol, strike, current_price)
            atm_strike = self.strike_generator.get_atm_strike(symbol, current_price)
            
            # Calculate lot-based metrics
            lot_size = lot_info.get('lot_size')
            if lot_size and premium_result.get('theoretical_price'):
                total_premium = premium_result['theoretical_price'] * lot_size
                margin_required = self._estimate_margin_required(symbol, strike, current_price, 
                                                               option_type, lot_size)
            else:
                total_premium = None
                margin_required = None
            
            # Enhanced result
            enhanced_result = premium_result.copy()
            enhanced_result.update({
                'lot_info': lot_info,
                'strike_classification': strike_classification,
                'atm_strike': atm_strike,
                'distance_from_atm': strike - atm_strike if atm_strike else 0,
                'total_premium_per_lot': total_premium,
                'estimated_margin': margin_required,
                'enhanced_analysis': True
            })
            
            return enhanced_result
            
        except Exception as e:
            logger.error(f"Error in enhanced premium calculation: {e}")
            raise
    
    def _estimate_margin_required(self, symbol: str, strike: float, current_price: float,
                                 option_type: str, lot_size: int) -> Optional[float]:
        """
        Estimate margin required for option writing (rough calculation).
        
        Args:
            symbol: Stock/Index symbol
            strike: Strike price
            current_price: Current stock price
            option_type: 'call' or 'put'
            lot_size: Lot size
            
        Returns:
            Estimated margin requirement
        """
        try:
            # Simplified margin calculation (actual NSE margin is more complex)
            # This is just an approximation
            
            if option_type.lower() == 'call':
                # For call writing: roughly 10-20% of underlying value
                margin_rate = 0.15  # 15% approximation
                underlying_value = current_price * lot_size
            else:
                # For put writing: roughly 10-20% of strike value
                margin_rate = 0.15  # 15% approximation
                underlying_value = strike * lot_size
            
            estimated_margin = underlying_value * margin_rate
            return estimated_margin
            
        except Exception as e:
            logger.error(f"Error estimating margin: {e}")
            return None


if __name__ == "__main__":
    # Example usage
    calculator = OptionCalculator()
    
    try:
        # Calculate single option premium
        result = calculator.calculate_premium(
            symbol="RELIANCE",
            strike=2500,
            as_of_date="2024-01-15",
            option_type="call",
            expiry="2024-01-25"
        )
        
        print("Single Option Calculation:")
        print(f"Symbol: {result['symbol']}")
        print(f"Strike: {result['strike']}")
        print(f"Theoretical Price: ₹{result['theoretical_price']:.2f}")
        print(f"Stock Price: ₹{result['stock_price']:.2f}")
        print(f"Volatility: {result['volatility']:.4f}")
        print(f"Delta: {result['greeks']['delta']:.4f}")
        
    except Exception as e:
        print(f"Error in example: {e}")