"""
Caching Decorators for NSE Data Fetching

Provides transparent caching decorators for data fetching methods
to improve performance without changing the original API.
"""

import functools
import pandas as pd
from datetime import datetime, date
from typing import Optional, Callable, Any
import logging

logger = logging.getLogger(__name__)

# Global cache manager instance (initialized when first used)
_cache_manager = None
_lot_size_cache_manager = None


def get_cache_manager():
    """Get or create global cache manager instance."""
    global _cache_manager
    if _cache_manager is None:
        from .manager import IncrementalCacheManager
        _cache_manager = IncrementalCacheManager()
    return _cache_manager


def get_lot_size_cache_manager():
    """Get or create global lot size cache manager instance."""
    global _lot_size_cache_manager
    if _lot_size_cache_manager is None:
        from .lot_size_cache import LotSizeCacheManager
        _lot_size_cache_manager = LotSizeCacheManager()
    return _lot_size_cache_manager


def cache_eod_prices(func: Callable) -> Callable:
    """
    Decorator to cache end-of-day price lookups with intelligent caching.
    
    Wraps functions that return stock prices for specific dates.
    Function should have signature: func(symbol: str, target_date: date) -> float
    """
    @functools.wraps(func)
    def wrapper(self, symbol: str, target_date: date, *args, **kwargs) -> Optional[float]:
        try:
            cache = get_cache_manager()
            
            # Convert date to proper date object if needed
            if isinstance(target_date, str):
                target_date = datetime.strptime(target_date, '%Y-%m-%d').date()
            
            # Try to get from cache first
            cached_data = cache.storage.load_data(symbol, target_date, target_date)
            if cached_data is not None and not cached_data.empty:
                logger.debug(f"Cache hit for EOD price: {symbol} on {target_date}")
                return float(cached_data.iloc[0]['CLOSE'])
            
            # Cache miss - call original function
            logger.debug(f"Cache miss for EOD price: {symbol} on {target_date}, calling API")
            result = func(self, symbol, target_date, *args, **kwargs)
            
            # If we got a result, try to cache it by calling the historical data method
            # This will leverage the existing caching infrastructure
            if result is not None:
                try:
                    # Try to get/cache a small range around this date to improve future hits
                    from datetime import timedelta
                    start_range = target_date - timedelta(days=2)
                    end_range = target_date + timedelta(days=2)
                    
                    # Use the historical data method which will cache the data
                    self.get_historical_data(symbol, start_range, end_range)
                except Exception as cache_error:
                    logger.debug(f"Could not pre-cache range around {target_date}: {cache_error}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error in cache_eod_prices decorator: {e}")
            # Fall back to original function
            return func(self, symbol, target_date, *args, **kwargs)
    
    return wrapper


def cache_historical_data(func: Callable) -> Callable:
    """
    Decorator to cache historical data fetching with intelligent gap-filling.
    
    Wraps functions that return historical DataFrames.
    Function should have signature: func(symbol: str, from_date: date, to_date: date, ...) -> pd.DataFrame
    """
    @functools.wraps(func)
    def wrapper(self, symbol: str, from_date: date, to_date: date, *args, **kwargs) -> Optional[pd.DataFrame]:
        try:
            cache = get_cache_manager()
            
            # Convert dates to proper date objects if needed
            if isinstance(from_date, str):
                from_date = datetime.strptime(from_date, '%Y-%m-%d').date()
            if isinstance(to_date, str):
                to_date = datetime.strptime(to_date, '%Y-%m-%d').date()
            
            # First, try to get any existing cached data for the range
            cached_data = cache.storage.load_data(symbol, from_date, to_date)
            
            # Find gaps that need to be filled
            gaps_to_fill = cache.storage.find_gaps(symbol, from_date, to_date)
            
            if not gaps_to_fill:
                # No gaps - return cached data
                if cached_data is not None and not cached_data.empty:
                    logger.debug(f"Complete cache hit for {symbol} from {from_date} to {to_date}")
                    return cached_data
                else:
                    # No cached data at all, treat as single gap
                    gaps_to_fill = [(from_date, to_date)]
            
            # Fetch missing data for each gap
            all_dataframes = []
            
            # Add existing cached data if available
            if cached_data is not None and not cached_data.empty:
                all_dataframes.append(cached_data)
                logger.debug(f"Using {len(cached_data)} cached records for {symbol}")
            
            # Fetch and cache missing gaps
            for gap_start, gap_end in gaps_to_fill:
                logger.debug(f"Fetching gap for {symbol}: {gap_start} to {gap_end}")
                
                # Call original function for this gap
                gap_data = func(self, symbol, gap_start, gap_end, *args, **kwargs)
                
                if gap_data is not None and not gap_data.empty:
                    # Store the gap data in cache
                    try:
                        cache.storage.store_data(symbol, gap_data, gap_start, gap_end)
                        all_dataframes.append(gap_data)
                        logger.debug(f"Cached {len(gap_data)} new records for {symbol} gap {gap_start} to {gap_end}")
                    except Exception as cache_error:
                        logger.warning(f"Failed to cache gap data for {symbol}: {cache_error}")
                        # Still add to result even if caching failed
                        all_dataframes.append(gap_data)
                else:
                    logger.warning(f"No data available for {symbol} gap {gap_start} to {gap_end}")
            
            # Combine all data and return
            if all_dataframes:
                result = pd.concat(all_dataframes, ignore_index=True)
                # Remove duplicates and sort by date
                if 'DATE' in result.columns:
                    result = result.drop_duplicates(subset=['DATE']).sort_values('DATE')
                return result
            else:
                logger.warning(f"No data available for {symbol} from {from_date} to {to_date}")
                return None
            
        except Exception as e:
            logger.error(f"Error in cache_historical_data decorator: {e}")
            # Fall back to original function for entire range
            return func(self, symbol, from_date, to_date, *args, **kwargs)
    
    return wrapper


def cache_if_enabled(cache_key_func: Optional[Callable] = None, ttl_seconds: int = 3600):
    """
    Generic caching decorator with configurable cache key generation and TTL.
    
    Args:
        cache_key_func: Function to generate cache key from arguments
        ttl_seconds: Time-to-live in seconds (default: 1 hour)
    """
    def decorator(func: Callable) -> Callable:
        @functools.wraps(func)
        def wrapper(*args, **kwargs) -> Any:
            try:
                # Generate cache key
                if cache_key_func:
                    cache_key = cache_key_func(*args, **kwargs)
                else:
                    # Default cache key generation
                    cache_key = f"{func.__name__}_{hash(str(args) + str(sorted(kwargs.items())))}"
                
                # For now, just call the original function
                # TODO: Implement generic in-memory caching for non-time-series data
                return func(*args, **kwargs)
                
            except Exception as e:
                logger.error(f"Error in cache_if_enabled decorator: {e}")
                return func(*args, **kwargs)
        
        return wrapper
    return decorator


def clear_function_cache(symbol: Optional[str] = None):
    """
    Clear cached data for decorators.
    
    Args:
        symbol: Specific symbol to clear (clears all if None)
    """
    try:
        cache = get_cache_manager()
        cache.clear_cache(symbol)
        logger.info(f"Cleared decorator cache for symbol: {symbol or 'ALL'}")
    except Exception as e:
        logger.error(f"Error clearing decorator cache: {e}")


def get_cache_statistics() -> dict:
    """Get cache statistics for debugging and monitoring."""
    try:
        cache = get_cache_manager()
        return cache.get_cache_stats()
    except Exception as e:
        logger.error(f"Error getting cache statistics: {e}")
        return {}


def cache_lot_sizes(func: Callable) -> Callable:
    """
    Decorator to cache lot size lookups with date-range awareness.
    
    Wraps functions that return lot sizes for symbols.
    Function should have signature: func(symbol: str, target_date: Optional[date]) -> Optional[int]
    """
    @functools.wraps(func)
    def wrapper(self, symbol: str, target_date: Optional[date] = None, *args, **kwargs) -> Optional[int]:
        try:
            lot_cache = get_lot_size_cache_manager()
            
            # Convert date if needed
            if isinstance(target_date, str):
                target_date = datetime.strptime(target_date, '%Y-%m-%d').date()
            elif target_date is None:
                target_date = date.today()
            
            # Try cache first
            cache_result = lot_cache.get_lot_size(symbol, target_date)
            if cache_result.cache_hit:
                logger.debug(f"Cache hit for lot size: {symbol} on {target_date} = {cache_result.lot_size}")
                return cache_result.lot_size
            
            # Cache miss - call original function
            logger.debug(f"Cache miss for lot size: {symbol} on {target_date}, calling original function")
            result = func(self, symbol, target_date, *args, **kwargs)
            
            # Cache the result if we got one
            if result is not None:
                try:
                    # Determine validity period based on source
                    # For static data, make it valid indefinitely
                    # For estimated data, make it valid for shorter period
                    source = "api_discovered"
                    confidence = 0.9
                    valid_to = None  # Indefinite by default
                    
                    # Check if this is an estimated lot size (typically happens when calling _estimate_lot_size)
                    if hasattr(self, '_last_estimation_context') and self._last_estimation_context:
                        from datetime import timedelta
                        source = "estimated"
                        confidence = 0.7
                        valid_to = target_date + timedelta(days=30)  # Shorter validity for estimates
                    
                    # Cache with appropriate validity period
                    lot_cache.cache_lot_size(
                        symbol=symbol,
                        lot_size=result,
                        valid_from=target_date,
                        valid_to=valid_to,
                        source=source,
                        confidence=confidence
                    )
                    
                    logger.debug(f"Cached lot size for {symbol}: {result} (source: {source})")
                    
                except Exception as cache_error:
                    logger.warning(f"Failed to cache lot size for {symbol}: {cache_error}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error in cache_lot_sizes decorator: {e}")
            # Fall back to original function
            return func(self, symbol, target_date, *args, **kwargs)
    
    return wrapper


def cache_lot_size_estimations(func: Callable) -> Callable:
    """
    Decorator specifically for lot size estimation functions that call APIs.
    
    Wraps functions that estimate lot sizes based on price.
    Function should have signature: func(symbol: str, target_date: date) -> Optional[int]
    """
    @functools.wraps(func)
    def wrapper(self, symbol: str, target_date: date, *args, **kwargs) -> Optional[int]:
        try:
            lot_cache = get_lot_size_cache_manager()
            
            # Set estimation context flag
            self._last_estimation_context = True
            
            try:
                # Check if we have a cached estimation
                cache_result = lot_cache.get_lot_size(symbol, target_date)
                if cache_result.cache_hit and cache_result.source.endswith('estimated'):
                    logger.debug(f"Cache hit for estimated lot size: {symbol} = {cache_result.lot_size}")
                    return cache_result.lot_size
                
                # Cache miss - call original estimation function
                logger.debug(f"Estimating lot size for {symbol} on {target_date}")
                result = func(self, symbol, target_date, *args, **kwargs)
                
                # Cache the estimation with shorter validity
                if result is not None:
                    from datetime import timedelta
                    lot_cache.cache_lot_size(
                        symbol=symbol,
                        lot_size=result,
                        valid_from=target_date,
                        valid_to=target_date + timedelta(days=30),  # 30-day validity for estimates
                        source="estimated",
                        confidence=0.6  # Lower confidence for estimates
                    )
                    
                    logger.debug(f"Cached estimated lot size for {symbol}: {result}")
                
                return result
                
            finally:
                # Clear estimation context
                self._last_estimation_context = False
            
        except Exception as e:
            logger.error(f"Error in cache_lot_size_estimations decorator: {e}")
            return func(self, symbol, target_date, *args, **kwargs)
    
    return wrapper


def warm_lot_size_cache(symbols: list, date_range: Optional[tuple] = None) -> dict:
    """
    Warm up the lot size cache for specified symbols.
    
    Args:
        symbols: List of symbols to warm up
        date_range: Optional (start_date, end_date) tuple for historical warming
        
    Returns:
        Dictionary with warming results
    """
    try:
        from datetime import timedelta
        
        lot_cache = get_lot_size_cache_manager()
        
        if date_range is None:
            # Default to warming current date
            dates_to_warm = [date.today()]
        else:
            start_date, end_date = date_range
            dates_to_warm = []
            current_date = start_date
            while current_date <= end_date:
                dates_to_warm.append(current_date)
                current_date += timedelta(days=30)  # Sample every 30 days
        
        results = {
            'symbols_warmed': 0,
            'cache_hits': 0,
            'cache_misses': 0,
            'errors': 0
        }
        
        # Try to get lot sizes for all symbols and dates
        for symbol in symbols:
            try:
                for target_date in dates_to_warm:
                    cache_result = lot_cache.get_lot_size(symbol, target_date)
                    if cache_result.cache_hit:
                        results['cache_hits'] += 1
                    else:
                        results['cache_misses'] += 1
                
                results['symbols_warmed'] += 1
                
            except Exception as e:
                logger.error(f"Error warming cache for {symbol}: {e}")
                results['errors'] += 1
        
        logger.info(f"Cache warming completed: {results}")
        return results
        
    except Exception as e:
        logger.error(f"Error in warm_lot_size_cache: {e}")
        return {'error': str(e)}