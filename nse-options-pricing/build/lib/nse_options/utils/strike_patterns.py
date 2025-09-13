"""
Strike Pattern Generation Module

This module generates appropriate strike prices for NSE options based on
current market price, symbol type, and NSE trading patterns.
"""

import math
import logging
from typing import List, Optional, Dict, Tuple
from datetime import date
from ..data.data_fetcher import NSEDataFetcher

logger = logging.getLogger(__name__)


class StrikePatternGenerator:
    """
    Generates appropriate strike prices for options trading.
    """
    
    def __init__(self):
        """Initialize the strike pattern generator."""
        self.data_fetcher = NSEDataFetcher()
        
        # NSE strike patterns for major indices
        self.index_patterns = {
            'NIFTY': {
                'interval': 50,
                'wide_interval': 100,  # For far strikes
                'min_strikes': 11,     # Minimum strikes to generate
                'max_strikes': 31      # Maximum strikes to generate
            },
            'NIFTY50': {
                'interval': 50,
                'wide_interval': 100,
                'min_strikes': 11,
                'max_strikes': 31
            },
            'BANKNIFTY': {
                'interval': 100,
                'wide_interval': 500,
                'min_strikes': 15,
                'max_strikes': 41
            },
            'FINNIFTY': {
                'interval': 50,
                'wide_interval': 100,
                'min_strikes': 11,
                'max_strikes': 31
            },
            'MIDCPNIFTY': {
                'interval': 25,
                'wide_interval': 50,
                'min_strikes': 11,
                'max_strikes': 31
            },
            'SENSEX': {
                'interval': 100,
                'wide_interval': 500,
                'min_strikes': 11,
                'max_strikes': 31
            },
            'BANKEX': {
                'interval': 100,
                'wide_interval': 500,
                'min_strikes': 11,
                'max_strikes': 31
            }
        }
    
    def get_typical_strikes(self, symbol: str, current_price: Optional[float] = None,
                           range_percent: float = 10, include_itm: bool = True,
                           include_otm: bool = True) -> List[float]:
        """
        Generate typical strike prices for a symbol.
        
        Args:
            symbol: Stock/Index symbol
            current_price: Current market price (if not provided, will fetch)
            range_percent: Percentage range around current price
            include_itm: Include in-the-money strikes
            include_otm: Include out-of-the-money strikes
            
        Returns:
            List of strike prices sorted in ascending order
        """
        try:
            symbol = symbol.upper()
            
            # Get current price if not provided
            if current_price is None:
                current_price = self.data_fetcher.get_current_price(symbol)
                if current_price is None:
                    logger.error(f"Could not fetch current price for {symbol}")
                    return []
            
            # Determine if it's an index or stock
            if symbol in self.index_patterns:
                return self._generate_index_strikes(symbol, current_price, range_percent,
                                                   include_itm, include_otm)
            else:
                return self._generate_stock_strikes(symbol, current_price, range_percent,
                                                   include_itm, include_otm)
                
        except Exception as e:
            logger.error(f"Error generating strikes for {symbol}: {e}")
            return []
    
    def _generate_index_strikes(self, symbol: str, current_price: float,
                               range_percent: float, include_itm: bool,
                               include_otm: bool) -> List[float]:
        """Generate strikes for index options."""
        pattern = self.index_patterns[symbol]
        interval = pattern['interval']
        wide_interval = pattern['wide_interval']
        min_strikes = pattern['min_strikes']
        max_strikes = pattern['max_strikes']
        
        # Round current price to nearest strike interval
        atm_strike = self._round_to_interval(current_price, interval)
        
        # Calculate range
        price_range = current_price * (range_percent / 100)
        
        strikes = set()
        strikes.add(atm_strike)
        
        # Generate strikes around ATM
        strike_count = 1
        strike_step = 1
        
        while strike_count < max_strikes:
            # Determine interval based on distance from ATM
            current_interval = interval if strike_step <= 5 else wide_interval
            
            if include_otm:
                # OTM calls (higher strikes)
                otm_strike = atm_strike + (strike_step * current_interval)
                if otm_strike <= current_price + price_range:
                    strikes.add(otm_strike)
                    strike_count += 1
            
            if include_itm and strike_count < max_strikes:
                # ITM calls (lower strikes)
                itm_strike = atm_strike - (strike_step * current_interval)
                if itm_strike >= current_price - price_range and itm_strike > 0:
                    strikes.add(itm_strike)
                    strike_count += 1
            
            strike_step += 1
            
            # Break if we're getting too far from the price
            if (atm_strike + (strike_step * current_interval) > current_price + price_range and
                atm_strike - (strike_step * current_interval) < current_price - price_range):
                break
        
        # Ensure minimum strikes
        while len(strikes) < min_strikes:
            max_strike = max(strikes)
            min_strike = min(strikes)
            
            if len(strikes) % 2 == 0:
                strikes.add(max_strike + interval)
            else:
                if min_strike - interval > 0:
                    strikes.add(min_strike - interval)
                else:
                    strikes.add(max_strike + interval)
        
        return sorted(list(strikes))
    
    def _generate_stock_strikes(self, symbol: str, current_price: float,
                               range_percent: float, include_itm: bool,
                               include_otm: bool) -> List[float]:
        """Generate strikes for stock options."""
        # Determine appropriate interval based on stock price
        interval = self._get_stock_interval(current_price)
        
        # Round current price to nearest strike
        atm_strike = self._round_to_interval(current_price, interval)
        
        # Calculate range
        price_range = current_price * (range_percent / 100)
        
        strikes = set()
        strikes.add(atm_strike)
        
        # Generate strikes in both directions
        strike_step = 1
        
        while len(strikes) < 21:  # Reasonable number for stocks
            if include_otm:
                otm_strike = atm_strike + (strike_step * interval)
                if otm_strike <= current_price + price_range:
                    strikes.add(otm_strike)
            
            if include_itm:
                itm_strike = atm_strike - (strike_step * interval)
                if itm_strike >= current_price - price_range and itm_strike > 0:
                    strikes.add(itm_strike)
            
            strike_step += 1
            
            # Break if we're getting too far
            if (atm_strike + (strike_step * interval) > current_price + price_range and
                atm_strike - (strike_step * interval) < current_price - price_range):
                break
        
        return sorted(list(strikes))
    
    def _get_stock_interval(self, price: float) -> float:
        """
        Determine appropriate strike interval for stock based on price.
        
        Args:
            price: Current stock price
            
        Returns:
            Strike interval
        """
        if price >= 5000:
            return 100  # High priced stocks
        elif price >= 2000:
            return 50
        elif price >= 1000:
            return 25
        elif price >= 500:
            return 10
        elif price >= 200:
            return 5
        elif price >= 100:
            return 2.5
        else:
            return 1  # Low priced stocks
    
    def _round_to_interval(self, price: float, interval: float) -> float:
        """Round price to nearest strike interval."""
        return round(price / interval) * interval
    
    def get_atm_strike(self, symbol: str, current_price: Optional[float] = None) -> Optional[float]:
        """
        Get the at-the-money (ATM) strike for a symbol.
        
        Args:
            symbol: Stock/Index symbol
            current_price: Current market price
            
        Returns:
            ATM strike price
        """
        try:
            symbol = symbol.upper()
            
            if current_price is None:
                current_price = self.data_fetcher.get_current_price(symbol)
                if current_price is None:
                    return None
            
            if symbol in self.index_patterns:
                interval = self.index_patterns[symbol]['interval']
            else:
                interval = self._get_stock_interval(current_price)
            
            return self._round_to_interval(current_price, interval)
            
        except Exception as e:
            logger.error(f"Error getting ATM strike for {symbol}: {e}")
            return None
    
    def get_option_chain_strikes(self, symbol: str, expiry_date: Optional[date] = None) -> List[float]:
        """
        Get strikes that would typically be available in the option chain.
        
        Args:
            symbol: Stock/Index symbol
            expiry_date: Option expiry date
            
        Returns:
            List of likely available strikes
        """
        try:
            # Use wider range for option chain
            range_percent = 15 if symbol.upper() in self.index_patterns else 20
            
            strikes = self.get_typical_strikes(
                symbol=symbol,
                range_percent=range_percent,
                include_itm=True,
                include_otm=True
            )
            
            # For indices, add more strikes for popular expiries
            if symbol.upper() in self.index_patterns and len(strikes) < 25:
                extended_strikes = self.get_typical_strikes(
                    symbol=symbol,
                    range_percent=25,
                    include_itm=True,
                    include_otm=True
                )
                strikes = extended_strikes
            
            return strikes
            
        except Exception as e:
            logger.error(f"Error getting option chain strikes for {symbol}: {e}")
            return []
    
    def classify_strike(self, symbol: str, strike: float, 
                       current_price: Optional[float] = None) -> str:
        """
        Classify strike as ITM, ATM, or OTM for calls.
        
        Args:
            symbol: Stock/Index symbol
            strike: Strike price to classify
            current_price: Current market price
            
        Returns:
            'ITM', 'ATM', or 'OTM'
        """
        try:
            if current_price is None:
                current_price = self.data_fetcher.get_current_price(symbol)
                if current_price is None:
                    return 'UNKNOWN'
            
            atm_strike = self.get_atm_strike(symbol, current_price)
            if atm_strike is None:
                return 'UNKNOWN'
            
            if abs(strike - atm_strike) < 0.01:  # Floating point comparison
                return 'ATM'
            elif strike < current_price:
                return 'ITM'
            else:
                return 'OTM'
                
        except Exception as e:
            logger.error(f"Error classifying strike: {e}")
            return 'UNKNOWN'


def get_typical_strikes(symbol: str, current_price: Optional[float] = None,
                       range_percent: float = 10) -> List[float]:
    """
    Convenience function to get typical strikes for a symbol.
    
    Args:
        symbol: Stock/Index symbol
        current_price: Current market price
        range_percent: Percentage range around current price
        
    Returns:
        List of strike prices
    """
    generator = StrikePatternGenerator()
    return generator.get_typical_strikes(symbol, current_price, range_percent)


def get_atm_strike(symbol: str, current_price: Optional[float] = None) -> Optional[float]:
    """
    Convenience function to get ATM strike for a symbol.
    
    Args:
        symbol: Stock/Index symbol
        current_price: Current market price
        
    Returns:
        ATM strike price
    """
    generator = StrikePatternGenerator()
    return generator.get_atm_strike(symbol, current_price)


if __name__ == "__main__":
    # Example usage
    generator = StrikePatternGenerator()
    
    # Test different symbols
    test_symbols = ['NIFTY', 'BANKNIFTY', 'RELIANCE', 'TCS']
    
    for symbol in test_symbols:
        print(f"\n{symbol} Strike Analysis:")
        print("-" * 40)
        
        try:
            current_price = generator.data_fetcher.get_current_price(symbol)
            if current_price:
                print(f"Current Price: ₹{current_price:.2f}")
                
                atm_strike = generator.get_atm_strike(symbol, current_price)
                print(f"ATM Strike: ₹{atm_strike:.2f}")
                
                strikes = generator.get_typical_strikes(symbol, current_price, 10)
                print(f"Typical Strikes (±10%): {strikes}")
                
                # Show classification
                sample_strikes = strikes[::3]  # Every 3rd strike
                for strike in sample_strikes[:5]:
                    classification = generator.classify_strike(symbol, strike, current_price)
                    print(f"  ₹{strike:.2f} - {classification}")
            else:
                print("Could not fetch current price")
                
        except Exception as e:
            print(f"Error: {e}")