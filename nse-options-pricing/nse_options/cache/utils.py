"""
Cache Utility Functions

Provides utility functions for cache management, export/import,
and maintenance operations.
"""

import os
import zipfile
import json
import pandas as pd
from pathlib import Path
from datetime import datetime, date
from typing import Dict, List, Optional, Any
import logging

from .manager import IncrementalCacheManager

logger = logging.getLogger(__name__)


def get_cache_stats() -> Dict[str, Any]:
    """
    Get comprehensive cache statistics.
    
    Returns:
        Dictionary with cache statistics
    """
    try:
        cache = IncrementalCacheManager()
        return cache.get_cache_stats()
    except Exception as e:
        logger.error(f"Error getting cache stats: {e}")
        return {}


def clear_cache(symbol: Optional[str] = None) -> None:
    """
    Clear cached data.
    
    Args:
        symbol: Specific symbol to clear (clears all if None)
    """
    try:
        cache = IncrementalCacheManager()
        cache.clear_cache(symbol)
        
        if symbol:
            logger.debug(f"Cleared cache for symbol: {symbol}")
        else:
            logger.debug("Cleared entire cache")
            
    except Exception as e:
        logger.error(f"Error clearing cache: {e}")
        raise


def export_cache(symbols: List[str], start_date: str, end_date: str, 
                output_path: str) -> Dict[str, Any]:
    """
    Export cached data for specified symbols and date range to ZIP file.
    
    Args:
        symbols: List of stock symbols to export
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        output_path: Output ZIP file path
        
    Returns:
        Dictionary with export summary
    """
    try:
        cache = IncrementalCacheManager()
        
        # Ensure output directory exists
        output_file = Path(output_path)
        output_file.parent.mkdir(parents=True, exist_ok=True)
        
        exported_symbols = []
        total_records = 0
        
        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            
            # Create export metadata
            export_metadata = {
                "export_date": datetime.now().isoformat(),
                "symbols": symbols,
                "date_range": {"start": start_date, "end": end_date},
                "exported_symbols": [],
                "total_records": 0
            }
            
            for symbol in symbols:
                try:
                    # Get cached data for symbol
                    data = cache.get_cached_data(symbol, start_date, end_date)
                    
                    if data is not None and not data.empty:
                        # Create parquet file in memory and add to ZIP
                        parquet_filename = f"{symbol}_{start_date}_{end_date}.parquet"
                        
                        # Save to temporary file first
                        temp_path = f"/tmp/{parquet_filename}"
                        data.to_parquet(temp_path, index=False)
                        
                        # Add to ZIP
                        zipf.write(temp_path, parquet_filename)
                        
                        # Clean up temp file
                        os.unlink(temp_path)
                        
                        exported_symbols.append(symbol)
                        total_records += len(data)
                        
                        export_metadata["exported_symbols"].append({
                            "symbol": symbol,
                            "records": len(data),
                            "date_range": {
                                "start": data['DATE'].min().strftime('%Y-%m-%d'),
                                "end": data['DATE'].max().strftime('%Y-%m-%d')
                            }
                        })
                        
                        logger.info(f"Exported {len(data)} records for {symbol}")
                        
                    else:
                        logger.warning(f"No cached data found for {symbol} in range {start_date} to {end_date}")
                        
                except Exception as e:
                    logger.error(f"Error exporting data for {symbol}: {e}")
                    continue
            
            # Update metadata totals
            export_metadata["total_records"] = total_records
            
            # Add metadata to ZIP
            metadata_json = json.dumps(export_metadata, indent=2)
            zipf.writestr("export_metadata.json", metadata_json)
        
        result = {
            "exported_symbols": exported_symbols,
            "total_records": total_records,
            "output_file": output_path,
            "file_size_mb": round(Path(output_path).stat().st_size / (1024 * 1024), 2)
        }
        
        logger.info(f"Export completed: {result}")
        return result
        
    except Exception as e:
        logger.error(f"Error exporting cache: {e}")
        raise


def import_cache(archive_path: str, overwrite: bool = False) -> Dict[str, Any]:
    """
    Import cached data from ZIP archive.
    
    Args:
        archive_path: Path to ZIP archive containing cached data
        overwrite: Whether to overwrite existing cached data
        
    Returns:
        Dictionary with import summary
    """
    try:
        cache = IncrementalCacheManager()
        
        if not Path(archive_path).exists():
            raise FileNotFoundError(f"Archive not found: {archive_path}")
        
        imported_symbols = []
        total_records = 0
        
        with zipfile.ZipFile(archive_path, 'r') as zipf:
            
            # Read metadata if available
            metadata = {}
            if "export_metadata.json" in zipf.namelist():
                metadata_content = zipf.read("export_metadata.json").decode('utf-8')
                metadata = json.loads(metadata_content)
                logger.info(f"Found export metadata: {metadata.get('export_date', 'unknown date')}")
            
            # Process each parquet file
            for file_info in zipf.infolist():
                if file_info.filename.endswith('.parquet'):
                    try:
                        # Extract filename components
                        filename = Path(file_info.filename).stem
                        
                        # Expected format: SYMBOL_YYYY-MM-DD_YYYY-MM-DD
                        parts = filename.split('_')
                        if len(parts) >= 3:
                            symbol = parts[0]
                            start_date_str = parts[1]
                            end_date_str = parts[2]
                            
                            # Extract and read parquet file
                            parquet_data = zipf.read(file_info.filename)
                            
                            # Save to temporary file and read with pandas
                            temp_path = f"/tmp/{file_info.filename}"
                            with open(temp_path, 'wb') as temp_file:
                                temp_file.write(parquet_data)
                            
                            # Read data
                            data = pd.read_parquet(temp_path)
                            
                            # Clean up temp file
                            os.unlink(temp_path)
                            
                            if not data.empty:
                                # Determine date range from data
                                start_date = datetime.strptime(start_date_str, '%Y-%m-%d').date()
                                end_date = datetime.strptime(end_date_str, '%Y-%m-%d').date()
                                
                                # Store data (will merge with existing if overwrite=False)
                                strategy = "overwrite" if overwrite else "auto"
                                result = cache.cache_symbol_range(
                                    symbol, start_date_str, end_date_str, strategy
                                )
                                
                                # Store the imported data directly
                                cache.storage.store_data(symbol, data, start_date, end_date)
                                
                                imported_symbols.append(symbol)
                                total_records += len(data)
                                
                                logger.info(f"Imported {len(data)} records for {symbol}")
                            
                        else:
                            logger.warning(f"Skipping file with unexpected name format: {file_info.filename}")
                            
                    except Exception as e:
                        logger.error(f"Error importing file {file_info.filename}: {e}")
                        continue
        
        result = {
            "imported_symbols": list(set(imported_symbols)),
            "total_records": total_records,
            "archive_path": archive_path,
            "metadata": metadata
        }
        
        logger.info(f"Import completed: {result}")
        return result
        
    except Exception as e:
        logger.error(f"Error importing cache: {e}")
        raise


def warm_cache(symbols: List[str], start_date: str, end_date: str) -> Dict[str, Any]:
    """
    Warm cache by pre-loading data for specified symbols and date range.
    
    Args:
        symbols: List of stock symbols to cache
        start_date: Start date in 'YYYY-MM-DD' format
        end_date: End date in 'YYYY-MM-DD' format
        
    Returns:
        Dictionary with warming summary
    """
    try:
        cache = IncrementalCacheManager()
        
        results = {}
        total_records = 0
        
        for symbol in symbols:
            try:
                result = cache.cache_symbol_range(symbol, start_date, end_date)
                results[symbol] = {
                    "records_added": result.records_added,
                    "cache_hit_ratio": result.cache_hit_ratio,
                    "gaps_filled": len(result.gaps_filled)
                }
                total_records += result.records_added
                
                logger.info(f"Warmed cache for {symbol}: {result.records_added} records added")
                
            except Exception as e:
                logger.error(f"Error warming cache for {symbol}: {e}")
                results[symbol] = {"error": str(e)}
        
        summary = {
            "symbols": symbols,
            "date_range": {"start": start_date, "end": end_date},
            "total_records_added": total_records,
            "results": results
        }
        
        logger.info(f"Cache warming completed: {total_records} total records added")
        return summary
        
    except Exception as e:
        logger.error(f"Error warming cache: {e}")
        raise


def validate_cache() -> Dict[str, Any]:
    """
    Validate cache integrity and consistency.
    
    Returns:
        Dictionary with validation results
    """
    try:
        cache = IncrementalCacheManager()
        storage = cache.storage
        
        validation_results = {
            "valid": True,
            "issues": [],
            "statistics": {},
            "recommendations": []
        }
        
        # Check metadata consistency
        available_ranges = {}
        
        # Get all symbols from metadata
        import duckdb
        conn = duckdb.connect(str(storage.metadata_db))
        symbols = conn.execute("SELECT DISTINCT symbol FROM data_availability").fetchall()
        conn.close()
        
        for (symbol,) in symbols:
            try:
                # Check if parquet files exist for metadata entries
                ranges = storage.get_available_ranges(symbol)
                available_ranges[symbol] = ranges
                
                symbol_dir = storage.get_symbol_dir(symbol)
                if not symbol_dir.exists():
                    validation_results["valid"] = False
                    validation_results["issues"].append(
                        f"Metadata exists for {symbol} but no data directory found"
                    )
                    continue
                
                # Check each year range
                for start_date, end_date in ranges:
                    start_year = start_date.year
                    end_year = end_date.year
                    
                    for year in range(start_year, end_year + 1):
                        parquet_path = storage.get_parquet_path(symbol, year)
                        if not parquet_path.exists():
                            validation_results["valid"] = False
                            validation_results["issues"].append(
                                f"Missing parquet file for {symbol} year {year}"
                            )
                
            except Exception as e:
                validation_results["valid"] = False
                validation_results["issues"].append(f"Error validating {symbol}: {e}")
        
        # Add statistics
        validation_results["statistics"] = cache.get_cache_stats()
        
        # Add recommendations
        if not validation_results["issues"]:
            validation_results["recommendations"].append("Cache is healthy")
        else:
            validation_results["recommendations"].append("Run cache cleanup to fix issues")
        
        return validation_results
        
    except Exception as e:
        logger.error(f"Error validating cache: {e}")
        return {
            "valid": False,
            "issues": [f"Validation error: {e}"],
            "statistics": {},
            "recommendations": ["Check cache configuration and permissions"]
        }