"""
Incremental Cache Manager for NSE Options

Provides intelligent caching with gap detection and incremental updates
for stock price data to minimize API calls and improve performance.
"""

import pandas as pd
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Tuple, Any
import logging
import uuid

from .storage import ParquetStorageManager

logger = logging.getLogger(__name__)


class CacheResult:
    """Result of a caching operation."""
    
    def __init__(self, symbol: str, total_range: Tuple[date, date], 
                 gaps_filled: List[Tuple[date, date]], records_added: int,
                 cache_hit_ratio: float):
        self.symbol = symbol
        self.total_range = total_range
        self.gaps_filled = gaps_filled
        self.records_added = records_added
        self.cache_hit_ratio = cache_hit_ratio
        
    def __str__(self) -> str:
        return (f"CacheResult(symbol={self.symbol}, "
                f"range={self.total_range[0]} to {self.total_range[1]}, "
                f"gaps_filled={len(self.gaps_filled)}, "
                f"records_added={self.records_added}, "
                f"cache_hit_ratio={self.cache_hit_ratio:.1%})")


class IncrementalCacheManager:
    """
    Manages incremental caching of stock price data with intelligent gap detection.
    """
    
    def __init__(self, cache_dir: Optional[str] = None):
        """
        Initialize incremental cache manager.
        
        Args:
            cache_dir: Cache directory path (default: ~/.nse_options_cache)
        """
        self.storage = ParquetStorageManager(cache_dir)
        self._data_fetcher = None
    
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
    
    def _get_historical_data_unified(self, symbol: str, from_date: date, to_date: date):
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
    
    @property
    def data_fetcher(self):
        """Lazy-load NSEDataFetcher to avoid circular imports."""
        if self._data_fetcher is None:
            from ..data.data_fetcher import NSEDataFetcher
            self._data_fetcher = NSEDataFetcher()
        return self._data_fetcher
        
    def cache_symbol_range(self, symbol: str, start_date: str, end_date: str,
                          strategy: str = "auto") -> CacheResult:
        """
        Cache data for symbol and date range with smart incremental updates.
        
        Args:
            symbol: Stock symbol (e.g., 'RELIANCE', 'TCS')
            start_date: Start date in 'YYYY-MM-DD' format
            end_date: End date in 'YYYY-MM-DD' format
            strategy: Caching strategy ('auto', 'extend', 'overwrite', 'skip_existing')
            
        Returns:
            CacheResult with operation details
        """
        try:
            # Parse dates
            start_dt = datetime.strptime(start_date, '%Y-%m-%d').date()
            end_dt = datetime.strptime(end_date, '%Y-%m-%d').date()
            
            logger.debug(f"Caching {symbol} from {start_date} to {end_date} using strategy '{strategy}'")
            
            # Get existing data availability
            existing_ranges = self.storage.get_available_ranges(symbol)
            
            # Calculate cache hit ratio before fetching
            initial_hit_ratio = self._calculate_hit_ratio(existing_ranges, start_dt, end_dt)
            
            # Determine what data needs to be fetched based on strategy
            gaps_to_fill = self._determine_gaps_to_fill(symbol, start_dt, end_dt, strategy)
            
            total_records_added = 0
            operation_id = str(uuid.uuid4())
            
            # Fetch and store data for each gap
            for gap_start, gap_end in gaps_to_fill:
                try:
                    logger.debug(f"Fetching data for {symbol} gap: {gap_start} to {gap_end}")
                    
                    # Fetch historical data from API
                    gap_data = self._get_historical_data_unified(
                        symbol=symbol,
                        from_date=gap_start,
                        to_date=gap_end
                    )
                    
                    if gap_data is not None and not gap_data.empty:
                        # Store in parquet files
                        self.storage.store_data(symbol, gap_data, gap_start, gap_end)
                        total_records_added += len(gap_data)
                        
                        # Log operation
                        self._log_cache_operation(
                            operation_id, symbol, "gap_fill", 
                            gap_start, gap_end, len(gap_data)
                        )
                        
                        logger.debug(f"Cached {len(gap_data)} records for {symbol} "
                                  f"from {gap_start} to {gap_end}")
                    else:
                        logger.warning(f"No data available for {symbol} from {gap_start} to {gap_end}")
                        
                except Exception as e:
                    logger.error(f"Error caching gap {gap_start} to {gap_end} for {symbol}: {e}")
                    continue
            
            # Calculate final cache hit ratio
            final_ranges = self.storage.get_available_ranges(symbol)
            final_hit_ratio = self._calculate_hit_ratio(final_ranges, start_dt, end_dt)
            
            result = CacheResult(
                symbol=symbol,
                total_range=(start_dt, end_dt),
                gaps_filled=gaps_to_fill,
                records_added=total_records_added,
                cache_hit_ratio=final_hit_ratio
            )
            
            logger.debug(f"Cache operation completed: {result}")
            return result
            
        except Exception as e:
            logger.error(f"Error in cache_symbol_range for {symbol}: {e}")
            raise
    
    def get_cached_data(self, symbol: str, start_date: str, end_date: str) -> Optional[pd.DataFrame]:
        """
        Get cached data for symbol and date range.
        
        Args:
            symbol: Stock symbol
            start_date: Start date in 'YYYY-MM-DD' format  
            end_date: End date in 'YYYY-MM-DD' format
            
        Returns:
            DataFrame with cached data or None if not available
        """
        try:
            start_dt = datetime.strptime(start_date, '%Y-%m-%d').date()
            end_dt = datetime.strptime(end_date, '%Y-%m-%d').date()
            
            return self.storage.load_data(symbol, start_dt, end_dt)
            
        except Exception as e:
            logger.error(f"Error getting cached data for {symbol}: {e}")
            return None
    
    def get_eod_price(self, symbol: str, target_date: str) -> Optional[float]:
        """
        Get end-of-day price for a specific date, using cache if available.
        
        Args:
            symbol: Stock symbol
            target_date: Target date in 'YYYY-MM-DD' format
            
        Returns:
            EOD price or None if not available
        """
        try:
            target_dt = datetime.strptime(target_date, '%Y-%m-%d').date()
            
            # Try to get from cache first
            cached_data = self.storage.load_data(symbol, target_dt, target_dt)
            
            if cached_data is not None and not cached_data.empty:
                # Return closing price for the date
                return float(cached_data.iloc[0]['CLOSE'])
            
            # If not in cache, try to cache a small range around the date
            start_range = target_dt - timedelta(days=5)
            end_range = target_dt + timedelta(days=5)
            
            self.cache_symbol_range(
                symbol, 
                start_range.strftime('%Y-%m-%d'), 
                end_range.strftime('%Y-%m-%d')
            )
            
            # Try again after caching
            cached_data = self.storage.load_data(symbol, target_dt, target_dt)
            if cached_data is not None and not cached_data.empty:
                return float(cached_data.iloc[0]['CLOSE'])
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting EOD price for {symbol} on {target_date}: {e}")
            return None
    
    def _determine_gaps_to_fill(self, symbol: str, start_date: date, end_date: date, 
                               strategy: str) -> List[Tuple[date, date]]:
        """Determine which date ranges need to be fetched based on strategy."""
        if strategy == "overwrite":
            # Overwrite existing data - fetch entire range
            return [(start_date, end_date)]
        
        elif strategy == "skip_existing":
            # Only fetch data that doesn't exist at all
            return self.storage.find_gaps(symbol, start_date, end_date)
        
        elif strategy in ["auto", "extend"]:
            # Default: fetch missing gaps
            return self.storage.find_gaps(symbol, start_date, end_date)
        
        else:
            raise ValueError(f"Unknown caching strategy: {strategy}")
    
    def _calculate_hit_ratio(self, available_ranges: List[Tuple[date, date]], 
                           start_date: date, end_date: date) -> float:
        """Calculate cache hit ratio for a date range."""
        if not available_ranges:
            return 0.0
        
        total_days = (end_date - start_date).days + 1
        covered_days = 0
        
        for range_start, range_end in available_ranges:
            # Find overlap with requested range
            overlap_start = max(start_date, range_start)
            overlap_end = min(end_date, range_end)
            
            if overlap_start <= overlap_end:
                covered_days += (overlap_end - overlap_start).days + 1
        
        return min(covered_days / total_days, 1.0)  # Cap at 100%
    
    def _log_cache_operation(self, operation_id: str, symbol: str, operation_type: str,
                           start_date: date, end_date: date, records_added: int) -> None:
        """Log cache operation to metadata database."""
        try:
            import duckdb
            conn = duckdb.connect(str(self.storage.metadata_db))
            
            conn.execute("""
                INSERT INTO cache_operations 
                (operation_id, symbol, operation_type, date_range_start, 
                 date_range_end, records_added, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, [operation_id, symbol, operation_type, start_date, 
                  end_date, records_added, datetime.now()])
            
            conn.close()
            
        except Exception as e:
            logger.error(f"Error logging cache operation: {e}")
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get comprehensive cache statistics."""
        base_stats = self.storage.get_cache_stats()
        
        # Add cache-specific stats
        try:
            import duckdb
            conn = duckdb.connect(str(self.storage.metadata_db))
            
            # Get operation counts by type
            operations = conn.execute("""
                SELECT operation_type, COUNT(*) as count, SUM(records_added) as total_records
                FROM cache_operations 
                GROUP BY operation_type
            """).fetchall()
            
            conn.close()
            
            base_stats['operations'] = {
                op_type: {"count": count, "total_records": total_records}
                for op_type, count, total_records in operations
            }
            
        except Exception as e:
            logger.error(f"Error getting operation stats: {e}")
            base_stats['operations'] = {}
        
        return base_stats
    
    def clear_cache(self, symbol: Optional[str] = None) -> None:
        """
        Clear cached data.
        
        Args:
            symbol: Specific symbol to clear (clears all if None)
        """
        try:
            if symbol:
                # Clear specific symbol
                symbol_dir = self.storage.get_symbol_dir(symbol)
                if symbol_dir.exists():
                    for file in symbol_dir.glob("*.parquet"):
                        file.unlink()
                    symbol_dir.rmdir()
                    
                # Remove from metadata
                import duckdb
                conn = duckdb.connect(str(self.storage.metadata_db))
                conn.execute("DELETE FROM data_availability WHERE symbol = ?", [symbol])
                conn.execute("DELETE FROM cache_operations WHERE symbol = ?", [symbol])
                conn.close()
                
                logger.info(f"Cleared cache for {symbol}")
            else:
                # Clear all cache
                import shutil
                if self.storage.data_dir.exists():
                    shutil.rmtree(self.storage.data_dir)
                    self.storage.data_dir.mkdir(parents=True, exist_ok=True)
                
                # Clear metadata
                import duckdb
                conn = duckdb.connect(str(self.storage.metadata_db))
                conn.execute("DELETE FROM data_availability")
                conn.execute("DELETE FROM cache_operations")
                conn.close()
                
                logger.info("Cleared entire cache")
                
        except Exception as e:
            logger.error(f"Error clearing cache: {e}")
            raise