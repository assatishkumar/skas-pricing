#!/usr/bin/env python3
"""
Lot Size Discovery Module

Discovers historical lot size changes by sampling derivatives data monthly
and detecting transitions. Uses jugaad-data's derivatives_df() API to extract
lot sizes from FH_MARKET_LOT column.
"""

import pandas as pd
from datetime import date, datetime, timedelta
from typing import Dict, List, Optional, Tuple, Any
import logging
from jugaad_data.nse import derivatives_df
import time
import calendar

logger = logging.getLogger(__name__)


class LotSizeDiscovery:
    """
    Discovers historical lot size changes by sampling derivatives data.
    """
    
    def __init__(self):
        """Initialize lot size discovery."""
        self.discovered_timelines = {}
        
    def discover_lot_size_timeline(self, symbol: str, start_year: int = 2020, 
                                 end_year: Optional[int] = None) -> List[Dict[str, Any]]:
        """
        Discover lot size timeline for a symbol by monthly sampling.
        
        Args:
            symbol: Stock symbol (e.g., 'BAJFINANCE')
            start_year: Starting year for discovery (default: 2020)
            end_year: Ending year (default: current year)
            
        Returns:
            List of lot size changes with dates and values
        """
        if end_year is None:
            end_year = date.today().year
            
        symbol = symbol.upper()
        
        print(f"🔍 Discovering lot size timeline for {symbol} ({start_year}-{end_year})")
        
        # Sample lot sizes monthly
        monthly_samples = self._sample_monthly_lot_sizes(symbol, start_year, end_year)
        
        if not monthly_samples:
            print(f"❌ No lot size data found for {symbol}")
            return []
        
        # Detect changes
        changes = self._detect_lot_size_changes(monthly_samples)
        
        # Refine change dates with binary search
        refined_changes = []
        for change in changes:
            refined_date = self._find_exact_change_date(symbol, change)
            refined_changes.append(refined_date)
        
        print(f"✅ Discovered {len(refined_changes)} lot size changes for {symbol}")
        
        return refined_changes
    
    def _sample_monthly_lot_sizes(self, symbol: str, start_year: int, 
                                end_year: int) -> List[Dict[str, Any]]:
        """
        Sample lot sizes monthly using derivatives data.
        
        Args:
            symbol: Stock symbol
            start_year: Starting year
            end_year: Ending year
            
        Returns:
            List of monthly samples with date and lot size
        """
        samples = []
        
        for year in range(start_year, end_year + 1):
            for month in range(1, 13):
                # Skip future months
                sample_date = date(year, month, 15)
                if sample_date > date.today():
                    break
                
                try:
                    lot_size = self._get_lot_size_for_date(symbol, sample_date)
                    if lot_size:
                        samples.append({
                            'date': sample_date,
                            'lot_size': lot_size,
                            'year': year,
                            'month': month
                        })
                        print(f"📅 {sample_date}: {symbol} lot size = {lot_size}")
                    else:
                        print(f"⚠️  {sample_date}: No lot size data for {symbol}")
                        
                    # Add delay to avoid rate limiting
                    time.sleep(0.5)
                    
                except Exception as e:
                    logger.warning(f"Error getting lot size for {symbol} on {sample_date}: {e}")
                    continue
        
        return samples
    
    def _get_lot_size_for_date(self, symbol: str, target_date: date) -> Optional[int]:
        """
        Get lot size for a specific date using derivatives data.
        
        Args:
            symbol: Stock symbol
            target_date: Target date
            
        Returns:
            Lot size or None if not found
        """
        try:
            # Get the nearest monthly expiry for this date
            expiry_date = self._get_monthly_expiry(target_date)
            
            # Try to get futures data first (more reliable than options)
            df = derivatives_df(
                symbol=symbol,
                from_date=target_date,
                to_date=target_date,
                expiry_date=expiry_date,
                instrument_type="FUTSTK"
            )
            
            if df is not None and not df.empty and 'FH_MARKET_LOT' in df.columns:
                # Get the first non-null lot size
                lot_sizes = df['FH_MARKET_LOT'].dropna()
                if not lot_sizes.empty:
                    lot_size = int(lot_sizes.iloc[0])
                    logger.debug(f"Found lot size {lot_size} for {symbol} on {target_date}")
                    return lot_size
            
            # Fallback: try previous trading days
            for days_back in range(1, 8):  # Try up to 1 week back
                fallback_date = target_date - timedelta(days=days_back)
                
                # Skip weekends
                if fallback_date.weekday() >= 5:
                    continue
                
                df = derivatives_df(
                    symbol=symbol,
                    from_date=fallback_date,
                    to_date=fallback_date,
                    expiry_date=expiry_date,
                    instrument_type="FUTSTK"
                )
                
                if df is not None and not df.empty and 'FH_MARKET_LOT' in df.columns:
                    lot_sizes = df['FH_MARKET_LOT'].dropna()
                    if not lot_sizes.empty:
                        lot_size = int(lot_sizes.iloc[0])
                        logger.debug(f"Found fallback lot size {lot_size} for {symbol} on {fallback_date}")
                        return lot_size
            
        except Exception as e:
            logger.error(f"Error getting lot size for {symbol} on {target_date}: {e}")
        
        return None
    
    def _get_monthly_expiry(self, reference_date: date) -> date:
        """
        Get the monthly expiry date for F&O contracts.
        NSE F&O expires on the last Thursday of the month.
        """
        year, month = reference_date.year, reference_date.month
        
        # Get last day of month
        last_day = calendar.monthrange(year, month)[1]
        last_date = date(year, month, last_day)
        
        # Find last Thursday
        while last_date.weekday() != 3:  # Thursday is 3
            last_date -= timedelta(days=1)
        
        # If reference date is after expiry, use next month
        if reference_date > last_date:
            if month == 12:
                year += 1
                month = 1
            else:
                month += 1
            
            # Get last Thursday of next month
            last_day = calendar.monthrange(year, month)[1]
            last_date = date(year, month, last_day)
            while last_date.weekday() != 3:
                last_date -= timedelta(days=1)
        
        return last_date
    
    def _detect_lot_size_changes(self, samples: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """
        Detect lot size changes from monthly samples.
        
        Args:
            samples: List of monthly lot size samples
            
        Returns:
            List of detected changes
        """
        if len(samples) < 2:
            return []
        
        changes = []
        
        for i in range(1, len(samples)):
            current = samples[i]
            previous = samples[i-1]
            
            if current['lot_size'] != previous['lot_size']:
                change = {
                    'change_date_range': (previous['date'], current['date']),
                    'old_size': previous['lot_size'],
                    'new_size': current['lot_size'],
                    'detected_between': f"{previous['date']} and {current['date']}"
                }
                changes.append(change)
                print(f"🔄 Change detected: {previous['lot_size']} → {current['lot_size']} between {previous['date']} and {current['date']}")
        
        return changes
    
    def _find_exact_change_date(self, symbol: str, change_info: Dict[str, Any]) -> Dict[str, Any]:
        """
        Find exact change date using binary search.
        
        Args:
            symbol: Stock symbol
            change_info: Change information with date range
            
        Returns:
            Refined change information with exact date
        """
        start_date, end_date = change_info['change_date_range']
        old_size = change_info['old_size']
        new_size = change_info['new_size']
        
        print(f"🎯 Finding exact change date for {symbol}: {old_size} → {new_size}")
        
        # Binary search for exact change date
        left_date = start_date
        right_date = end_date
        exact_date = None
        
        while (right_date - left_date).days > 7:  # Stop when range is within a week
            mid_date = left_date + (right_date - left_date) // 2
            
            # Skip weekends
            while mid_date.weekday() >= 5:
                mid_date += timedelta(days=1)
                if mid_date >= right_date:
                    break
            
            if mid_date >= right_date:
                break
            
            lot_size = self._get_lot_size_for_date(symbol, mid_date)
            
            if lot_size is None:
                # No data available, try moving forward
                left_date = mid_date + timedelta(days=1)
                continue
            
            if lot_size == old_size:
                left_date = mid_date + timedelta(days=1)
            elif lot_size == new_size:
                exact_date = mid_date
                right_date = mid_date - timedelta(days=1)
            else:
                # Unexpected lot size, continue search
                left_date = mid_date + timedelta(days=1)
            
            time.sleep(0.3)  # Rate limiting
        
        # If we found an exact date, use it; otherwise use the start of the range
        final_date = exact_date if exact_date else left_date
        
        return {
            'date': final_date.strftime('%Y-%m-%d'),
            'old_size': old_size,
            'new_size': new_size,
            'discovered_method': 'binary_search' if exact_date else 'range_approximation'
        }
    
    def discover_multiple_symbols(self, symbols: List[str], start_year: int = 2020) -> Dict[str, List[Dict[str, Any]]]:
        """
        Discover lot size timelines for multiple symbols.
        
        Args:
            symbols: List of stock symbols
            start_year: Starting year for discovery
            
        Returns:
            Dictionary mapping symbols to their discovered timelines
        """
        results = {}
        
        for symbol in symbols:
            print(f"\n{'='*60}")
            print(f"Processing {symbol}")
            print(f"{'='*60}")
            
            try:
                timeline = self.discover_lot_size_timeline(symbol, start_year)
                results[symbol] = timeline
                
                if timeline:
                    print(f"✅ {symbol}: Found {len(timeline)} lot size changes")
                else:
                    print(f"⚠️  {symbol}: No lot size changes detected")
                    
            except Exception as e:
                logger.error(f"Error processing {symbol}: {e}")
                results[symbol] = []
            
            # Delay between symbols to avoid rate limiting
            time.sleep(2)
        
        return results
    
    def export_discoveries(self, discoveries: Dict[str, List[Dict[str, Any]]], 
                         output_file: str) -> None:
        """
        Export discovered lot size timelines to file.
        
        Args:
            discoveries: Dictionary of discovered timelines
            output_file: Output file path
        """
        import json
        
        export_data = {
            'discovery_timestamp': datetime.now().isoformat(),
            'symbols_processed': len(discoveries),
            'total_changes_found': sum(len(timeline) for timeline in discoveries.values()),
            'discoveries': discoveries
        }
        
        with open(output_file, 'w') as f:
            json.dump(export_data, f, indent=2, default=str)
        
        print(f"📁 Exported discoveries to {output_file}")


# Convenience functions
def discover_symbol(symbol: str, start_year: int = 2020) -> List[Dict[str, Any]]:
    """
    Convenience function to discover lot size timeline for a single symbol.
    """
    discovery = LotSizeDiscovery()
    return discovery.discover_lot_size_timeline(symbol, start_year)


def discover_major_symbols(start_year: int = 2020) -> Dict[str, List[Dict[str, Any]]]:
    """
    Discover lot size timelines for major F&O symbols.
    """
    major_symbols = [
        'RELIANCE', 'TCS', 'INFY', 'HDFCBANK', 'ICICIBANK', 
        'BAJFINANCE', 'ITC', 'BHARTIARTL', 'SBIN', 'LT'
    ]
    
    discovery = LotSizeDiscovery()
    return discovery.discover_multiple_symbols(major_symbols, start_year)


if __name__ == "__main__":
    # Example usage
    print("🎯 Lot Size Discovery Tool")
    print("Discovering BAJFINANCE timeline...")
    
    timeline = discover_symbol('BAJFINANCE', 2020)
    
    if timeline:
        print(f"\n📊 Discovered Timeline for BAJFINANCE:")
        for change in timeline:
            print(f"  {change['date']}: {change['old_size']} → {change['new_size']}")
    else:
        print("No changes detected")