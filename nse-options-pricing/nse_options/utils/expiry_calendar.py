"""
NSE F&O Expiry Calendar Utilities

This module provides functions to calculate NSE F&O expiry dates.
NSE monthly expiry is the last Thursday of the month.
"""

import calendar
from datetime import date, timedelta
from typing import List


def get_monthly_expiry(year: int, month: int) -> date:
    """
    Get the monthly expiry date for NSE F&O contracts.
    NSE monthly expiry is the last Thursday of the month.
    
    Args:
        year: Year (e.g., 2025)
        month: Month (1-12)
        
    Returns:
        date: The expiry date (last Thursday of the month)
        
    Example:
        >>> get_monthly_expiry(2025, 1)
        date(2025, 1, 30)  # Last Thursday of January 2025
    """
    # Get the last day of the month
    last_day = calendar.monthrange(year, month)[1]
    
    # Start from the last day and work backwards to find last Thursday
    for day in range(last_day, 0, -1):
        test_date = date(year, month, day)
        if test_date.weekday() == 3:  # Thursday is weekday 3
            return test_date
    
    # Should never reach here for a valid month
    raise ValueError(f"Could not find last Thursday for {year}-{month:02d}")


def get_next_monthly_expiry(from_date: date) -> date:
    """
    Get the next monthly expiry date from a given date.
    
    Args:
        from_date: Starting date
        
    Returns:
        date: Next monthly expiry date
        
    Example:
        >>> get_next_monthly_expiry(date(2025, 1, 15))
        date(2025, 1, 30)  # Last Thursday of January 2025
        
        >>> get_next_monthly_expiry(date(2025, 1, 31))
        date(2025, 2, 27)  # Last Thursday of February 2025
    """
    # First try current month
    current_expiry = get_monthly_expiry(from_date.year, from_date.month)
    
    if current_expiry > from_date:
        return current_expiry
    
    # If current month's expiry has passed, get next month's expiry
    if from_date.month == 12:
        next_year = from_date.year + 1
        next_month = 1
    else:
        next_year = from_date.year
        next_month = from_date.month + 1
    
    return get_monthly_expiry(next_year, next_month)


def get_weekly_expiry(target_date: date) -> date:
    """
    Get the weekly expiry (Thursday) for a given week.
    
    Args:
        target_date: Any date in the week
        
    Returns:
        date: Thursday of that week
    """
    # Find the Thursday of the current week
    days_until_thursday = (3 - target_date.weekday()) % 7
    if days_until_thursday == 0 and target_date.weekday() != 3:
        # If today is not Thursday, get next Thursday
        days_until_thursday = 7
    
    return target_date + timedelta(days=days_until_thursday)


def get_expiry_dates_for_range(start_date: date, end_date: date, 
                               expiry_type: str = 'monthly') -> List[date]:
    """
    Get all expiry dates within a date range.
    
    Args:
        start_date: Start of the range
        end_date: End of the range
        expiry_type: 'monthly' or 'weekly'
        
    Returns:
        List of expiry dates within the range
    """
    expiry_dates = []
    
    if expiry_type == 'monthly':
        current_date = start_date.replace(day=1)  # Start from beginning of month
        
        while current_date <= end_date:
            expiry = get_monthly_expiry(current_date.year, current_date.month)
            if start_date <= expiry <= end_date:
                expiry_dates.append(expiry)
            
            # Move to next month
            if current_date.month == 12:
                current_date = current_date.replace(year=current_date.year + 1, month=1)
            else:
                current_date = current_date.replace(month=current_date.month + 1)
    
    elif expiry_type == 'weekly':
        current_date = start_date
        
        while current_date <= end_date:
            expiry = get_weekly_expiry(current_date)
            if start_date <= expiry <= end_date and expiry not in expiry_dates:
                expiry_dates.append(expiry)
            
            # Move to next week
            current_date += timedelta(days=7)
    
    else:
        raise ValueError(f"Invalid expiry_type: {expiry_type}. Must be 'monthly' or 'weekly'")
    
    return sorted(expiry_dates)


def is_expiry_date(check_date: date, expiry_type: str = 'monthly') -> bool:
    """
    Check if a given date is an expiry date.
    
    Args:
        check_date: Date to check
        expiry_type: 'monthly' or 'weekly'
        
    Returns:
        bool: True if it's an expiry date
    """
    if expiry_type == 'monthly':
        monthly_expiry = get_monthly_expiry(check_date.year, check_date.month)
        return check_date == monthly_expiry
    
    elif expiry_type == 'weekly':
        return check_date.weekday() == 3  # Thursday
    
    else:
        raise ValueError(f"Invalid expiry_type: {expiry_type}. Must be 'monthly' or 'weekly'")


if __name__ == "__main__":
    # Example usage and testing
    print("NSE F&O Expiry Calendar Examples:")
    print("=" * 40)
    
    # Test monthly expiry
    test_date = date(2025, 1, 15)
    print(f"Next monthly expiry from {test_date}: {get_next_monthly_expiry(test_date)}")
    
    # Test specific monthly expiry
    print(f"January 2025 monthly expiry: {get_monthly_expiry(2025, 1)}")
    print(f"February 2025 monthly expiry: {get_monthly_expiry(2025, 2)}")
    
    # Test range of expiries
    start = date(2025, 1, 1)
    end = date(2025, 6, 30)
    expiries = get_expiry_dates_for_range(start, end, 'monthly')
    print(f"Monthly expiries from {start} to {end}:")
    for expiry in expiries:
        print(f"  {expiry.strftime('%Y-%m-%d (%A)')}")