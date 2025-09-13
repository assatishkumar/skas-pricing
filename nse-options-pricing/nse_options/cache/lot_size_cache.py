"""
Lot Size Cache Manager for NSE Options

Provides intelligent caching of lot sizes with date-range awareness to minimize API calls.
Handles lot size validity periods and automatic cache invalidation on lot size changes.
"""

import pandas as pd
from datetime import datetime, date, timedelta
from typing import Dict, List, Optional, Tuple, Any, Set
import logging
import uuid
from dataclasses import dataclass
from pathlib import Path

logger = logging.getLogger(__name__)


@dataclass
class LotSizeEntry:
    """Represents a lot size entry with validity period."""
    symbol: str
    lot_size: int
    valid_from: date
    valid_to: Optional[date]  # None means indefinite validity
    source: str  # 'static', 'api_discovered', 'estimated'
    last_verified: datetime
    confidence: float  # 0.0-1.0, higher is more reliable


@dataclass
class LotSizeCacheResult:
    """Result of lot size cache operation."""
    symbol: str
    target_date: date
    lot_size: Optional[int]
    cache_hit: bool
    source: str
    confidence: float
    api_calls_saved: int = 0


class LotSizeCacheManager:
    """
    Manages intelligent caching of lot sizes with date-range awareness.
    Minimizes API calls by caching lot sizes for validity periods.
    """
    
    def __init__(self, cache_dir: Optional[str] = None):
        """
        Initialize lot size cache manager.
        
        Args:
            cache_dir: Cache directory path (default: ~/.nse_options_cache)
        """
        if cache_dir:
            self.cache_dir = Path(cache_dir)
        else:
            self.cache_dir = Path.home() / '.nse_options_cache'
        
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.metadata_db = self.cache_dir / "lot_size_metadata.db"
        
        # Initialize database
        self._init_database()
        
        # In-memory cache for recently accessed lot sizes
        self._memory_cache: Dict[str, List[LotSizeEntry]] = {}
        self._cache_stats = {
            'hits': 0,
            'misses': 0,
            'api_calls_saved': 0,
            'cache_insertions': 0
        }
    
    def _init_database(self) -> None:
        """Initialize DuckDB database for lot size metadata."""
        try:
            import duckdb
            conn = duckdb.connect(str(self.metadata_db))
            
            # Create lot_sizes table with date ranges
            conn.execute("""
                CREATE TABLE IF NOT EXISTS lot_sizes (
                    id UUID PRIMARY KEY,
                    symbol VARCHAR NOT NULL,
                    lot_size INTEGER NOT NULL,
                    valid_from DATE NOT NULL,
                    valid_to DATE,  -- NULL means indefinite validity
                    source VARCHAR NOT NULL,  -- 'static', 'api_discovered', 'estimated'
                    confidence REAL NOT NULL,  -- 0.0-1.0
                    last_verified TIMESTAMP NOT NULL,
                    created_at TIMESTAMP DEFAULT NOW(),
                    updated_at TIMESTAMP DEFAULT NOW()
                )
            """)
            
            # Create indexes for performance
            conn.execute("CREATE INDEX IF NOT EXISTS idx_lot_sizes_symbol ON lot_sizes(symbol)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_lot_sizes_date_range ON lot_sizes(symbol, valid_from, valid_to)")
            conn.execute("CREATE INDEX IF NOT EXISTS idx_lot_sizes_source ON lot_sizes(source)")
            
            # Create cache statistics table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS lot_size_cache_stats (
                    date DATE PRIMARY KEY,
                    cache_hits INTEGER DEFAULT 0,
                    cache_misses INTEGER DEFAULT 0,
                    api_calls_saved INTEGER DEFAULT 0,
                    cache_insertions INTEGER DEFAULT 0,
                    updated_at TIMESTAMP DEFAULT NOW()
                )
            """)
            
            # Create lot size change events table
            conn.execute("""
                CREATE TABLE IF NOT EXISTS lot_size_changes (
                    id UUID PRIMARY KEY,
                    symbol VARCHAR NOT NULL,
                    old_lot_size INTEGER,
                    new_lot_size INTEGER NOT NULL,
                    change_date DATE NOT NULL,
                    detected_at TIMESTAMP DEFAULT NOW(),
                    source VARCHAR NOT NULL
                )
            """)
            
            conn.close()
            logger.debug("Lot size cache database initialized successfully")
            
        except Exception as e:
            logger.error(f"Error initializing lot size cache database: {e}")
            raise
    
    def get_lot_size(self, symbol: str, target_date: Optional[date] = None) -> LotSizeCacheResult:
        """
        Get lot size for symbol on target date with intelligent caching.
        
        Args:
            symbol: Stock/Index symbol
            target_date: Target date (default: today)
            
        Returns:
            LotSizeCacheResult with lot size and cache information
        """
        if target_date is None:
            target_date = date.today()
        elif isinstance(target_date, str):
            target_date = datetime.strptime(target_date, '%Y-%m-%d').date()
        
        symbol = symbol.upper()
        
        try:
            # Check memory cache first
            if symbol in self._memory_cache:
                for entry in self._memory_cache[symbol]:
                    if self._is_date_in_validity_period(target_date, entry.valid_from, entry.valid_to):
                        self._cache_stats['hits'] += 1
                        return LotSizeCacheResult(
                            symbol=symbol,
                            target_date=target_date,
                            lot_size=entry.lot_size,
                            cache_hit=True,
                            source=f"memory_cache_{entry.source}",
                            confidence=entry.confidence,
                            api_calls_saved=1
                        )
            
            # Check database cache
            db_entry = self._get_lot_size_from_db(symbol, target_date)
            if db_entry:
                # Add to memory cache
                self._add_to_memory_cache(db_entry)
                self._cache_stats['hits'] += 1
                
                return LotSizeCacheResult(
                    symbol=symbol,
                    target_date=target_date,
                    lot_size=db_entry.lot_size,
                    cache_hit=True,
                    source=f"db_cache_{db_entry.source}",
                    confidence=db_entry.confidence,
                    api_calls_saved=1
                )
            
            # Cache miss
            self._cache_stats['misses'] += 1
            return LotSizeCacheResult(
                symbol=symbol,
                target_date=target_date,
                lot_size=None,
                cache_hit=False,
                source="cache_miss",
                confidence=0.0
            )
            
        except Exception as e:
            logger.error(f"Error getting lot size from cache for {symbol}: {e}")
            return LotSizeCacheResult(
                symbol=symbol,
                target_date=target_date,
                lot_size=None,
                cache_hit=False,
                source="error",
                confidence=0.0
            )
    
    def cache_lot_size(self, symbol: str, lot_size: int, valid_from: date,
                      valid_to: Optional[date] = None, source: str = "discovered",
                      confidence: float = 1.0) -> bool:
        """
        Cache a lot size with validity period.
        
        Args:
            symbol: Stock/Index symbol
            lot_size: Lot size value
            valid_from: Start date of validity
            valid_to: End date of validity (None for indefinite)
            source: Source of the lot size ('static', 'api_discovered', 'estimated')
            confidence: Confidence level (0.0-1.0)
            
        Returns:
            True if successfully cached, False otherwise
        """
        try:
            symbol = symbol.upper()
            
            # Check for conflicts with existing entries
            existing_entry = self._get_lot_size_from_db(symbol, valid_from)
            if existing_entry and existing_entry.lot_size != lot_size:
                # Potential lot size change detected
                self._handle_lot_size_change(symbol, existing_entry.lot_size, lot_size, valid_from)
            
            # Create new entry
            entry = LotSizeEntry(
                symbol=symbol,
                lot_size=lot_size,
                valid_from=valid_from,
                valid_to=valid_to,
                source=source,
                last_verified=datetime.now(),
                confidence=confidence
            )
            
            # Store in database
            self._store_lot_size_in_db(entry)
            
            # Add to memory cache
            self._add_to_memory_cache(entry)
            
            self._cache_stats['cache_insertions'] += 1
            logger.debug(f"Cached lot size for {symbol}: {lot_size} (valid from {valid_from})")
            
            return True
            
        except Exception as e:
            logger.error(f"Error caching lot size for {symbol}: {e}")
            return False
    
    def cache_multiple_lot_sizes(self, lot_size_data: List[Dict[str, Any]]) -> int:
        """
        Cache multiple lot sizes in batch for efficiency with duplicate detection.
        
        Args:
            lot_size_data: List of lot size dictionaries with keys:
                          symbol, lot_size, valid_from, valid_to, source, confidence
                          
        Returns:
            Number of successfully cached entries (excluding duplicates)
        """
        cached_count = 0
        skipped_count = 0
        
        try:
            import duckdb
            conn = duckdb.connect(str(self.metadata_db))
            
            for data in lot_size_data:
                try:
                    symbol = data['symbol'].upper()
                    lot_size = data['lot_size']
                    valid_from = data['valid_from']
                    valid_to = data.get('valid_to')
                    source = data.get('source', 'batch_import')
                    confidence = data.get('confidence', 1.0)
                    
                    # Check if this exact entry already exists
                    if self._entry_exists(conn, symbol, lot_size, valid_from, valid_to, source):
                        skipped_count += 1
                        logger.debug(f"Skipping duplicate entry for {symbol}: {lot_size} ({valid_from} → {valid_to or 'ongoing'})")
                        continue
                    
                    # Insert new entry
                    entry_id = str(uuid.uuid4())
                    conn.execute("""
                        INSERT INTO lot_sizes 
                        (id, symbol, lot_size, valid_from, valid_to, source, confidence, last_verified)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    """, [
                        entry_id, symbol, lot_size, valid_from, valid_to,
                        source, confidence, datetime.now()
                    ])
                    
                    cached_count += 1
                    logger.debug(f"Cached new entry for {symbol}: {lot_size} ({valid_from} → {valid_to or 'ongoing'})")
                    
                except Exception as e:
                    logger.warning(f"Error caching lot size for {data.get('symbol', 'unknown')}: {e}")
                    continue
            
            conn.close()
            
            # Clear memory cache to force reload from DB
            self._memory_cache.clear()
            
            # Log summary
            total_processed = cached_count + skipped_count
            if skipped_count > 0:
                logger.info(f"Batch processed {total_processed} entries: {cached_count} new, {skipped_count} duplicates skipped")
            else:
                logger.info(f"Batch cached {cached_count} new lot sizes")
            
            return cached_count
            
        except Exception as e:
            logger.error(f"Error in batch caching lot sizes: {e}")
            return cached_count
    
    def _entry_exists(self, conn, symbol: str, lot_size: int, valid_from: date, 
                     valid_to: Optional[date], source: str) -> bool:
        """
        Check if an identical entry already exists in the database.
        
        Args:
            conn: Database connection
            symbol: Symbol name
            lot_size: Lot size value
            valid_from: Start date
            valid_to: End date (can be None)
            source: Data source
            
        Returns:
            True if identical entry exists, False otherwise
        """
        try:
            # Query for exact match
            if valid_to is None:
                result = conn.execute("""
                    SELECT COUNT(*) FROM lot_sizes 
                    WHERE symbol = ? AND lot_size = ? AND valid_from = ? 
                      AND valid_to IS NULL AND source = ?
                """, [symbol, lot_size, valid_from, source]).fetchone()
            else:
                result = conn.execute("""
                    SELECT COUNT(*) FROM lot_sizes 
                    WHERE symbol = ? AND lot_size = ? AND valid_from = ? 
                      AND valid_to = ? AND source = ?
                """, [symbol, lot_size, valid_from, valid_to, source]).fetchone()
            
            return result[0] > 0
            
        except Exception as e:
            logger.error(f"Error checking for duplicate entry: {e}")
            return False  # Assume doesn't exist on error (allow insert)
    
    def invalidate_cache(self, symbol: Optional[str] = None, from_date: Optional[date] = None) -> bool:
        """
        Invalidate cached lot sizes for a symbol.
        
        Args:
            symbol: Symbol to invalidate (None for all symbols)
            from_date: Invalidate only entries from this date onwards (None for all)
            
        Returns:
            True if successful, False otherwise
        """
        try:
            if symbol is not None:
                symbol = symbol.upper()
            
            import duckdb
            conn = duckdb.connect(str(self.metadata_db))
            
            if symbol is None:
                # Clear all cache
                if from_date:
                    conn.execute("""
                        DELETE FROM lot_sizes 
                        WHERE valid_from >= ? OR valid_to >= ?
                    """, [from_date, from_date])
                else:
                    conn.execute("DELETE FROM lot_sizes")
                
                # Clear memory cache
                if from_date:
                    for sym in list(self._memory_cache.keys()):
                        self._memory_cache[sym] = [
                            entry for entry in self._memory_cache[sym]
                            if entry.valid_from < from_date and (entry.valid_to is None or entry.valid_to < from_date)
                        ]
                        if not self._memory_cache[sym]:
                            del self._memory_cache[sym]
                else:
                    self._memory_cache.clear()
            else:
                # Clear specific symbol
                if from_date:
                    conn.execute("""
                        DELETE FROM lot_sizes 
                        WHERE symbol = ? AND (valid_from >= ? OR valid_to >= ?)
                    """, [symbol, from_date, from_date])
                else:
                    conn.execute("DELETE FROM lot_sizes WHERE symbol = ?", [symbol])
                
                # Remove from memory cache
                if symbol in self._memory_cache:
                    if from_date:
                        self._memory_cache[symbol] = [
                            entry for entry in self._memory_cache[symbol]
                            if entry.valid_from < from_date and (entry.valid_to is None or entry.valid_to < from_date)
                        ]
                        if not self._memory_cache[symbol]:
                            del self._memory_cache[symbol]
                    else:
                        del self._memory_cache[symbol]
            
            conn.close()
            
            logger.debug(f"Invalidated cache for {symbol or 'ALL'}" + (f" from {from_date}" if from_date else ""))
            return True
            
        except Exception as e:
            logger.error(f"Error invalidating cache for {symbol}: {e}")
            return False
    
    def get_cached_symbols(self) -> Set[str]:
        """Get set of all symbols with cached lot sizes."""
        try:
            import duckdb
            conn = duckdb.connect(str(self.metadata_db))
            
            symbols = conn.execute("SELECT DISTINCT symbol FROM lot_sizes").fetchall()
            conn.close()
            
            return {symbol[0] for symbol in symbols}
            
        except Exception as e:
            logger.error(f"Error getting cached symbols: {e}")
            return set()
    
    def get_symbol_cache_details(self, symbol: str) -> List[Dict[str, Any]]:
        """
        Get detailed cache information for a specific symbol.
        
        Args:
            symbol: Symbol to inspect
            
        Returns:
            List of cache entries with all details
        """
        try:
            symbol = symbol.upper()
            
            import duckdb
            conn = duckdb.connect(str(self.metadata_db))
            
            # Get all cache entries for the symbol
            results = conn.execute("""
                SELECT symbol, lot_size, valid_from, valid_to, source, confidence, 
                       last_verified, created_at, updated_at
                FROM lot_sizes
                WHERE symbol = ?
                ORDER BY valid_from, confidence DESC
            """, [symbol]).fetchall()
            
            conn.close()
            
            # Format results
            cache_entries = []
            for row in results:
                entry = {
                    'symbol': row[0],
                    'lot_size': row[1],
                    'valid_from': row[2],
                    'valid_to': row[3],
                    'source': row[4],
                    'confidence': row[5],
                    'last_verified': row[6],
                    'created_at': row[7],
                    'updated_at': row[8],
                    'date_range': self._format_date_range(row[2], row[3]),
                    'days_coverage': self._calculate_coverage_days(row[2], row[3])
                }
                cache_entries.append(entry)
            
            return cache_entries
            
        except Exception as e:
            logger.error(f"Error getting cache details for {symbol}: {e}")
            return []
    
    def _format_date_range(self, valid_from: date, valid_to: Optional[date]) -> str:
        """Format date range for display."""
        if valid_to is None:
            return f"{valid_from} → ongoing"
        else:
            return f"{valid_from} → {valid_to}"
    
    def _calculate_coverage_days(self, valid_from: date, valid_to: Optional[date]) -> int:
        """Calculate number of days covered by this cache entry."""
        if valid_to is None:
            # Ongoing - calculate from valid_from to today
            from datetime import date
            return (date.today() - valid_from).days + 1
        else:
            return (valid_to - valid_from).days + 1
    
    def get_coverage_gaps(self, symbol: str, start_date: date, end_date: date) -> List[Tuple[date, date]]:
        """
        Find date ranges where we don't have cached lot sizes for a symbol.
        
        Args:
            symbol: Symbol to check
            start_date: Start of desired range
            end_date: End of desired range
            
        Returns:
            List of (start_date, end_date) tuples representing gaps
        """
        try:
            symbol = symbol.upper()
            
            import duckdb
            conn = duckdb.connect(str(self.metadata_db))
            
            # Get all cache entries that might overlap with the requested range
            results = conn.execute("""
                SELECT valid_from, valid_to
                FROM lot_sizes
                WHERE symbol = ? 
                  AND (
                    (valid_from <= ? AND (valid_to IS NULL OR valid_to >= ?))
                    OR (valid_from >= ? AND valid_from <= ?)
                  )
                ORDER BY valid_from
            """, [symbol, end_date, start_date, start_date, end_date]).fetchall()
            
            conn.close()
            
            if not results:
                # No coverage at all - entire range is a gap
                return [(start_date, end_date)]
            
            # Find gaps in coverage
            gaps = []
            current_date = start_date
            
            for valid_from, valid_to in results:
                # Convert to date objects if needed
                if isinstance(valid_from, str):
                    valid_from = datetime.strptime(valid_from, '%Y-%m-%d').date()
                if valid_to and isinstance(valid_to, str):
                    valid_to = datetime.strptime(valid_to, '%Y-%m-%d').date()
                
                # If there's a gap before this entry
                if current_date < valid_from:
                    from datetime import timedelta
                    gaps.append((current_date, valid_from - timedelta(days=1)))
                
                # Move current_date to after this entry
                if valid_to is None:
                    # This entry covers to the end
                    from datetime import timedelta
                    current_date = end_date + timedelta(days=1)  # Beyond our range
                    break
                else:
                    from datetime import timedelta
                    current_date = max(current_date, valid_to + timedelta(days=1))
            
            # Check if there's a gap at the end
            if current_date <= end_date:
                gaps.append((current_date, end_date))
            
            return gaps
            
        except Exception as e:
            logger.error(f"Error finding coverage gaps for {symbol}: {e}")
            return [(start_date, end_date)]  # Assume entire range is a gap on error
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get comprehensive cache statistics."""
        try:
            import duckdb
            conn = duckdb.connect(str(self.metadata_db))
            
            # Get basic stats
            total_entries = conn.execute("SELECT COUNT(*) FROM lot_sizes").fetchone()[0]
            symbols_count = conn.execute("SELECT COUNT(DISTINCT symbol) FROM lot_sizes").fetchone()[0]
            
            # Get stats by source
            source_stats = conn.execute("""
                SELECT source, COUNT(*) as count, AVG(confidence) as avg_confidence
                FROM lot_sizes 
                GROUP BY source
            """).fetchall()
            
            # Get recent changes
            recent_changes = conn.execute("""
                SELECT COUNT(*) FROM lot_size_changes 
                WHERE detected_at >= (CURRENT_TIMESTAMP - INTERVAL '7 days')
            """).fetchone()[0]
            
            conn.close()
            
            stats = {
                'total_entries': total_entries,
                'unique_symbols': symbols_count,
                'memory_cache_size': len(self._memory_cache),
                'session_hits': self._cache_stats['hits'],
                'session_misses': self._cache_stats['misses'],
                'session_api_calls_saved': self._cache_stats['api_calls_saved'],
                'cache_hit_ratio': (
                    self._cache_stats['hits'] / (self._cache_stats['hits'] + self._cache_stats['misses'])
                    if (self._cache_stats['hits'] + self._cache_stats['misses']) > 0 else 0.0
                ),
                'source_breakdown': {
                    source: {'count': count, 'avg_confidence': avg_conf}
                    for source, count, avg_conf in source_stats
                },
                'recent_changes_7days': recent_changes
            }
            
            return stats
            
        except Exception as e:
            logger.error(f"Error getting cache stats: {e}")
            return {}
    
    def _get_lot_size_from_db(self, symbol: str, target_date: date) -> Optional[LotSizeEntry]:
        """Get lot size from database for specific date."""
        try:
            import duckdb
            conn = duckdb.connect(str(self.metadata_db))
            
            result = conn.execute("""
                SELECT symbol, lot_size, valid_from, valid_to, source, confidence, last_verified
                FROM lot_sizes
                WHERE symbol = ? 
                  AND valid_from <= ?
                  AND (valid_to IS NULL OR valid_to >= ?)
                ORDER BY confidence DESC, last_verified DESC
                LIMIT 1
            """, [symbol, target_date, target_date]).fetchone()
            
            conn.close()
            
            if result:
                return LotSizeEntry(
                    symbol=result[0],
                    lot_size=result[1],
                    valid_from=result[2],
                    valid_to=result[3],
                    source=result[4],
                    confidence=result[5],
                    last_verified=result[6]
                )
            
            return None
            
        except Exception as e:
            logger.error(f"Error getting lot size from DB for {symbol}: {e}")
            return None
    
    def _store_lot_size_in_db(self, entry: LotSizeEntry) -> None:
        """Store lot size entry in database."""
        try:
            import duckdb
            conn = duckdb.connect(str(self.metadata_db))
            
            entry_id = str(uuid.uuid4())
            
            conn.execute("""
                INSERT INTO lot_sizes 
                (id, symbol, lot_size, valid_from, valid_to, source, confidence, last_verified)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, [
                entry_id, entry.symbol, entry.lot_size, entry.valid_from,
                entry.valid_to, entry.source, entry.confidence, entry.last_verified
            ])
            
            conn.close()
            
        except Exception as e:
            logger.error(f"Error storing lot size in DB: {e}")
            raise
    
    def _add_to_memory_cache(self, entry: LotSizeEntry) -> None:
        """Add entry to memory cache."""
        if entry.symbol not in self._memory_cache:
            self._memory_cache[entry.symbol] = []
        
        # Remove any overlapping entries to avoid conflicts
        self._memory_cache[entry.symbol] = [
            e for e in self._memory_cache[entry.symbol]
            if not self._periods_overlap(
                e.valid_from, e.valid_to,
                entry.valid_from, entry.valid_to
            )
        ]
        
        self._memory_cache[entry.symbol].append(entry)
        
        # Limit memory cache size per symbol
        if len(self._memory_cache[entry.symbol]) > 10:
            # Keep most recent and highest confidence entries
            self._memory_cache[entry.symbol] = sorted(
                self._memory_cache[entry.symbol],
                key=lambda x: (x.confidence, x.last_verified),
                reverse=True
            )[:10]
    
    def _is_date_in_validity_period(self, target_date: date, valid_from: date,
                                   valid_to: Optional[date]) -> bool:
        """Check if target date is within validity period."""
        if target_date < valid_from:
            return False
        if valid_to is not None and target_date > valid_to:
            return False
        return True
    
    def _periods_overlap(self, start1: date, end1: Optional[date],
                        start2: date, end2: Optional[date]) -> bool:
        """Check if two date periods overlap."""
        # Handle None as infinity
        end1_inf = end1 is None
        end2_inf = end2 is None
        
        if end1_inf and end2_inf:
            return True  # Both infinite, always overlap
        elif end1_inf:
            return start1 <= (end2 or date.max)
        elif end2_inf:
            return start2 <= (end1 or date.max)
        else:
            return start1 <= end2 and start2 <= end1
    
    def _handle_lot_size_change(self, symbol: str, old_size: int, new_size: int,
                               change_date: date) -> None:
        """Handle detection of lot size change."""
        try:
            import duckdb
            conn = duckdb.connect(str(self.metadata_db))
            
            change_id = str(uuid.uuid4())
            
            conn.execute("""
                INSERT INTO lot_size_changes 
                (id, symbol, old_lot_size, new_lot_size, change_date, source)
                VALUES (?, ?, ?, ?, ?, ?)
            """, [change_id, symbol, old_size, new_size, change_date, "auto_detected"])
            
            conn.close()
            
            logger.info(f"Lot size change detected for {symbol}: {old_size} -> {new_size} on {change_date}")
            
            # Invalidate future cache entries
            self.invalidate_cache(symbol, change_date)
            
        except Exception as e:
            logger.error(f"Error handling lot size change for {symbol}: {e}")


# Convenience functions for backward compatibility
def get_cached_lot_size(symbol: str, target_date: Optional[date] = None) -> Optional[int]:
    """Get lot size from cache, returns None if not cached."""
    cache_manager = LotSizeCacheManager()
    result = cache_manager.get_lot_size(symbol, target_date)
    return result.lot_size if result.cache_hit else None


def cache_lot_size(symbol: str, lot_size: int, valid_from: date,
                  valid_to: Optional[date] = None, source: str = "manual") -> bool:
    """Cache a lot size with validity period."""
    cache_manager = LotSizeCacheManager()
    return cache_manager.cache_lot_size(symbol, lot_size, valid_from, valid_to, source)