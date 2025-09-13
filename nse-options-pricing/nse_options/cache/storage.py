"""
Parquet Storage Manager for NSE Options Cache

Handles partitioned storage of stock price data in parquet format 
with yearly partitions per symbol for optimal performance.
"""

import os
import pandas as pd
import duckdb
from pathlib import Path
from datetime import datetime, date
from typing import Dict, List, Optional, Tuple, Any
import logging

logger = logging.getLogger(__name__)


class ParquetStorageManager:
    """Manages parquet file storage for stock price data."""
    
    def __init__(self, cache_dir: Optional[str] = None):
        """
        Initialize parquet storage manager.
        
        Args:
            cache_dir: Cache directory path (default: ~/.nse_options_cache)
        """
        if cache_dir is None:
            cache_dir = os.path.expanduser("~/.nse_options_cache")
        
        self.cache_dir = Path(cache_dir)
        self.data_dir = self.cache_dir / "data"
        self.metadata_db = self.cache_dir / "metadata.db"
        
        # Create directories
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize metadata database
        self._init_metadata_db()
        
    def _init_metadata_db(self) -> None:
        """Initialize DuckDB metadata database."""
        try:
            conn = duckdb.connect(str(self.metadata_db))
            
            # Create tables for tracking data availability
            conn.execute("""
                CREATE TABLE IF NOT EXISTS data_availability (
                    symbol VARCHAR,
                    start_date DATE,
                    end_date DATE,
                    record_count INTEGER,
                    last_updated TIMESTAMP,
                    data_source VARCHAR DEFAULT 'api',
                    PRIMARY KEY (symbol, start_date, end_date)
                )
            """)
            
            # Create table for cache operations audit
            conn.execute("""
                CREATE TABLE IF NOT EXISTS cache_operations (
                    operation_id VARCHAR,
                    symbol VARCHAR,
                    operation_type VARCHAR,
                    date_range_start DATE,
                    date_range_end DATE,
                    records_added INTEGER,
                    timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)
            
            conn.close()
            logger.debug("Initialized metadata database")
            
        except Exception as e:
            logger.error(f"Error initializing metadata database: {e}")
            raise
    
    def get_symbol_dir(self, symbol: str) -> Path:
        """Get directory path for a symbol."""
        return self.data_dir / symbol
    
    def get_parquet_path(self, symbol: str, year: int) -> Path:
        """Get parquet file path for symbol and year."""
        return self.get_symbol_dir(symbol) / f"{year}.parquet"
    
    def store_data(self, symbol: str, data: pd.DataFrame, 
                   start_date: date, end_date: date) -> None:
        """
        Store data in parquet files partitioned by year.
        
        Args:
            symbol: Stock symbol
            data: DataFrame with columns [DATE, OPEN, HIGH, LOW, CLOSE, VOLUME]
            start_date: Start date of data
            end_date: End date of data
        """
        try:
            # Ensure symbol directory exists
            symbol_dir = self.get_symbol_dir(symbol)
            symbol_dir.mkdir(parents=True, exist_ok=True)
            
            # Convert DATE column to datetime if needed
            if 'DATE' in data.columns:
                data['DATE'] = pd.to_datetime(data['DATE']).dt.date
            
            # Group data by year and save to separate parquet files
            years_data = {}
            for _, row in data.iterrows():
                year = row['DATE'].year
                if year not in years_data:
                    years_data[year] = []
                years_data[year].append(row)
            
            # Save each year's data
            total_records = 0
            for year, year_rows in years_data.items():
                year_df = pd.DataFrame(year_rows)
                parquet_path = self.get_parquet_path(symbol, year)
                
                # If file exists, merge with existing data
                if parquet_path.exists():
                    existing_df = pd.read_parquet(parquet_path)
                    # Combine and remove duplicates
                    combined_df = pd.concat([existing_df, year_df]).drop_duplicates(subset=['DATE'])
                    combined_df = combined_df.sort_values('DATE')
                else:
                    combined_df = year_df.sort_values('DATE')
                
                # Save to parquet
                combined_df.to_parquet(parquet_path, index=False)
                total_records += len(year_df)
                
                logger.debug(f"Stored {len(year_df)} records for {symbol} year {year}")
            
            # Update metadata
            self._update_availability_metadata(symbol, start_date, end_date, total_records)
            
        except Exception as e:
            logger.error(f"Error storing data for {symbol}: {e}")
            raise
    
    def load_data(self, symbol: str, start_date: date, end_date: date) -> Optional[pd.DataFrame]:
        """
        Load data for symbol and date range from parquet files.
        
        Args:
            symbol: Stock symbol
            start_date: Start date
            end_date: End date
            
        Returns:
            DataFrame with stock data or None if no data available
        """
        try:
            symbol_dir = self.get_symbol_dir(symbol)
            if not symbol_dir.exists():
                return None
            
            # Determine which years we need
            start_year = start_date.year
            end_year = end_date.year
            
            dfs = []
            for year in range(start_year, end_year + 1):
                parquet_path = self.get_parquet_path(symbol, year)
                if parquet_path.exists():
                    year_df = pd.read_parquet(parquet_path)
                    year_df['DATE'] = pd.to_datetime(year_df['DATE']).dt.date
                    
                    # Filter to requested date range
                    mask = (year_df['DATE'] >= start_date) & (year_df['DATE'] <= end_date)
                    filtered_df = year_df[mask]
                    
                    if not filtered_df.empty:
                        dfs.append(filtered_df)
            
            if dfs:
                result_df = pd.concat(dfs, ignore_index=True)
                result_df = result_df.sort_values('DATE')
                return result_df
            
            return None
            
        except Exception as e:
            logger.error(f"Error loading data for {symbol}: {e}")
            return None
    
    def get_available_ranges(self, symbol: str) -> List[Tuple[date, date]]:
        """
        Get available date ranges for a symbol.
        
        Args:
            symbol: Stock symbol
            
        Returns:
            List of (start_date, end_date) tuples
        """
        try:
            conn = duckdb.connect(str(self.metadata_db))
            result = conn.execute("""
                SELECT start_date, end_date 
                FROM data_availability 
                WHERE symbol = ? 
                ORDER BY start_date
            """, [symbol]).fetchall()
            conn.close()
            
            return [(row[0], row[1]) for row in result]
            
        except Exception as e:
            logger.error(f"Error getting available ranges for {symbol}: {e}")
            return []
    
    def find_gaps(self, symbol: str, requested_start: date, requested_end: date) -> List[Tuple[date, date]]:
        """
        Find gaps in available data for the requested date range.
        
        Args:
            symbol: Stock symbol
            requested_start: Requested start date
            requested_end: Requested end date
            
        Returns:
            List of (start_date, end_date) gaps that need to be filled
        """
        available_ranges = self.get_available_ranges(symbol)
        
        if not available_ranges:
            # No data available, entire range is a gap
            return [(requested_start, requested_end)]
        
        gaps = []
        current_pos = requested_start
        
        for start_date, end_date in available_ranges:
            # If there's a gap before this range
            if current_pos < start_date:
                from datetime import timedelta
                gap_end = min(start_date - timedelta(days=1), requested_end)
                if current_pos <= gap_end:
                    gaps.append((current_pos, gap_end))
            
            # Move position to after this range
            if end_date >= current_pos:
                from datetime import timedelta
                current_pos = max(current_pos, end_date + timedelta(days=1))
        
        # Check if there's a gap after the last range
        if current_pos <= requested_end:
            gaps.append((current_pos, requested_end))
        
        return gaps
    
    def _update_availability_metadata(self, symbol: str, start_date: date, 
                                    end_date: date, record_count: int) -> None:
        """Update metadata about data availability."""
        try:
            conn = duckdb.connect(str(self.metadata_db))
            
            # Check if we need to merge with existing ranges
            existing_ranges = self.get_available_ranges(symbol)
            
            # For now, just insert the new range
            # TODO: Implement smart merging of overlapping ranges
            conn.execute("""
                INSERT OR REPLACE INTO data_availability 
                (symbol, start_date, end_date, record_count, last_updated, data_source)
                VALUES (?, ?, ?, ?, ?, 'api')
            """, [symbol, start_date, end_date, record_count, datetime.now()])
            
            conn.close()
            
        except Exception as e:
            logger.error(f"Error updating availability metadata: {e}")
            raise
    
    def get_cache_stats(self) -> Dict[str, Any]:
        """Get comprehensive cache statistics."""
        try:
            conn = duckdb.connect(str(self.metadata_db))
            
            # Get symbol count
            symbol_count = conn.execute("SELECT COUNT(DISTINCT symbol) FROM data_availability").fetchone()[0]
            
            # Get total records
            total_records = conn.execute("SELECT SUM(record_count) FROM data_availability").fetchone()[0] or 0
            
            # Get date range coverage
            date_stats = conn.execute("""
                SELECT 
                    MIN(start_date) as earliest_date,
                    MAX(end_date) as latest_date
                FROM data_availability
            """).fetchone()
            
            # Get detailed symbol information
            symbol_details = conn.execute("""
                SELECT 
                    symbol,
                    MIN(start_date) as earliest_date,
                    MAX(end_date) as latest_date,
                    SUM(record_count) as total_records,
                    COUNT(*) as date_ranges,
                    MAX(last_updated) as last_updated
                FROM data_availability 
                GROUP BY symbol
                ORDER BY symbol
            """).fetchall()
            
            # Get all date ranges for each symbol
            symbol_ranges = {}
            for symbol, _, _, _, _, _ in symbol_details:
                ranges = conn.execute("""
                    SELECT start_date, end_date, record_count, last_updated
                    FROM data_availability 
                    WHERE symbol = ?
                    ORDER BY start_date
                """, [symbol]).fetchall()
                
                symbol_ranges[symbol] = [
                    {
                        "start_date": str(start_date),
                        "end_date": str(end_date),
                        "record_count": record_count,
                        "last_updated": str(last_updated)
                    }
                    for start_date, end_date, record_count, last_updated in ranges
                ]
            
            conn.close()
            
            # Calculate storage size
            storage_size = sum(f.stat().st_size for f in self.data_dir.rglob("*.parquet"))
            
            # Calculate coverage gaps for each symbol
            symbol_coverage = {}
            for symbol, earliest, latest, records, ranges, last_updated in symbol_details:
                # Calculate total possible trading days in range
                from datetime import timedelta
                if earliest and latest:
                    total_days = (latest - earliest).days + 1
                    # More accurate estimate: 5 trading days per week, minus major holidays
                    # Indian stock market typically has ~250 trading days per year
                    estimated_trading_days = int(total_days * (250/365))
                    coverage_percentage = min((records / max(estimated_trading_days, 1)) * 100, 100)
                else:
                    coverage_percentage = 0
                    
                symbol_coverage[symbol] = {
                    "earliest_date": str(earliest) if earliest else None,
                    "latest_date": str(latest) if latest else None,
                    "total_records": records,
                    "date_ranges": ranges,
                    "last_updated": str(last_updated) if last_updated else None,
                    "estimated_coverage_percent": round(coverage_percentage, 1)
                }
            
            return {
                "symbols_cached": symbol_count,
                "total_records": total_records,
                "earliest_date": date_stats[0] if date_stats[0] else None,
                "latest_date": date_stats[1] if date_stats[1] else None,
                "storage_size_mb": round(storage_size / (1024 * 1024), 2),
                "cache_directory": str(self.cache_dir),
                "symbol_details": symbol_coverage,
                "symbol_ranges": symbol_ranges
            }
            
        except Exception as e:
            logger.error(f"Error getting cache stats: {e}")
            return {}