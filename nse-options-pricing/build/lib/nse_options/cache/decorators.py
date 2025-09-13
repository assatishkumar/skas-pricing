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


def get_cache_manager():
    """Get or create global cache manager instance."""
    global _cache_manager
    if _cache_manager is None:
        from .manager import IncrementalCacheManager
        _cache_manager = IncrementalCacheManager()
    return _cache_manager


def cache_eod_prices(func: Callable) -> Callable:
    """
    Decorator to cache end-of-day price lookups.
    
    Wraps functions that return stock prices for specific dates.
    Function should have signature: func(symbol: str, target_date: date) -> float
    """
    @functools.wraps(func)
    def wrapper(self, symbol: str, target_date: date, *args, **kwargs) -> Optional[float]:
        try:
            cache = get_cache_manager()
            
            # Convert date to string format
            date_str = target_date.strftime('%Y-%m-%d') if isinstance(target_date, date) else target_date
            
            # Try to get from cache first
            cached_price = cache.get_eod_price(symbol, date_str)
            if cached_price is not None:
                logger.debug(f"Cache hit for EOD price: {symbol} on {date_str}")
                return cached_price
            
            # Cache miss - call original function
            logger.debug(f"Cache miss for EOD price: {symbol} on {date_str}, calling API")
            result = func(self, symbol, target_date, *args, **kwargs)
            
            # Note: The cache.get_eod_price() call above should have populated cache
            # if the API call was successful
            
            return result
            
        except Exception as e:
            logger.error(f"Error in cache_eod_prices decorator: {e}")
            # Fall back to original function
            return func(self, symbol, target_date, *args, **kwargs)
    
    return wrapper


def cache_historical_data(func: Callable) -> Callable:
    """
    Decorator to cache historical data fetching.
    
    Wraps functions that return historical DataFrames.
    Function should have signature: func(symbol: str, from_date: date, to_date: date, ...) -> pd.DataFrame
    """
    @functools.wraps(func)
    def wrapper(self, symbol: str, from_date: date, to_date: date, *args, **kwargs) -> Optional[pd.DataFrame]:
        try:
            cache = get_cache_manager()
            
            # Convert dates to string format
            start_str = from_date.strftime('%Y-%m-%d') if isinstance(from_date, date) else from_date
            end_str = to_date.strftime('%Y-%m-%d') if isinstance(to_date, date) else to_date
            
            # Try to get from cache first
            cached_data = cache.get_cached_data(symbol, start_str, end_str)
            if cached_data is not None and not cached_data.empty:
                logger.debug(f"Cache hit for historical data: {symbol} from {start_str} to {end_str}")
                return cached_data
            
            # Cache miss - call original function and cache the result
            logger.debug(f"Cache miss for historical data: {symbol} from {start_str} to {end_str}")
            
            # Call the original function to get fresh data
            result = func(self, symbol, from_date, to_date, *args, **kwargs)
            
            # If we got data, store it in cache
            if result is not None and not result.empty:
                try:
                    cache.storage.store_data(symbol, result, from_date, to_date)
                    logger.info(f"Cached {len(result)} records for {symbol}")
                except Exception as cache_error:
                    logger.warning(f"Failed to cache data for {symbol}: {cache_error}")
            
            return result
            
        except Exception as e:
            logger.error(f"Error in cache_historical_data decorator: {e}")
            # Fall back to original function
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