"""
NSE Data Fetcher using jugaad-data library

This module provides functions to fetch live and historical stock/options data from NSE.
Enhanced with intelligent caching for improved performance.
"""

import pandas as pd
from datetime import datetime, date, timedelta
from typing import Optional, Dict, List, Any
import logging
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
    
    def get_stock_quote(self, symbol: str) -> Optional[Dict[str, Any]]:
        """
        Get live stock quote from NSE.
        
        Args:
            symbol: Stock symbol (e.g., 'RELIANCE', 'TCS')
            
        Returns:
            Dictionary containing stock quote data or None if error
        """
        try:
            quote = self.nse_live.stock_quote(symbol)
            return quote
        except Exception as e:
            logger.error(f"Error fetching stock quote for {symbol}: {e}")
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
            quote = self.get_stock_quote(symbol)
            if quote and 'priceInfo' in quote:
                return float(quote['priceInfo']['lastPrice'])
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
            df = stock_df(symbol=symbol, from_date=from_date, to_date=to_date, series=series)
            return df
        except Exception as e:
            logger.error(f"Error fetching historical data for {symbol}: {e}")
            return None
    
    @cache_historical_data
    def get_historical_index_data(self, index_name: str, from_date: date, to_date: date) -> Optional[pd.DataFrame]:
        """
        Get historical index data using jugaad-data.
        
        Args:
            index_name: Index name (e.g., 'NIFTY 50', 'NIFTY BANK')
            from_date: Start date
            to_date: End date
            
        Returns:
            DataFrame with historical index data or None if error
        """
        try:
            from jugaad_data.nse import index_df
            df = index_df(symbol=index_name, from_date=from_date, to_date=to_date)
            
            if df is not None and not df.empty:
                # Standardize column names to match stock data format
                # jugaad-data index_df returns columns with CH_ prefix
                column_mapping = {
                    'CH_TIMESTAMP': 'DATE',
                    'CH_OPENING_PRICE': 'OPEN', 
                    'CH_TRADE_HIGH_PRICE': 'HIGH',
                    'CH_TRADE_LOW_PRICE': 'LOW',
                    'CH_LAST_TRADED_PRICE': 'CLOSE',
                    'CH_TOT_TRADED_QTY': 'VOLUME',
                    # Fallback mappings for different possible formats
                    'Date': 'DATE',
                    'date': 'DATE',
                    'Open': 'OPEN',
                    'High': 'HIGH', 
                    'Low': 'LOW',
                    'Close': 'CLOSE',
                    'Volume': 'VOLUME'
                }
                
                # Debug: Log the actual columns we received
                logger.info(f"Index data columns for {index_name}: {list(df.columns)}")
                
                # Rename columns if they exist
                df = df.rename(columns=column_mapping)
                
                # Ensure required columns exist
                if 'DATE' not in df.columns:
                    # Check if it's in the index
                    if df.index.name in ['Date', 'date', 'CH_TIMESTAMP']:
                        df = df.reset_index()
                        df = df.rename(columns={df.columns[0]: 'DATE'})
                    elif 'CH_TIMESTAMP' in df.columns:
                        # CH_TIMESTAMP wasn't renamed, handle it
                        df = df.rename(columns={'CH_TIMESTAMP': 'DATE'})
                
                # Convert DATE column to proper date format if needed
                if 'DATE' in df.columns:
                    df['DATE'] = pd.to_datetime(df['DATE']).dt.date
                
                logger.info(f"Successfully fetched {len(df)} records for index {index_name}")
                logger.info(f"Final columns: {list(df.columns)}")
                
            return df
            
        except Exception as e:
            logger.error(f"Error fetching historical index data for {index_name}: {e}")
            return None
    
    def get_option_chain(self, symbol: str, expiry_date: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        Get option chain data for a symbol.
        
        Args:
            symbol: Stock symbol
            expiry_date: Expiry date in 'YYYY-MM-DD' format (optional)
            
        Returns:
            Option chain data or None if error
        """
        try:
            # Note: This is a placeholder implementation
            # jugaad-data's option chain method may vary
            option_chain = self.nse_live.option_chain(symbol)
            return option_chain
        except Exception as e:
            logger.error(f"Error fetching option chain for {symbol}: {e}")
            return None
    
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
            logger.warning("Using default risk-free rate of 6%")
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
            quote = self.nse_live.index_quote(index_name)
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
            if quote and 'last' in quote:
                return float(quote['last'])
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