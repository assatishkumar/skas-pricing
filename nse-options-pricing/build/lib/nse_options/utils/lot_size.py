"""
Lot Size Lookup Module

This module provides functionality to get lot sizes for NSE F&O stocks and indices
for specific dates. Lot sizes change over time, so historical lookup is important.
"""

import pandas as pd
import logging
from datetime import datetime, date
from typing import Dict, Optional, Any
from ..data.data_fetcher import NSEDataFetcher

logger = logging.getLogger(__name__)


class LotSizeManager:
    """
    Manages lot size information for NSE F&O stocks and indices.
    """
    
    def __init__(self):
        """Initialize the lot size manager."""
        self.data_fetcher = NSEDataFetcher()
        
        # Historical lot size changes for major F&O stocks
        # Format: {'SYMBOL': [{'date': 'YYYY-MM-DD', 'old_size': int, 'new_size': int}]}
        self.historical_lot_changes = {
            'ITC': [
                {'date': '2023-07-17', 'old_size': 3200, 'new_size': 1600}
            ],
            'BAJFINANCE': [
                {'date': '2023-03-27', 'old_size': 125, 'new_size': 250}
            ],
            'HDFCBANK': [
                {'date': '2022-07-11', 'old_size': 550, 'new_size': 550}  # No change, but tracking
            ],
            'ICICIBANK': [
                {'date': '2022-08-15', 'old_size': 2750, 'new_size': 1375}
            ],
            'AXISBANK': [
                {'date': '2022-09-26', 'old_size': 1200, 'new_size': 1200}  # No change
            ],
            'SBIN': [
                {'date': '2022-06-20', 'old_size': 3000, 'new_size': 1500}
            ],
            'BHARTIARTL': [
                {'date': '2022-03-28', 'old_size': 3600, 'new_size': 1800}
            ],
            'RELIANCE': [
                {'date': '2021-09-27', 'old_size': 500, 'new_size': 250}
            ],
            'TCS': [
                {'date': '2021-11-22', 'old_size': 600, 'new_size': 300}
            ],
            'INFY': [
                {'date': '2021-09-27', 'old_size': 600, 'new_size': 300}
            ]
        }
        
        # Static lot size data for major indices (as of 2024)
        # These change infrequently
        self.index_lot_sizes = {
            'NIFTY': 50,
            'NIFTY50': 50,
            'BANKNIFTY': 15,
            'FINNIFTY': 40,
            'MIDCPNIFTY': 75,
            'SENSEX': 10,
            'BANKEX': 15
        }
        
        # Common F&O stock lot sizes (these change more frequently)
        # This is a baseline - should be updated from live data when possible
        self.stock_lot_sizes = {
            'RELIANCE': 250,
            'TCS': 300,
            'INFY': 300,
            'HDFCBANK': 550,
            'ICICIBANK': 1375,
            'KOTAKBANK': 400,
            'SBIN': 1500,
            'BHARTIARTL': 1800,
            'ITC': 1600,
            'HINDUNILVR': 300,
            'ASIANPAINT': 150,
            'LT': 225,
            'AXISBANK': 1200,
            'MARUTI': 100,
            'SUNPHARMA': 400,
            'ULTRACEMCO': 150,
            'TITAN': 300,
            'WIPRO': 1200,
            'NESTLEIND': 25,
            'POWERGRID': 2000,
            'NTPC': 4000,
            'COALINDIA': 4000,
            'ONGC': 3500,
            'TATAMOTORS': 2000,
            'TATASTEEL': 800,
            'JSWSTEEL': 1200,
            'HINDALCO': 1750,
            'ADANIPORTS': 1200,
            'BAJFINANCE': 250,
            'BAJAJFINSV': 400,
            'HCLTECH': 300,
            'TECHM': 600,
            'INDUSINDBK': 900,
            'HEROMOTOCO': 250,
            'DRREDDY': 125,
            'CIPLA': 700,
            'APOLLOHOSP': 150,
            'DIVISLAB': 150,
            'BRITANNIA': 200,
            'EICHERMOT': 250,
            'BPCL': 2750,
            'GRASIM': 400,
            'SHREECEM': 25,
            'UPL': 1000,
            'VEDL': 2200
        }
    
    def _get_historical_lot_size(self, symbol: str, target_date: date) -> Optional[int]:
        """
        Get historical lot size for a symbol on a specific date.
        
        Args:
            symbol: Stock symbol
            target_date: Target date for lot size lookup
            
        Returns:
            Historical lot size if found, None otherwise
        """
        symbol = symbol.upper()
        
        if symbol not in self.historical_lot_changes:
            return None
        
        changes = self.historical_lot_changes[symbol]
        
        # Sort changes by date (most recent first)
        sorted_changes = sorted(changes, key=lambda x: datetime.strptime(x['date'], '%Y-%m-%d'), reverse=True)
        
        for change in sorted_changes:
            change_date = datetime.strptime(change['date'], '%Y-%m-%d').date()
            
            if target_date >= change_date:
                # Target date is on or after this change, use new_size
                logger.info(f"Found historical lot size for {symbol} on {target_date}: {change['new_size']} (changed on {change['date']})")
                return change['new_size']
        
        # Target date is before all recorded changes, use the oldest old_size
        oldest_change = sorted_changes[-1]  # Last in sorted list (oldest)
        logger.info(f"Using pre-change lot size for {symbol} on {target_date}: {oldest_change['old_size']} (before {oldest_change['date']})")
        return oldest_change['old_size']
    
    def get_lot_size(self, symbol: str, target_date: Optional[date] = None) -> Optional[int]:
        """
        Get lot size for a symbol on a specific date.
        
        Args:
            symbol: Stock/Index symbol (e.g., 'RELIANCE', 'NIFTY')
            target_date: Date to get lot size for (default: today)
            
        Returns:
            Lot size as integer, None if not found
        """
        if target_date is None:
            target_date = date.today()
        
        symbol = symbol.upper()
        
        try:
            # Check if it's an index
            if symbol in self.index_lot_sizes:
                logger.info(f"Found index lot size for {symbol}")
                return self.index_lot_sizes[symbol]
            
            # First check for historical lot size changes
            historical_lot_size = self._get_historical_lot_size(symbol, target_date)
            if historical_lot_size is not None:
                return historical_lot_size
            
            # Check if it's a stock in our static data (current lot sizes)
            if symbol in self.stock_lot_sizes:
                logger.info(f"Found stock lot size for {symbol} from static data")
                return self.stock_lot_sizes[symbol]
            
            # Try to get from derivatives data (this would require more complex implementation)
            # For now, we'll use estimation based on stock price
            lot_size = self._estimate_lot_size(symbol, target_date)
            if lot_size:
                logger.warning(f"Estimated lot size for {symbol}: {lot_size}")
                return lot_size
            
            logger.error(f"Could not find lot size for {symbol}")
            return None
            
        except Exception as e:
            logger.error(f"Error getting lot size for {symbol}: {e}")
            return None
    
    def _estimate_lot_size(self, symbol: str, target_date: date) -> Optional[int]:
        """
        Estimate lot size based on stock price and NSE patterns.
        
        Args:
            symbol: Stock symbol
            target_date: Date for price lookup
            
        Returns:
            Estimated lot size
        """
        try:
            # Get stock price for the date
            if target_date >= date.today():
                price = self.data_fetcher.get_current_price(symbol)
            else:
                # For historical dates, this would need historical price lookup
                price = self.data_fetcher.get_current_price(symbol)
            
            if price is None:
                return None
            
            # NSE lot size estimation logic
            # Higher priced stocks typically have smaller lot sizes
            if price >= 5000:
                estimated_lot = 50
            elif price >= 3000:
                estimated_lot = 100
            elif price >= 2000:
                estimated_lot = 150
            elif price >= 1000:
                estimated_lot = 250
            elif price >= 500:
                estimated_lot = 500
            elif price >= 200:
                estimated_lot = 1000
            elif price >= 100:
                estimated_lot = 2000
            else:
                estimated_lot = 4000
            
            # Try to make it a round number
            if estimated_lot <= 100:
                estimated_lot = round(estimated_lot / 25) * 25
            elif estimated_lot <= 500:
                estimated_lot = round(estimated_lot / 50) * 50
            else:
                estimated_lot = round(estimated_lot / 100) * 100
            
            return estimated_lot
            
        except Exception as e:
            logger.error(f"Error estimating lot size for {symbol}: {e}")
            return None
    
    def get_lot_value(self, symbol: str, target_date: Optional[date] = None) -> Optional[float]:
        """
        Get total lot value (lot_size × current_price).
        
        Args:
            symbol: Stock/Index symbol
            target_date: Date for calculation
            
        Returns:
            Total lot value in rupees
        """
        try:
            lot_size = self.get_lot_size(symbol, target_date)
            if lot_size is None:
                return None
            
            if target_date and target_date >= date.today():
                price = self.data_fetcher.get_current_price(symbol)
            else:
                price = self.data_fetcher.get_current_price(symbol)
            
            if price is None:
                return None
            
            return lot_size * price
            
        except Exception as e:
            logger.error(f"Error calculating lot value for {symbol}: {e}")
            return None
    
    def get_all_lot_sizes(self) -> Dict[str, int]:
        """
        Get all known lot sizes.
        
        Returns:
            Dictionary of symbol -> lot_size
        """
        all_lots = {}
        all_lots.update(self.index_lot_sizes)
        all_lots.update(self.stock_lot_sizes)
        return all_lots
    
    def is_fo_symbol(self, symbol: str) -> bool:
        """
        Check if a symbol is available in F&O segment.
        
        Args:
            symbol: Stock/Index symbol
            
        Returns:
            True if symbol is in F&O, False otherwise
        """
        symbol = symbol.upper()
        return (symbol in self.index_lot_sizes or 
                symbol in self.stock_lot_sizes or
                self.data_fetcher.validate_symbol(symbol))
    
    def update_lot_size(self, symbol: str, lot_size: int) -> None:
        """
        Update lot size for a symbol (for manual corrections).
        
        Args:
            symbol: Stock/Index symbol
            lot_size: New lot size
        """
        symbol = symbol.upper()
        if symbol in self.index_lot_sizes:
            self.index_lot_sizes[symbol] = lot_size
        else:
            self.stock_lot_sizes[symbol] = lot_size
        
        logger.info(f"Updated lot size for {symbol}: {lot_size}")


def get_lot_size(symbol: str, target_date: Optional[date] = None) -> Optional[int]:
    """
    Convenience function to get lot size for a symbol.
    
    Args:
        symbol: Stock/Index symbol
        target_date: Date to get lot size for
        
    Returns:
        Lot size as integer
    """
    manager = LotSizeManager()
    return manager.get_lot_size(symbol, target_date)


def get_lot_value(symbol: str, target_date: Optional[date] = None) -> Optional[float]:
    """
    Convenience function to get total lot value.
    
    Args:
        symbol: Stock/Index symbol
        target_date: Date for calculation
        
    Returns:
        Total lot value in rupees
    """
    manager = LotSizeManager()
    return manager.get_lot_value(symbol, target_date)


if __name__ == "__main__":
    # Example usage
    manager = LotSizeManager()
    
    # Test lot sizes
    symbols = ['NIFTY', 'RELIANCE', 'TCS', 'INFY']
    
    for symbol in symbols:
        lot_size = manager.get_lot_size(symbol)
        lot_value = manager.get_lot_value(symbol)
        
        print(f"{symbol}:")
        print(f"  Lot Size: {lot_size}")
        print(f"  Lot Value: ₹{lot_value:,.2f}" if lot_value else "  Lot Value: N/A")
        print(f"  F&O Available: {manager.is_fo_symbol(symbol)}")
        print()