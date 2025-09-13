"""
Historical Options Data Fetcher

⚠️  CRITICAL WARNING: This module fetches ACTUAL historical option prices ⚠️

This module is ONLY for model validation and comparison purposes.
DO NOT USE FOR BACKTESTING - will introduce look-ahead bias!

For backtesting, use only OptionCalculator which returns theoretical prices.
This module should only be used in validation scripts like simple_compare.py.

This module fetches historical option prices from NSE using jugaad-data
for comparison with theoretical Black-Scholes prices.
"""

import pandas as pd
import numpy as np
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Tuple, Any
import logging
from pathlib import Path

from jugaad_data.nse import derivatives_raw, stock_raw
from ..cache.storage import ParquetStorageManager

logger = logging.getLogger(__name__)


class HistoricalOptionsDataFetcher:
    """
    ⚠️  WARNING: Fetches ACTUAL historical option prices - DO NOT USE FOR BACKTESTING! ⚠️
    
    This class is designed ONLY for model validation and comparison purposes.
    Using historical option prices in backtesting introduces look-ahead bias.
    
    For backtesting scenarios, use only OptionCalculator which provides 
    theoretical prices calculated using Black-Scholes model.
    
    Fetches and manages historical option price data from NSE using jugaad-data.
    """
    
    def __init__(self, cache_dir: Optional[str] = None):
        """
        Initialize historical options data fetcher.
        
        ⚠️  WARNING: This fetcher returns ACTUAL historical option prices!
        Only use for validation/comparison, never for backtesting!
        
        Args:
            cache_dir: Directory for caching option data
        """
        # Issue runtime warning
        logger.warning("⚠️  HISTORICAL OPTIONS FETCHER INITIALIZED ⚠️")
        logger.warning("This fetches ACTUAL historical option prices - DO NOT use for backtesting!")
        logger.warning("Only use for model validation and comparison purposes.")
        
        self.cache_dir = Path(cache_dir) if cache_dir else Path.home() / ".nse_options_cache" / "historical_options"
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.storage = ParquetStorageManager(str(self.cache_dir))
        
    def fetch_historical_options(self, symbol: str, from_date: date, to_date: date,
                                expiry_date: date, strikes: List[float],
                                option_types: List[str] = ['CE', 'PE']) -> pd.DataFrame:
        """
        Fetch historical option prices for multiple strikes and types.
        
        Args:
            symbol: Stock/Index symbol (e.g., 'NIFTY', 'ITC')
            from_date: Start date
            to_date: End date
            expiry_date: Option expiry date
            strikes: List of strike prices
            option_types: List of option types ['CE', 'PE']
            
        Returns:
            DataFrame with historical option prices
        """
        try:
            # Determine instrument type
            instrument_type = self._get_instrument_type(symbol)
            
            all_data = []
            total_combinations = len(strikes) * len(option_types)
            processed = 0
            
            logger.info(f"Fetching historical options for {symbol}: {total_combinations} combinations")
            
            for strike in strikes:
                for option_type in option_types:
                    try:
                        # Check cache first
                        cache_key = f"{symbol}_{expiry_date}_{strike}_{option_type}"
                        cached_data = self._get_cached_data(cache_key, from_date, to_date)
                        
                        if cached_data is not None:
                            logger.debug(f"Using cached data for {cache_key}")
                            option_data = cached_data
                        else:
                            # Fetch from API
                            logger.info(f"Fetching {symbol} {strike} {option_type} from API")
                            raw_data = derivatives_raw(
                                symbol=symbol,
                                from_date=from_date,
                                to_date=to_date,
                                expiry_date=expiry_date,
                                instrument_type=instrument_type,
                                strike_price=strike,
                                option_type=option_type
                            )
                            
                            if raw_data:
                                option_data = self._process_raw_data(raw_data, symbol, strike, option_type, expiry_date)
                                # Cache the processed data
                                self._cache_data(cache_key, option_data, from_date, to_date)
                            else:
                                logger.warning(f"No data found for {symbol} {strike} {option_type}")
                                continue
                        
                        if option_data is not None and not option_data.empty:
                            all_data.append(option_data)
                        
                        processed += 1
                        if processed % 5 == 0:
                            logger.info(f"Progress: {processed}/{total_combinations} combinations processed")
                            
                    except Exception as e:
                        logger.error(f"Error fetching {symbol} {strike} {option_type}: {e}")
                        continue
            
            if all_data:
                # Combine all data
                combined_df = pd.concat(all_data, ignore_index=True)
                combined_df = combined_df.sort_values(['date', 'strike', 'option_type']).reset_index(drop=True)
                
                logger.info(f"Successfully fetched {len(combined_df)} option price records")
                return combined_df
            else:
                logger.warning(f"No option data found for {symbol}")
                return pd.DataFrame()
                
        except Exception as e:
            logger.error(f"Error in fetch_historical_options: {e}")
            raise
    
    def fetch_option_chain_history(self, symbol: str, dates: List[date], 
                                  expiry_date: date, strike_range: Tuple[float, float],
                                  strike_interval: float = 50) -> pd.DataFrame:
        """
        Fetch historical option chain data for specific dates.
        
        Args:
            symbol: Stock/Index symbol
            dates: List of dates to fetch data for
            expiry_date: Option expiry date
            strike_range: (min_strike, max_strike)
            strike_interval: Strike price interval
            
        Returns:
            DataFrame with option chain history
        """
        try:
            # Generate strike prices
            min_strike, max_strike = strike_range
            strikes = list(np.arange(min_strike, max_strike + strike_interval, strike_interval))
            
            all_chain_data = []
            
            for target_date in dates:
                try:
                    logger.info(f"Fetching option chain for {symbol} on {target_date}")
                    
                    # Fetch data for a small range around the target date
                    start_date = target_date - timedelta(days=2)
                    end_date = target_date + timedelta(days=2)
                    
                    chain_data = self.fetch_historical_options(
                        symbol=symbol,
                        from_date=start_date,
                        to_date=end_date,
                        expiry_date=expiry_date,
                        strikes=strikes
                    )
                    
                    if not chain_data.empty:
                        # Filter for the specific date
                        target_data = chain_data[chain_data['date'] == target_date]
                        if not target_data.empty:
                            all_chain_data.append(target_data)
                            logger.info(f"Found {len(target_data)} option records for {target_date}")
                        else:
                            logger.warning(f"No data found for {target_date}")
                    
                except Exception as e:
                    logger.error(f"Error fetching chain data for {target_date}: {e}")
                    continue
            
            if all_chain_data:
                result_df = pd.concat(all_chain_data, ignore_index=True)
                logger.info(f"Total option chain records: {len(result_df)}")
                return result_df
            else:
                return pd.DataFrame()
                
        except Exception as e:
            logger.error(f"Error in fetch_option_chain_history: {e}")
            raise
    
    def get_available_expiries(self, symbol: str, from_date: date, to_date: date) -> List[date]:
        """
        Get available expiry dates for a symbol in the date range.
        
        Args:
            symbol: Stock/Index symbol
            from_date: Start date
            to_date: End date
            
        Returns:
            List of available expiry dates
        """
        try:
            from jugaad_data.nse.archives import expiry_dates
            
            # Get expiry dates from jugaad-data
            expiries = expiry_dates(from_date, to_date)
            
            # Filter for relevant expiries (within reasonable range)
            filtered_expiries = []
            for expiry in expiries:
                if from_date <= expiry <= (to_date + timedelta(days=90)):
                    filtered_expiries.append(expiry)
            
            return sorted(filtered_expiries)
            
        except Exception as e:
            logger.error(f"Error getting expiry dates: {e}")
            # Fallback: generate monthly expiries
            return self._generate_monthly_expiries(from_date, to_date)
    
    def get_single_option_price(self, symbol: str, target_date: date, 
                               expiry_date: date, strike: float, 
                               option_type: str = 'CE') -> Optional[float]:
        """
        Get historical option price for a single option on a specific date.
        
        ⚠️  WARNING: Returns ACTUAL historical option price - DO NOT use for backtesting!
        
        Args:
            symbol: Stock/Index symbol (e.g., 'NIFTY', 'ITC')
            target_date: Specific date to get price for
            expiry_date: Option expiry date
            strike: Strike price
            option_type: 'CE' for call, 'PE' for put
            
        Returns:
            Historical option price if available, None otherwise
        """
        try:
            # Fetch data for a small range around target date
            from_date = target_date - timedelta(days=2)
            to_date = target_date + timedelta(days=2)
            
            logger.info(f"Fetching historical option price: {symbol} {strike} {option_type} on {target_date}")
            
            option_data = self.fetch_historical_options(
                symbol=symbol,
                from_date=from_date,
                to_date=to_date,
                expiry_date=expiry_date,
                strikes=[strike],
                option_types=[option_type]
            )
            
            if not option_data.empty:
                # Filter for exact date
                exact_date_data = option_data[option_data['date'] == target_date]
                
                if not exact_date_data.empty:
                    # Prefer close price, fallback to last_traded_price
                    close_price = exact_date_data['close'].iloc[0]
                    last_price = exact_date_data['last_traded_price'].iloc[0]
                    
                    price = close_price if close_price > 0 else last_price
                    
                    if price > 0:
                        logger.info(f"Found historical price: ₹{price:.2f}")
                        return float(price)
                    else:
                        logger.warning(f"Invalid price data for {symbol} {strike} {option_type} on {target_date}")
                else:
                    logger.warning(f"No exact date match for {target_date}")
            else:
                logger.warning(f"No option data found for {symbol} {strike} {option_type}")
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting single option price: {e}")
            return None
    
    def _get_instrument_type(self, symbol: str) -> str:
        """Determine instrument type based on symbol."""
        index_symbols = ['NIFTY', 'BANKNIFTY', 'FINNIFTY', 'MIDCPNIFTY']
        if any(idx in symbol.upper() for idx in index_symbols):
            return 'OPTIDX'
        else:
            return 'OPTSTK'
    
    def _process_raw_data(self, raw_data: List[Dict], symbol: str, strike: float, 
                         option_type: str, expiry_date: date) -> pd.DataFrame:
        """Process raw API data into standardized format."""
        try:
            if not raw_data:
                return pd.DataFrame()
            
            processed_records = []
            
            for record in raw_data:
                try:
                    # Parse date
                    date_str = record.get('FH_TIMESTAMP', '')
                    if date_str:
                        record_date = datetime.strptime(date_str, '%d-%b-%Y').date()
                    else:
                        continue
                    
                    # Extract relevant fields
                    processed_record = {
                        'symbol': symbol,
                        'date': record_date,
                        'expiry_date': expiry_date,
                        'strike': strike,
                        'option_type': option_type,
                        'open': float(record.get('FH_OPENING_PRICE', 0) or 0),
                        'high': float(record.get('FH_TRADE_HIGH_PRICE', 0) or 0),
                        'low': float(record.get('FH_TRADE_LOW_PRICE', 0) or 0),
                        'close': float(record.get('FH_CLOSING_PRICE', 0) or 0),
                        'last_traded_price': float(record.get('FH_LAST_TRADED_PRICE', 0) or 0),
                        'settle_price': float(record.get('FH_SETTLE_PRICE', 0) or 0),
                        'volume': int(record.get('FH_TOT_TRADED_QTY', 0) or 0),
                        'turnover': float(record.get('FH_TOT_TRADED_VAL', 0) or 0),
                        'open_interest': int(record.get('FH_OPEN_INT', 0) or 0),
                        'change_in_oi': int(record.get('FH_CHANGE_IN_OI', 0) or 0)
                    }
                    
                    processed_records.append(processed_record)
                    
                except Exception as e:
                    logger.warning(f"Error processing record: {e}")
                    continue
            
            if processed_records:
                df = pd.DataFrame(processed_records)
                return df
            else:
                return pd.DataFrame()
                
        except Exception as e:
            logger.error(f"Error processing raw data: {e}")
            return pd.DataFrame()
    
    def _get_cached_data(self, cache_key: str, from_date: date, to_date: date) -> Optional[pd.DataFrame]:
        """Get cached option data if available."""
        try:
            cache_file = self.cache_dir / f"{cache_key}.parquet"
            if cache_file.exists():
                df = pd.read_parquet(cache_file)
                df['date'] = pd.to_datetime(df['date']).dt.date
                df['expiry_date'] = pd.to_datetime(df['expiry_date']).dt.date
                
                # Filter for requested date range
                mask = (df['date'] >= from_date) & (df['date'] <= to_date)
                filtered_df = df[mask]
                
                if not filtered_df.empty:
                    return filtered_df
            
            return None
            
        except Exception as e:
            logger.debug(f"Cache miss for {cache_key}: {e}")
            return None
    
    def _cache_data(self, cache_key: str, data: pd.DataFrame, from_date: date, to_date: date) -> None:
        """Cache processed option data."""
        try:
            if data.empty:
                return
            
            cache_file = self.cache_dir / f"{cache_key}.parquet"
            
            # Load existing data if available
            existing_data = None
            if cache_file.exists():
                try:
                    existing_data = pd.read_parquet(cache_file)
                    existing_data['date'] = pd.to_datetime(existing_data['date']).dt.date
                    existing_data['expiry_date'] = pd.to_datetime(existing_data['expiry_date']).dt.date
                except:
                    existing_data = None
            
            # Combine with new data
            if existing_data is not None:
                combined_data = pd.concat([existing_data, data], ignore_index=True)
                combined_data = combined_data.drop_duplicates(['date', 'strike', 'option_type']).reset_index(drop=True)
            else:
                combined_data = data
            
            # Save to cache
            combined_data.to_parquet(cache_file, index=False)
            logger.debug(f"Cached {len(data)} records for {cache_key}")
            
        except Exception as e:
            logger.warning(f"Error caching data for {cache_key}: {e}")
    
    def _generate_monthly_expiries(self, from_date: date, to_date: date) -> List[date]:
        """Generate monthly expiry dates as fallback."""
        expiries = []
        current = from_date.replace(day=1)
        
        while current <= to_date:
            # Last Thursday of the month (approximate)
            last_day = (current.replace(month=current.month + 1) - timedelta(days=1)) if current.month < 12 else current.replace(year=current.year + 1, month=1, day=1) - timedelta(days=1)
            
            # Find last Thursday
            days_back = (last_day.weekday() - 3) % 7
            if days_back == 0 and last_day.weekday() != 3:
                days_back = 7
            expiry = last_day - timedelta(days=days_back)
            
            if from_date <= expiry <= to_date + timedelta(days=30):
                expiries.append(expiry)
            
            # Move to next month
            if current.month == 12:
                current = current.replace(year=current.year + 1, month=1)
            else:
                current = current.replace(month=current.month + 1)
        
        return expiries
    
    def clear_cache(self, symbol: Optional[str] = None) -> None:
        """Clear cached option data."""
        try:
            if symbol:
                # Clear specific symbol cache
                for cache_file in self.cache_dir.glob(f"{symbol}_*.parquet"):
                    cache_file.unlink()
                logger.info(f"Cleared cache for {symbol}")
            else:
                # Clear all cache
                for cache_file in self.cache_dir.glob("*.parquet"):
                    cache_file.unlink()
                logger.info("Cleared entire options cache")
                
        except Exception as e:
            logger.error(f"Error clearing cache: {e}")


if __name__ == "__main__":
    # Example usage
    fetcher = HistoricalOptionsDataFetcher()
    
    # Test with NIFTY options
    from_date = date(2024, 1, 1)
    to_date = date(2024, 1, 31)
    expiry = date(2024, 1, 25)
    strikes = [24000, 24100, 24200]
    
    try:
        data = fetcher.fetch_historical_options(
            symbol="NIFTY",
            from_date=from_date,
            to_date=to_date,
            expiry_date=expiry,
            strikes=strikes
        )
        
        if not data.empty:
            print(f"Fetched {len(data)} option records")
            print(data.head())
        else:
            print("No data fetched")
            
    except Exception as e:
        print(f"Error in example: {e}")