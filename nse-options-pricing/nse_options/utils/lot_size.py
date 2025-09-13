"""
Lot Size Lookup Module

This module provides functionality to get lot sizes for NSE F&O stocks and indices
for specific dates. Lot sizes change over time, so historical lookup is important.
"""

import pandas as pd
import logging
from datetime import datetime, date
from typing import Dict, Optional, Any, List
from ..data.data_fetcher import NSEDataFetcher
from ..cache.decorators import cache_lot_sizes, cache_lot_size_estimations

logger = logging.getLogger(__name__)


class LotSizeManager:
    """
    Manages lot size information for NSE F&O stocks and indices.
    """
    
    def __init__(self):
        """Initialize the lot size manager."""
        self.data_fetcher = NSEDataFetcher()
        
        # Initialize lot size cache
        try:
            from ..cache.lot_size_cache import LotSizeCacheManager
            self.lot_cache = LotSizeCacheManager()
            self._cache_enabled = True
            logger.debug("Lot size cache initialized successfully")
        except Exception as e:
            logger.warning(f"Could not initialize lot size cache: {e}")
            self.lot_cache = None
            self._cache_enabled = False
        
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
        
        # Populate static lot sizes in cache after all data is defined
        self._populate_static_cache()
    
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
                logger.debug(f"Found historical lot size for {symbol} on {target_date}: {change['new_size']} (changed on {change['date']})")
                return change['new_size']
        
        # Target date is before all recorded changes, use the oldest old_size
        oldest_change = sorted_changes[-1]  # Last in sorted list (oldest)
        logger.debug(f"Using pre-change lot size for {symbol} on {target_date}: {oldest_change['old_size']} (before {oldest_change['date']})")
        return oldest_change['old_size']
    
    def _is_cache_populated(self) -> bool:
        """Check if cache already has static data populated."""
        if not self._cache_enabled:
            return False
        
        try:
            # Check if we have any static entries in cache
            cached_symbols = self.lot_cache.get_cached_symbols()
            
            # Check for both index and stock symbols from our static data
            expected_index_symbols = set(self.index_lot_sizes.keys())
            expected_stock_symbols = set(self.stock_lot_sizes.keys())
            
            # If we have a reasonable number of expected symbols already cached,
            # consider the cache populated
            cached_indices = cached_symbols & expected_index_symbols
            cached_stocks = cached_symbols & expected_stock_symbols
            
            # Cache is considered populated if we have most of our static data
            indices_populated = len(cached_indices) >= len(expected_index_symbols) * 0.8
            stocks_populated = len(cached_stocks) >= len(expected_stock_symbols) * 0.8
            
            is_populated = indices_populated and stocks_populated
            
            if is_populated:
                logger.debug(f"Cache already populated: {len(cached_symbols)} symbols cached")
            else:
                logger.debug(f"Cache needs population: {len(cached_symbols)} symbols cached, "
                           f"indices: {len(cached_indices)}/{len(expected_index_symbols)}, "
                           f"stocks: {len(cached_stocks)}/{len(expected_stock_symbols)}")
            
            return is_populated
            
        except Exception as e:
            logger.warning(f"Error checking cache population status: {e}")
            return False
    
    def _populate_static_cache(self) -> None:
        """Populate cache with static lot size data using proper non-overlapping date ranges."""
        if not self._cache_enabled:
            return
        
        # Skip population if cache is already populated
        if self._is_cache_populated():
            logger.debug("Static cache already populated, skipping repopulation")
            return
        
        try:
            from datetime import date, timedelta
            
            batch_data = []
            base_date = date(2020, 1, 1)  # Base date for static data
            
            # 1. Add index lot sizes (these are stable and don't change)
            for symbol, lot_size in self.index_lot_sizes.items():
                batch_data.append({
                    'symbol': symbol,
                    'lot_size': lot_size,
                    'valid_from': base_date,
                    'valid_to': None,  # Indefinite for indices
                    'source': 'static_index',
                    'confidence': 1.0
                })
            
            # 2. Build proper timeline for stocks
            symbols_with_changes = set(self.historical_lot_changes.keys())
            
            # For symbols WITH historical changes - build timeline from historical data only
            for symbol, changes in self.historical_lot_changes.items():
                timeline_entries = self._build_symbol_timeline(symbol, changes, base_date)
                batch_data.extend(timeline_entries)
            
            # For symbols WITHOUT historical changes - use current static data
            for symbol, lot_size in self.stock_lot_sizes.items():
                if symbol not in symbols_with_changes:
                    # Use static data with validity from 2024 (our assumed current data range)
                    batch_data.append({
                        'symbol': symbol,
                        'lot_size': lot_size,
                        'valid_from': date(2024, 1, 1),  # Assumed validity start
                        'valid_to': None,  # Ongoing until we detect a change
                        'source': 'static_stock',
                        'confidence': 1.0
                    })
            
            # Batch insert to cache
            cached_count = self.lot_cache.cache_multiple_lot_sizes(batch_data)
            logger.info(f"Populated lot size cache with {cached_count} static entries")
            
        except Exception as e:
            logger.error(f"Error populating static cache: {e}")
    
    def _build_symbol_timeline(self, symbol: str, changes: List[Dict], base_date: date) -> List[Dict[str, Any]]:
        """
        Build a proper timeline of lot size changes for a symbol with no overlapping periods.
        
        Args:
            symbol: Symbol name
            changes: List of historical changes
            base_date: Base date to start timeline from
            
        Returns:
            List of cache entries with proper date ranges
        """
        try:
            from datetime import datetime, timedelta
            
            timeline_entries = []
            
            # Sort changes by date to ensure chronological order
            sorted_changes = sorted(changes, key=lambda x: datetime.strptime(x['date'], '%Y-%m-%d').date())
            
            # Build timeline periods
            current_date = base_date
            
            for i, change in enumerate(sorted_changes):
                change_date = datetime.strptime(change['date'], '%Y-%m-%d').date()
                old_size = change['old_size']
                new_size = change['new_size']
                
                # Add period BEFORE the change (old lot size)
                if current_date < change_date:
                    timeline_entries.append({
                        'symbol': symbol,
                        'lot_size': old_size,
                        'valid_from': current_date,
                        'valid_to': change_date - timedelta(days=1),  # Up to day before change
                        'source': 'static_historical',
                        'confidence': 1.0
                    })
                
                # Determine end date for new lot size period
                if i < len(sorted_changes) - 1:
                    # Not the last change - valid until next change
                    next_change_date = datetime.strptime(sorted_changes[i + 1]['date'], '%Y-%m-%d').date()
                    valid_to = next_change_date - timedelta(days=1)
                else:
                    # Last change - valid indefinitely
                    valid_to = None
                
                # Add period AFTER the change (new lot size)
                timeline_entries.append({
                    'symbol': symbol,
                    'lot_size': new_size,
                    'valid_from': change_date,
                    'valid_to': valid_to,
                    'source': 'static_historical',
                    'confidence': 1.0
                })
                
                # Update current_date for next iteration
                if valid_to is not None:
                    current_date = valid_to + timedelta(days=1)
                else:
                    break  # No more periods needed
            
            logger.debug(f"Built timeline for {symbol}: {len(timeline_entries)} non-overlapping periods")
            return timeline_entries
            
        except Exception as e:
            logger.error(f"Error building timeline for {symbol}: {e}")
            return []
    
    def get_lot_size(self, symbol: str, target_date: Optional[date] = None) -> Optional[int]:
        """
        Get lot size for a symbol on a specific date with intelligent caching.
        
        Args:
            symbol: Stock/Index symbol (e.g., 'RELIANCE', 'NIFTY')
            target_date: Date to get lot size for (default: today)
            
        Returns:
            Lot size as integer, None if not found
        """
        if target_date is None:
            target_date = date.today()
        elif isinstance(target_date, str):
            target_date = datetime.strptime(target_date, '%Y-%m-%d').date()
        
        symbol = symbol.upper()
        
        try:
            # 1. CACHE FIRST - Check if we have cached data for this symbol and date
            if self._cache_enabled:
                cache_result = self.lot_cache.get_lot_size(symbol, target_date)
                if cache_result.cache_hit:
                    logger.debug(f"Cache hit for {symbol} on {target_date}: {cache_result.lot_size}")
                    return cache_result.lot_size
                else:
                    logger.debug(f"Cache miss for {symbol} on {target_date}")
            
            # 2. STATIC DATA FALLBACK - Only for known symbols within their valid ranges
            lot_size = self._get_from_static_data(symbol, target_date)
            if lot_size is not None:
                # Cache the static result with appropriate date range
                if self._cache_enabled:
                    self._cache_static_result(symbol, lot_size, target_date)
                return lot_size
            
            # 3. LIVE API FALLBACK - For unknown symbols or gaps in coverage
            logger.debug(f"No static data for {symbol} on {target_date}, trying live API")
            lot_size = self._get_from_live_api(symbol, target_date)
            if lot_size is not None:
                # Cache the live API result with intelligent date range
                if self._cache_enabled:
                    self._cache_live_result(symbol, lot_size, target_date)
                return lot_size
            
            logger.error(f"Could not find lot size for {symbol} on {target_date}")
            return None
            
        except Exception as e:
            logger.error(f"Error getting lot size for {symbol}: {e}")
            return None
    
    def _get_from_static_data(self, symbol: str, target_date: date) -> Optional[int]:
        """Get lot size from static data if available and valid for the date."""
        try:
            # Check if it's an index (indices are stable)
            if symbol in self.index_lot_sizes:
                logger.debug(f"Found index lot size for {symbol}")
                return self.index_lot_sizes[symbol]
            
            # Check for historical lot size changes
            historical_lot_size = self._get_historical_lot_size(symbol, target_date)
            if historical_lot_size is not None:
                logger.debug(f"Found historical lot size for {symbol}")
                return historical_lot_size
            
            # Check if it's a stock in our static data (only for recent dates)
            if symbol in self.stock_lot_sizes:
                # Only use static stock data for dates after 2024-01-01 (our assumed validity range)
                static_data_start = date(2024, 1, 1)
                if target_date >= static_data_start:
                    logger.debug(f"Found stock lot size for {symbol} from static data")
                    return self.stock_lot_sizes[symbol]
                else:
                    logger.debug(f"Target date {target_date} is before static data validity ({static_data_start})")
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting static data for {symbol}: {e}")
            return None
    
    def _get_from_live_api(self, symbol: str, target_date: date) -> Optional[int]:
        """Get lot size from live API - fallback for unknown symbols or date gaps."""
        try:
            # For known F&O symbols, try to get current lot size from NSE
            # This is a simplified implementation - in reality you'd call NSE derivatives API
            logger.info(f"Calling live API for {symbol} lot size (date: {target_date})")
            
            # Try to estimate based on current price (this calls live API)
            lot_size = self._estimate_lot_size_direct(symbol, target_date)
            if lot_size:
                logger.info(f"Live API estimated lot size for {symbol}: {lot_size}")
                return lot_size
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting live API data for {symbol}: {e}")
            return None
    
    def _cache_static_result(self, symbol: str, lot_size: int, target_date: date) -> None:
        """Cache static result with appropriate date range."""
        try:
            if symbol in self.index_lot_sizes:
                # Index lot sizes are stable - cache indefinitely
                self.lot_cache.cache_lot_size(
                    symbol=symbol,
                    lot_size=lot_size,
                    valid_from=date(2020, 1, 1),
                    valid_to=None,
                    source="static_index",
                    confidence=1.0
                )
            elif symbol in self.stock_lot_sizes:
                # Stock lot sizes from static data - cache from 2024 onwards
                self.lot_cache.cache_lot_size(
                    symbol=symbol,
                    lot_size=lot_size,
                    valid_from=date(2024, 1, 1),
                    valid_to=None,  # Until we detect a change
                    source="static_stock",
                    confidence=1.0
                )
            
        except Exception as e:
            logger.warning(f"Failed to cache static result for {symbol}: {e}")
    
    def _cache_live_result(self, symbol: str, lot_size: int, target_date: date) -> None:
        """Cache live API result with intelligent date range."""
        try:
            from datetime import timedelta
            
            # Cache live results with shorter validity period
            valid_from = target_date
            valid_to = target_date + timedelta(days=90)  # 3 months validity for live data
            
            self.lot_cache.cache_lot_size(
                symbol=symbol,
                lot_size=lot_size,
                valid_from=valid_from,
                valid_to=valid_to,
                source="live_api",
                confidence=0.8  # Lower confidence for live estimates
            )
            
        except Exception as e:
            logger.warning(f"Failed to cache live result for {symbol}: {e}")
    
    def _estimate_lot_size_direct(self, symbol: str, target_date: date) -> Optional[int]:
        """Direct lot size estimation without cache decorator."""
        return self._estimate_lot_size(symbol, target_date)
    
    @cache_lot_size_estimations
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
                # For historical dates, use historical EOD price
                price = self.data_fetcher.get_eod_price(symbol, target_date)
            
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
        
        logger.debug(f"Updated lot size for {symbol}: {lot_size}")
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get lot size cache statistics."""
        if not self._cache_enabled:
            return {'cache_enabled': False}
        
        stats = self.lot_cache.get_cache_stats()
        stats['cache_enabled'] = True
        return stats
    
    def clear_cache(self, symbol: Optional[str] = None) -> bool:
        """Clear lot size cache."""
        if not self._cache_enabled:
            return False
        
        return self.lot_cache.invalidate_cache(symbol)
    
    def warm_cache(self, symbols: Optional[list] = None, days_back: int = 30) -> Dict[str, Any]:
        """
        Warm up the cache with commonly used symbols.
        
        Args:
            symbols: List of symbols to warm (uses common F&O symbols if None)
            days_back: Number of days back to warm
            
        Returns:
            Dictionary with warming results
        """
        if not self._cache_enabled:
            return {'cache_enabled': False}
        
        if symbols is None:
            # Use most common F&O symbols
            symbols = list(self.index_lot_sizes.keys()) + list(self.stock_lot_sizes.keys())[:20]
        
        from datetime import date, timedelta
        end_date = date.today()
        start_date = end_date - timedelta(days=days_back)
        
        results = {'symbols_processed': 0, 'cache_hits': 0, 'cache_misses': 0}
        
        for symbol in symbols:
            try:
                # Sample dates within the range
                current_date = start_date
                while current_date <= end_date:
                    lot_size = self.get_lot_size(symbol, current_date)
                    if lot_size:
                        results['cache_hits'] += 1
                    else:
                        results['cache_misses'] += 1
                    current_date += timedelta(days=7)  # Sample weekly
                
                results['symbols_processed'] += 1
                
            except Exception as e:
                logger.warning(f"Error warming cache for {symbol}: {e}")
        
        return results
    
    def batch_get_lot_sizes(self, symbols: list, target_date: Optional[date] = None) -> Dict[str, Optional[int]]:
        """
        Get lot sizes for multiple symbols efficiently.
        
        Args:
            symbols: List of symbols
            target_date: Target date (default: today)
            
        Returns:
            Dictionary mapping symbols to lot sizes
        """
        results = {}
        
        for symbol in symbols:
            try:
                results[symbol] = self.get_lot_size(symbol, target_date)
            except Exception as e:
                logger.error(f"Error getting lot size for {symbol}: {e}")
                results[symbol] = None
        
        return results
    
    def inspect_symbol_cache(self, symbol: str) -> Dict[str, Any]:
        """
        Inspect cached lot size data for a specific symbol.
        
        Args:
            symbol: Symbol to inspect
            
        Returns:
            Dictionary with detailed cache information
        """
        if not self._cache_enabled:
            return {'cache_enabled': False}
        
        try:
            cache_details = self.lot_cache.get_symbol_cache_details(symbol)
            
            if not cache_details:
                return {
                    'cache_enabled': True,
                    'symbol': symbol,
                    'cached': False,
                    'message': f'No cached data found for {symbol}'
                }
            
            # Calculate coverage summary
            total_days = sum(entry['days_coverage'] for entry in cache_details)
            sources = list(set(entry['source'] for entry in cache_details))
            confidence_levels = [entry['confidence'] for entry in cache_details]
            
            return {
                'cache_enabled': True,
                'symbol': symbol,
                'cached': True,
                'total_entries': len(cache_details),
                'total_days_coverage': total_days,
                'sources': sources,
                'avg_confidence': sum(confidence_levels) / len(confidence_levels),
                'min_confidence': min(confidence_levels),
                'max_confidence': max(confidence_levels),
                'entries': cache_details
            }
            
        except Exception as e:
            logger.error(f"Error inspecting cache for {symbol}: {e}")
            return {
                'cache_enabled': True,
                'symbol': symbol,
                'error': str(e)
            }
    
    def check_coverage_gaps(self, symbol: str, start_date: date, end_date: date) -> Dict[str, Any]:
        """
        Check for coverage gaps in cached lot size data for a date range.
        
        Args:
            symbol: Symbol to check
            start_date: Start of date range
            end_date: End of date range
            
        Returns:
            Dictionary with gap analysis
        """
        if not self._cache_enabled:
            return {'cache_enabled': False}
        
        try:
            gaps = self.lot_cache.get_coverage_gaps(symbol, start_date, end_date)
            
            total_days = (end_date - start_date).days + 1
            gap_days = sum((gap_end - gap_start).days + 1 for gap_start, gap_end in gaps)
            coverage_ratio = (total_days - gap_days) / total_days
            
            return {
                'cache_enabled': True,
                'symbol': symbol,
                'date_range': f"{start_date} to {end_date}",
                'total_days': total_days,
                'gap_days': gap_days,
                'coverage_ratio': coverage_ratio,
                'coverage_percentage': coverage_ratio * 100,
                'has_gaps': len(gaps) > 0,
                'gaps': [{'start': gap[0], 'end': gap[1], 'days': (gap[1] - gap[0]).days + 1} for gap in gaps]
            }
            
        except Exception as e:
            logger.error(f"Error checking coverage gaps for {symbol}: {e}")
            return {
                'cache_enabled': True,
                'symbol': symbol,
                'error': str(e)
            }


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