"""
NSE Data Fetcher using jugaad-data library

This module provides functions to fetch live and historical stock/options data from NSE.
Enhanced with intelligent caching for improved performance.
"""

import pandas as pd
from datetime import datetime, date, timedelta
from typing import Optional, Dict, List, Any
import logging
import time
import random
from jugaad_data.nse import NSELive, stock_df
from jugaad_data.rbi import RBI

# Import caching decorators
from ..cache.decorators import cache_historical_data, cache_eod_prices

# Set up logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class NSEDataFetcher:
    """
    Fetches live and historical data from NSE using jugaad-data library.
    """
    
    def __init__(self):
        """Initialize NSE data fetcher."""
        self.nse_live = NSELive()
        self.rbi = RBI()
    
    def _retry_with_backoff(self, func, *args, max_retries=3, base_delay=1.0, **kwargs):
        """
        Retry a function with exponential backoff.
        
        Args:
            func: Function to retry
            *args: Positional arguments for the function
            max_retries: Maximum number of retry attempts
            base_delay: Base delay in seconds
            **kwargs: Keyword arguments for the function
            
        Returns:
            Function result or None if all retries failed
        """
        for attempt in range(max_retries + 1):
            try:
                result = func(*args, **kwargs)
                if result is not None:
                    return result
                    
                if attempt < max_retries:
                    logger.debug(f"Attempt {attempt + 1} returned None, retrying...")
                    
            except Exception as e:
                if attempt < max_retries:
                    logger.debug(f"Attempt {attempt + 1} failed with {e}, retrying...")
                else:
                    logger.error(f"All {max_retries + 1} attempts failed. Last error: {e}")
                    raise
            
            if attempt < max_retries:
                # Exponential backoff with jitter
                delay = base_delay * (2 ** attempt) + random.uniform(0, 1)
                logger.debug(f"Waiting {delay:.2f} seconds before retry...")
                time.sleep(delay)
        
        return None
    
    def get_stock_quote(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get live stock quote from NSE with retry logic.
        
        Args:
            symbol: Stock symbol (e.g., 'RELIANCE', 'TCS')
            
        Returns:
            Dictionary containing stock quote data or None if error
        """
        def _fetch_quote():
            logger.debug(f"Fetching stock quote for {symbol}")
            quote = self.nse_live.stock_quote(symbol)
            
            if quote is None:
                logger.warning(f"No quote data returned for {symbol}")
                return None
            
            logger.debug(f"Quote structure for {symbol}: {list(quote.keys()) if isinstance(quote, dict) else type(quote)}")
            return quote
        
        try:
            return self._retry_with_backoff(_fetch_quote, max_retries=2, base_delay=0.5)
        except Exception as e:
            logger.error(f"Error fetching stock quote for {symbol} after retries: {e}")
            return None
    
    def get_current_price(self, symbol: str) -> Optional[float]:
        """
        Get current stock price.
        
        Args:
            symbol: Stock symbol
            
        Returns:
            Current stock price or None if error
        """
        try:
            logger.debug(f"Getting current price for {symbol}")
            quote = self.get_stock_quote(symbol)
            
            if quote is None:
                logger.warning(f"No quote available for {symbol}")
                return None
                
            if 'priceInfo' not in quote:
                logger.warning(f"No priceInfo in quote for {symbol}. Available keys: {list(quote.keys())}")
                return None
                
            price_info = quote['priceInfo']
            if 'lastPrice' not in price_info:
                logger.warning(f"No lastPrice in priceInfo for {symbol}. Available keys: {list(price_info.keys())}")
                return None
                
            raw_price = price_info['lastPrice']
            logger.debug(f"Raw price for {symbol}: {raw_price} (type: {type(raw_price)})")
            
            try:
                price = float(raw_price)
                logger.debug(f"Converted price for {symbol}: {price}")
                
                # Validate price is positive
                if price <= 0:
                    logger.error(f"Invalid price {price} received for {symbol} - price must be positive")
                    return None
                    
                logger.debug(f"Valid price for {symbol}: ₹{price}")
                return price
                
            except (ValueError, TypeError) as ve:
                logger.error(f"Could not convert price '{raw_price}' to float for {symbol}: {ve}")
                return None
                
        except Exception as e:
            logger.error(f"Error getting current price for {symbol}: {e}")
            return None
    
    @cache_eod_prices
    def get_eod_price(self, symbol: str, target_date: date) -> Optional[float]:
        """
        Get end-of-day price for a specific date.
        
        Args:
            symbol: Stock symbol
            target_date: Target date
            
        Returns:
            EOD price or None if error
        """
        try:
            # Get single day data
            data = self.get_historical_data(symbol, target_date, target_date)
            if data is not None and not data.empty:
                return float(data.iloc[0]['CLOSE'])
            return None
        except Exception as e:
            logger.error(f"Error getting EOD price for {symbol} on {target_date}: {e}")
            return None
    
    @cache_historical_data
    def get_historical_data(self, symbol: str, from_date: date, to_date: date, 
                           series: str = "EQ") -> Optional[pd.DataFrame]:
        """
        Get historical stock data.
        
        Args:
            symbol: Stock symbol
            from_date: Start date
            to_date: End date
            series: Stock series (default: "EQ")
            
        Returns:
            DataFrame containing historical data or None if error
        """
        try:
            today = date.today()
            
            # If both dates are today or in the future, return None
            # Let the caller use live data APIs instead
            if from_date >= today:
                logger.debug(f"Date range {from_date} to {to_date} is today or future, skipping historical fetch for {symbol}")
                return None
            
            # Cap to_date at yesterday to avoid current day issues with jugaad_data
            yesterday = today - timedelta(days=1)
            if to_date >= today:
                logger.debug(f"Capping to_date from {to_date} to {yesterday} for {symbol}")
                to_date = yesterday
            
            # If to_date is now before from_date, return None
            if to_date < from_date:
                logger.debug(f"After adjustment, to_date {to_date} < from_date {from_date}, returning None")
                return None
            
            # Try to fetch data from jugaad_data
            try:
                df = stock_df(symbol=symbol, from_date=from_date, to_date=to_date, series=series)
                return df
            except Exception as inner_e:
                # Check if this is a CH_* column error (indicates no data available)
                error_str = str(inner_e)
                if 'CH_' in error_str or 'column' in error_str.lower():
                    logger.debug(f"No trading data available for {symbol} from {from_date} to {to_date} - stock may not have been traded on these dates.")
                    
                    # For single-day requests, try fallback to previous trading days
                    if from_date == to_date:
                        logger.debug(f"Attempting fallback to previous trading days for {symbol} on {from_date}")
                        fallback_data = self._get_previous_trading_day_data(symbol, from_date, max_days_back=3, series=series)
                        if fallback_data is not None:
                            logger.info(f"Successfully found fallback data for {symbol} on {from_date}")
                            return fallback_data
                    
                    logger.debug(f"No fallback data available, returning None.")
                    return None
                else:
                    # Re-raise for other types of errors
                    raise
                    
        except Exception as e:
            logger.error(f"Error fetching historical data for {symbol}: {e}")
            return None
    
    @cache_historical_data
    def get_historical_index_data(self, index_name: str, from_date: date, to_date: date) -> Optional[pd.DataFrame]:
        """
        Get historical index data using jugaad-data bhavcopy method.
        
        Args:
            index_name: Index name (e.g., 'NIFTY 50', 'NIFTY BANK', 'NIFTY')
            from_date: Start date
            to_date: End date
            
        Returns:
            DataFrame with historical index data or None if error
        """
        try:
            from jugaad_data.nse import bhavcopy_index_raw
            from datetime import timedelta
            import io
            
            today = date.today()
            
            # If both dates are today or in the future, return None
            # Let the caller use live data APIs instead
            if from_date >= today:
                logger.debug(f"Date range {from_date} to {to_date} is today or future, skipping historical fetch for index {index_name}")
                return None
            
            # Cap to_date at yesterday to avoid current day issues
            yesterday = today - timedelta(days=1)
            if to_date >= today:
                logger.debug(f"Capping to_date from {to_date} to {yesterday} for index {index_name}")
                to_date = yesterday
            
            # If to_date is now before from_date, return None
            if to_date < from_date:
                logger.debug(f"After adjustment, to_date {to_date} < from_date {from_date}, returning None")
                return None
            
            # Normalize index name for matching
            normalized_name = self._normalize_index_name(index_name)
            
            # Warn about large date ranges
            total_days = (to_date - from_date).days
            if total_days > 365:
                logger.warning(f"Large date range requested for {index_name}: {total_days} days. "
                             f"This may take several minutes. Consider smaller ranges for better performance.")
            
            # Collect data for each date in the range
            all_data = []
            current_date = from_date
            processed_count = 0
            
            while current_date <= to_date:
                try:
                    # Get bhavcopy data for this date
                    raw_data = bhavcopy_index_raw(current_date)
                    
                    if raw_data:
                        # Parse CSV data
                        df_day = pd.read_csv(io.StringIO(raw_data))
                        
                        # Filter for the requested index
                        index_rows = df_day[df_day['Index Name'].str.contains(normalized_name, case=False, na=False)]
                        
                        if not index_rows.empty:
                            # Take the first match (most specific)
                            index_row = index_rows.iloc[0]
                            
                            # Create standardized row
                            standardized_row = {
                                'DATE': current_date,
                                'OPEN': float(index_row['Open Index Value']) if pd.notna(index_row['Open Index Value']) else None,
                                'HIGH': float(index_row['High Index Value']) if pd.notna(index_row['High Index Value']) else None,
                                'LOW': float(index_row['Low Index Value']) if pd.notna(index_row['Low Index Value']) else None,
                                'CLOSE': float(index_row['Closing Index Value']) if pd.notna(index_row['Closing Index Value']) else None,
                                'VOLUME': 0  # Not available for indices
                            }
                            
                            all_data.append(standardized_row)
                            
                except Exception as date_error:
                    # Check if this is a CH_* column error or missing data
                    error_str = str(date_error)
                    if 'CH_' in error_str or 'column' in error_str.lower():
                        logger.debug(f"No trading data available for index {index_name} on {current_date} - index may not have been calculated on this date. Skipping.")
                    else:
                        logger.debug(f"No data for {index_name} on {current_date}: {date_error}")
                
                processed_count += 1
                current_date += timedelta(days=1)
                
                # Progress reporting for large ranges
                if total_days > 90 and processed_count % 100 == 0:
                    logger.info(f"Progress: {processed_count}/{total_days} days processed for {index_name} "
                               f"({len(all_data)} records found so far)")
            
            if all_data:
                # Create DataFrame from collected data
                df = pd.DataFrame(all_data)
                
                # Sort by date
                df = df.sort_values('DATE').reset_index(drop=True)
                
                # Remove rows with no data
                df = df.dropna(subset=['CLOSE'])
                
                logger.info(f"Successfully fetched {len(df)} records for index {index_name}")
                logger.info(f"Date range: {df['DATE'].min()} to {df['DATE'].max()}")
                
                return df
            else:
                logger.warning(f"No data found for index {index_name} from {from_date} to {to_date}")
                return None
            
        except Exception as e:
            logger.error(f"Error fetching historical index data for {index_name}: {e}")
            return None
    
    def _normalize_index_name(self, index_name: str) -> str:
        """
        Normalize index name for matching with bhavcopy data.
        
        Args:
            index_name: Input index name
            
        Returns:
            Normalized name for pattern matching
        """
        # Convert to upper case for consistent matching
        normalized = index_name.upper().strip()
        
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
        return index_name
    
    def get_option_chain(self, symbol: str, as_of_date: date,
                        expiry_date: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Get option chain data for a symbol.
        Since jugaad-data doesn't support option chains, we generate a simulated option chain
        using Black-Scholes model with realistic NSE strike intervals.
        
        Args:
            symbol: Stock symbol
            as_of_date: Reference date for the option chain (REQUIRED)
                       This determines which date's prices and context to use
            expiry_date: Expiry date in 'YYYY-MM-DD' format (optional)
                        If None, uses current month's expiry from as_of_date
            
        Returns:
            Simulated option chain data in NSE format or None if error
        """
        try:
            logger.debug(f"get_option_chain called: symbol={symbol}, as_of_date={as_of_date}, expiry_date={expiry_date}")
            logger.debug(f"Current date: {date.today()}, Using reference date: {as_of_date}")
            
            # Add call stack for first few calls to understand client usage
            if not hasattr(self, '_debug_call_count'):
                self._debug_call_count = 0
            self._debug_call_count += 1
            
            if self._debug_call_count <= 3:  # Log stack for first 3 calls
                import traceback
                logger.debug(f"Call stack (call #{self._debug_call_count}):\n" + 
                           "".join(traceback.format_stack()[-4:-1]))
            
            return self._generate_simulated_option_chain(symbol, as_of_date, expiry_date)
        except Exception as e:
            logger.error(f"Error generating simulated option chain for {symbol}: {e}")
            return None
    
    def _generate_simulated_option_chain(self, symbol: str, as_of_date: date,
                                        expiry_date: Optional[str] = None) -> Dict[str, Any]:
        """
        Generate a simulated option chain using Black-Scholes model with realistic NSE strikes.
        
        Args:
            symbol: Stock symbol
            as_of_date: Reference date for the option chain (REQUIRED)
            expiry_date: Expiry date (if None, uses current month's expiry from as_of_date)
            
        Returns:
            Simulated option chain in NSE format
        """
        from datetime import timedelta
        import math
        
        logger.debug(f"Generating option chain for {symbol} as of {as_of_date}")
        
        # Get price as of the reference date
        if as_of_date < date.today():
            # Historical date - use historical price
            logger.debug(f"Using historical price for {symbol} on {as_of_date}")
            current_price = self.get_eod_price(symbol, as_of_date)
            if not current_price:
                # Try getting fallback historical price (previous trading day)
                for days_back in range(1, 4):
                    fallback_date = as_of_date - timedelta(days=days_back)
                    current_price = self.get_eod_price(symbol, fallback_date)
                    if current_price:
                        logger.debug(f"Using fallback price from {fallback_date} for {symbol}")
                        break
        else:
            # Current/future date - use current price
            logger.debug(f"Using current price for {symbol}")
            current_price = self.get_current_price(symbol)
            if not current_price:
                # Try getting recent EOD price
                recent_date = as_of_date - timedelta(days=1)
                current_price = self.get_eod_price(symbol, recent_date)
            
        if not current_price:
            logger.warning(f"Could not get price for {symbol} as of {as_of_date}, using default of 1000")
            current_price = 1000.0
        
        # Generate realistic strikes
        strikes = self._generate_realistic_strikes(symbol, current_price)
        
        # Smart expiry date logic
        if not expiry_date:
            # Get current month's expiry from as_of_date
            expiry_dt = self.get_monthly_expiry(as_of_date.year, as_of_date.month)
            
            # If current month's expiry has already passed relative to as_of_date,
            # use next month's expiry
            if expiry_dt < as_of_date:
                expiry_dt = self._get_next_monthly_expiry(as_of_date)
            
            expiry_date = expiry_dt.strftime('%Y-%m-%d')
            logger.debug(f"Using monthly expiry {expiry_date} for as_of_date {as_of_date}")
        else:
            expiry_dt = datetime.strptime(expiry_date, '%Y-%m-%d').date()
        
        # Calculate time to expiry from reference date (not today)
        days_to_expiry = (expiry_dt - as_of_date).days
        time_to_expiry = max(1, days_to_expiry) / 365.0  # Convert to years
        
        # Get basic parameters for Black-Scholes
        risk_free_rate = self.get_risk_free_rate() or 0.06
        volatility = self._estimate_volatility(symbol, current_price)
        
        # Generate option chain data
        option_data = []
        
        for strike in strikes:
            # Calculate call and put prices using simplified Black-Scholes
            call_price = self._calculate_black_scholes_price(
                current_price, strike, time_to_expiry, risk_free_rate, volatility, 'call'
            )
            put_price = self._calculate_black_scholes_price(
                current_price, strike, time_to_expiry, risk_free_rate, volatility, 'put'
            )
            
            # Format in NSE option chain structure
            strike_data = {
                'strikePrice': strike,
                'CE': {
                    'lastPrice': round(call_price, 2),
                    'change': 0,
                    'pChange': 0,
                    'bid': round(call_price * 0.98, 2),
                    'ask': round(call_price * 1.02, 2),
                    'openInterest': 0,
                    'changeinOpenInterest': 0
                },
                'PE': {
                    'lastPrice': round(put_price, 2),
                    'change': 0,
                    'pChange': 0,
                    'bid': round(put_price * 0.98, 2),
                    'ask': round(put_price * 1.02, 2),
                    'openInterest': 0,
                    'changeinOpenInterest': 0
                }
            }
            option_data.append(strike_data)
        
        # Create NSE-style option chain response
        option_chain = {
            'records': {
                'data': option_data,
                'expiryDates': [expiry_date],
                'strikePrices': strikes
            },
            'filtered': {
                'data': option_data
            }
        }
        
        logger.info(f"Generated simulated option chain for {symbol} with {len(strikes)} strikes, expiry: {expiry_date}")
        return option_chain
    
    def _generate_realistic_strikes(self, symbol: str, current_price: float) -> List[float]:
        """
        Generate realistic strike prices following NSE conventions.
        
        Args:
            symbol: Stock symbol
            current_price: Current stock price
            
        Returns:
            List of realistic strike prices
        """
        strikes = []
        
        # Special handling for indices
        symbol_upper = symbol.upper()
        if 'NIFTY' in symbol_upper:
            if 'BANK' in symbol_upper:
                interval = 100  # BANKNIFTY: 100 point intervals
            elif 'FIN' in symbol_upper:
                interval = 50   # FINNIFTY: 50 point intervals
            else:
                interval = 50   # NIFTY 50: 50 point intervals
                
            # Generate strikes from -15% to +15% of current price
            base_strike = round(current_price / interval) * interval
            for i in range(-15, 16):  # 31 strikes total
                strike = base_strike + (i * interval)
                if strike > 0:  # Only positive strikes
                    strikes.append(float(strike))
        
        else:  # Stocks - Follow NSE strike interval rules
            # Determine interval based on price
            if current_price < 50:
                interval = 2.5
            elif current_price < 250:
                interval = 5
            elif current_price < 500:
                interval = 10
            elif current_price < 1000:
                interval = 20
            elif current_price < 2500:
                interval = 25
            elif current_price < 5000:
                interval = 50
            else:
                interval = 100
            
            # Generate strikes from -20% to +20% of current price
            lower_bound = current_price * 0.8
            upper_bound = current_price * 1.2
            
            # Start from nearest strike below lower bound
            start_strike = (lower_bound // interval) * interval
            current_strike = start_strike
            
            while current_strike <= upper_bound:
                if current_strike > 0:  # Only positive strikes
                    strikes.append(float(current_strike))
                current_strike += interval
        
        return sorted(strikes)
    
    def _estimate_volatility(self, symbol: str, current_price: float) -> float:
        """Estimate volatility from recent price history."""
        try:
            # Get 30 days of historical data
            end_date = date.today()
            start_date = end_date - timedelta(days=30)
            
            hist_data = self.get_historical_data(symbol, start_date, end_date)
            if hist_data is not None and len(hist_data) > 5:
                # Calculate daily returns
                hist_data['returns'] = hist_data['CLOSE'].pct_change()
                daily_vol = hist_data['returns'].std()
                # Annualize volatility
                annual_vol = daily_vol * (252 ** 0.5)
                return max(0.1, min(1.0, annual_vol))  # Cap between 10% and 100%
            
        except Exception as e:
            logger.debug(f"Could not calculate volatility for {symbol}: {e}")
        
        # Default volatility based on symbol type
        if 'NIFTY' in symbol.upper():
            return 0.15  # 15% for indices
        else:
            return 0.25  # 25% for stocks
    
    def _calculate_black_scholes_price(self, spot: float, strike: float, time_to_expiry: float,
                                     risk_free_rate: float, volatility: float, option_type: str) -> float:
        """
        Calculate Black-Scholes option price.
        
        Args:
            spot: Current stock price
            strike: Strike price
            time_to_expiry: Time to expiry in years
            risk_free_rate: Risk-free rate
            volatility: Volatility
            option_type: 'call' or 'put'
            
        Returns:
            Option price
        """
        import math
        from scipy.stats import norm
        
        try:
            # Handle edge cases
            if time_to_expiry <= 0:
                if option_type.lower() == 'call':
                    return max(0, spot - strike)
                else:
                    return max(0, strike - spot)
            
            # Calculate d1 and d2
            d1 = (math.log(spot / strike) + (risk_free_rate + 0.5 * volatility ** 2) * time_to_expiry) / (volatility * math.sqrt(time_to_expiry))
            d2 = d1 - volatility * math.sqrt(time_to_expiry)
            
            # Calculate option price
            if option_type.lower() == 'call':
                price = spot * norm.cdf(d1) - strike * math.exp(-risk_free_rate * time_to_expiry) * norm.cdf(d2)
            else:  # put
                price = strike * math.exp(-risk_free_rate * time_to_expiry) * norm.cdf(-d2) - spot * norm.cdf(-d1)
            
            return max(0.01, price)  # Minimum price of 0.01
            
        except Exception as e:
            logger.debug(f"Error in Black-Scholes calculation: {e}")
            # Fallback: simple intrinsic value
            if option_type.lower() == 'call':
                return max(0.01, spot - strike)
            else:
                return max(0.01, strike - spot)
    
    def get_derivatives_data(self, symbol: str, from_date: date, to_date: date,
                           expiry: date, instrument_type: str, strike: Optional[float] = None,
                           option_type: Optional[str] = None) -> Optional[pd.DataFrame]:
        """
        Get historical derivatives data.
        
        Args:
            symbol: Symbol name
            from_date: Start date
            to_date: End date
            expiry: Expiry date
            instrument_type: 'FUTSTK', 'FUTIDX', 'OPTSTK', 'OPTIDX'
            strike: Strike price (for options)
            option_type: 'CE' for call, 'PE' for put (for options)
            
        Returns:
            DataFrame containing derivatives data or None if error
        """
        try:
            # Note: This would typically use CLI or custom implementation
            # since jugaad-data's derivatives method structure may vary
            logger.warning("Derivatives data fetching needs CLI implementation")
            return None
        except Exception as e:
            logger.error(f"Error fetching derivatives data: {e}")
            return None
    
    def get_risk_free_rate(self) -> Optional[float]:
        """
        Get current risk-free rate from RBI.
        
        Returns:
            Risk-free rate as decimal (e.g., 0.05 for 5%) or None if error
        """
        try:
            # For now, use a default risk-free rate
            # RBI data structure may need specific implementation
            logger.debug("Using default risk-free rate of 6%")
            return 0.06
        except Exception as e:
            logger.error(f"Error fetching risk-free rate: {e}")
            # Default fallback rate
            return 0.06
    
    def get_index_quote(self, index_name: str) -> Optional[Dict[str, Any]]:
        """
        Get live index quote.
        
        Args:
            index_name: Index name (e.g., 'NIFTY 50', 'SENSEX')
            
        Returns:
            Index quote data or None if error
        """
        try:
            quote = self.nse_live.live_index(index_name)
            return quote
        except Exception as e:
            logger.error(f"Error fetching index quote for {index_name}: {e}")
            return None
    
    def get_index_current_price(self, index_name: str) -> Optional[float]:
        """
        Get current index price.
        
        Args:
            index_name: Index name
            
        Returns:
            Current index price or None if error
        """
        try:
            quote = self.get_index_quote(index_name)
            if quote and 'data' in quote and len(quote['data']) > 0:
                # The first item in data array contains the index information
                index_data = quote['data'][0]
                if 'lastPrice' in index_data:
                    price = float(index_data['lastPrice'])
                    # Validate price is positive
                    if price <= 0:
                        logger.error(f"Invalid index price {price} received for {index_name}")
                        return None
                    return price
            return None
        except Exception as e:
            logger.error(f"Error getting current index price for {index_name}: {e}")
            return None
    
    def is_trading_day(self, check_date: date) -> bool:
        """
        Check if a given date is a trading day.
        
        Args:
            check_date: Date to check
            
        Returns:
            True if trading day, False otherwise
        """
        # Basic check - weekends are not trading days
        # This can be enhanced with actual NSE holiday calendar
        return check_date.weekday() < 5
    
    def get_nearest_trading_day(self, target_date: date, direction: str = 'before') -> date:
        """
        Get nearest trading day to target date.
        
        Args:
            target_date: Target date
            direction: 'before' or 'after'
            
        Returns:
            Nearest trading day
        """
        current_date = target_date
        delta = timedelta(days=-1 if direction == 'before' else 1)
        
        while not self.is_trading_day(current_date):
            current_date += delta
        
        return current_date
    
    def _get_next_monthly_expiry(self, from_date: date) -> date:
        """
        Get the next monthly expiry date from a given date.
        Uses the NSE convention: last Thursday of the month.
        """
        from ..utils.expiry_calendar import get_next_monthly_expiry
        return get_next_monthly_expiry(from_date)
    
    def get_monthly_expiry(self, year: int, month: int) -> date:
        """
        Get the monthly expiry date for NSE F&O contracts.
        NSE monthly expiry is the last Thursday of the month.
        
        Args:
            year: Year (e.g., 2025)
            month: Month (1-12)
            
        Returns:
            date: The expiry date (last Thursday of the month)
        """
        from ..utils.expiry_calendar import get_monthly_expiry
        return get_monthly_expiry(year, month)
    
    def _get_previous_trading_day_data(self, symbol: str, target_date: date, max_days_back: int = 3, series: str = "EQ") -> Optional[pd.DataFrame]:
        """
        Try to get data from previous trading days when exact date has no data.
        
        This handles holidays, weekends, and data gaps by looking backwards
        up to max_days_back for valid trading data.
        
        Args:
            symbol: Stock symbol
            target_date: Original target date
            max_days_back: Maximum days to look backwards (default: 3)
            series: Stock series (default: "EQ")
            
        Returns:
            DataFrame with data from previous trading day, or None if not found
        """
        for days_back in range(1, max_days_back + 1):
            fallback_date = target_date - timedelta(days=days_back)
            
            try:
                # Try to fetch data for the fallback date
                df = stock_df(symbol=symbol, from_date=fallback_date, to_date=fallback_date, series=series)
                
                if df is not None and not df.empty:
                    logger.debug(f"Using data from {fallback_date} as fallback for {symbol} on {target_date}")
                    
                    # Keep original date info for reference
                    df['ORIG_DATE'] = df['DATE']
                    df['FALLBACK_DAYS'] = days_back
                    
                    # Update the DATE column to reflect the requested date
                    # This maintains consistency with the expected date format
                    df['DATE'] = target_date
                    
                    return df
                    
            except Exception as fallback_error:
                # Check if this is a CH_* column error (indicates no data available)
                error_str = str(fallback_error)
                if 'CH_' in error_str or 'column' in error_str.lower():
                    logger.debug(f"No trading data available for {symbol} on fallback date {fallback_date}")
                else:
                    logger.debug(f"Error fetching fallback data for {symbol} on {fallback_date}: {fallback_error}")
                continue
        
        logger.debug(f"No trading data found for {symbol} within {max_days_back} days before {target_date}")
        return None
    
    def validate_symbol(self, symbol: str) -> bool:
        """
        Validate if symbol exists in NSE.
        
        Args:
            symbol: Stock symbol to validate
            
        Returns:
            True if valid symbol, False otherwise
        """
        try:
            quote = self.get_stock_quote(symbol)
            return quote is not None
        except:
            return False


class OptionDataProcessor:
    """
    Process and format option-related data.
    """
    
    @staticmethod
    def extract_option_price(option_data: Dict[str, Any], strike: float, 
                           option_type: str) -> Optional[float]:
        """
        Extract option price from option chain data.
        
        Args:
            option_data: Option chain data
            strike: Strike price
            option_type: 'call' or 'put'
            
        Returns:
            Option price or None if not found
        """
        try:
            # Implementation depends on actual NSE option chain data structure
            # This is a placeholder
            if not option_data or 'records' not in option_data:
                return None
            
            records = option_data['records']['data']
            for record in records:
                if record.get('strikePrice') == strike:
                    if option_type.lower() == 'call' and 'CE' in record:
                        return record['CE'].get('lastPrice')
                    elif option_type.lower() == 'put' and 'PE' in record:
                        return record['PE'].get('lastPrice')
            
            return None
        except Exception as e:
            logger.error(f"Error extracting option price: {e}")
            return None
    
    @staticmethod
    def get_available_strikes(option_data: Dict[str, Any]) -> List[float]:
        """
        Get list of available strike prices from option chain.
        
        Args:
            option_data: Option chain data
            
        Returns:
            List of available strike prices
        """
        try:
            if not option_data or 'records' not in option_data:
                return []
            
            strikes = []
            records = option_data['records']['data']
            for record in records:
                if 'strikePrice' in record:
                    strikes.append(record['strikePrice'])
            
            return sorted(list(set(strikes)))
        except Exception as e:
            logger.error(f"Error getting available strikes: {e}")
            return []
    
    @staticmethod
    def get_available_expiries(option_data: Dict[str, Any]) -> List[str]:
        """
        Get list of available expiry dates from option chain.
        
        Args:
            option_data: Option chain data
            
        Returns:
            List of available expiry dates
        """
        try:
            if not option_data or 'records' not in option_data:
                return []
            
            expiries = []
            if 'expiryDates' in option_data['records']:
                expiries = option_data['records']['expiryDates']
            
            return expiries
        except Exception as e:
            logger.error(f"Error getting available expiries: {e}")
            return []


if __name__ == "__main__":
    # Example usage
    fetcher = NSEDataFetcher()
    
    # Test stock quote
    quote = fetcher.get_stock_quote("RELIANCE")
    if quote:
        print(f"RELIANCE current price: {fetcher.get_current_price('RELIANCE')}")
    
    # Test historical data
    end_date = date.today()
    start_date = end_date - timedelta(days=30)
    hist_data = fetcher.get_historical_data("RELIANCE", start_date, end_date)
    if hist_data is not None:
        print(f"Historical data shape: {hist_data.shape}")
    
    # Test risk-free rate
    rf_rate = fetcher.get_risk_free_rate()
    print(f"Risk-free rate: {rf_rate:.4f}")