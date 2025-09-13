"""
Comprehensive tests for strike pattern functionality.
"""

import pytest
from unittest.mock import Mock, patch
from nse_options.utils.strike_patterns import StrikePatternGenerator


class TestStrikePatternGenerator:
    """Test suite for StrikePatternGenerator class."""

    def setup_method(self):
        """Set up test fixtures."""
        self.generator = StrikePatternGenerator()

    def test_get_typical_strikes_nifty(self):
        """Test typical strikes generation for NIFTY."""
        current_price = 19850.0
        strikes = self.generator.get_typical_strikes("NIFTY", current_price)
        
        assert isinstance(strikes, list)
        assert len(strikes) > 0
        
        # NIFTY strikes should be in increments of 50
        for strike in strikes:
            assert strike % 50 == 0
        
        # Should include ATM strike
        expected_atm = round(current_price / 50) * 50
        assert expected_atm in strikes

    def test_get_typical_strikes_banknifty(self):
        """Test typical strikes generation for BANKNIFTY."""
        current_price = 45350.0
        strikes = self.generator.get_typical_strikes("BANKNIFTY", current_price)
        
        assert isinstance(strikes, list)
        assert len(strikes) > 0
        
        # BANKNIFTY strikes should be in increments of 100
        for strike in strikes:
            assert strike % 100 == 0

    def test_get_typical_strikes_stock_high_price(self):
        """Test typical strikes for high-priced stock."""
        current_price = 3500.0  # High-priced stock like MRF
        strikes = self.generator.get_typical_strikes("MRF", current_price)
        
        assert isinstance(strikes, list)
        assert len(strikes) > 0
        
        # High-priced stocks should have larger increments
        # All strikes should be multiples of the increment
        increment = self.generator._determine_strike_increment("MRF", current_price)
        for strike in strikes:
            assert strike % increment == 0

    def test_get_typical_strikes_stock_low_price(self):
        """Test typical strikes for low-priced stock."""
        current_price = 150.0  # Lower-priced stock
        strikes = self.generator.get_typical_strikes("TESTSTOCK", current_price)
        
        assert isinstance(strikes, list)
        assert len(strikes) > 0
        
        # Should include strikes around current price
        min_strike = min(strikes)
        max_strike = max(strikes)
        assert min_strike < current_price < max_strike

    def test_get_strikes_with_range_percent(self):
        """Test strikes generation with specific range percentage."""
        current_price = 2500.0
        range_percent = 10  # 10% range
        
        strikes = self.generator.get_typical_strikes(
            "RELIANCE", current_price, range_percent=range_percent
        )
        
        assert isinstance(strikes, list)
        assert len(strikes) > 0
        
        # Check that strikes are within the specified range
        expected_min = current_price * (1 - range_percent / 100)
        expected_max = current_price * (1 + range_percent / 100)
        
        min_strike = min(strikes)
        max_strike = max(strikes)
        
        assert min_strike >= expected_min - 100  # Allow some tolerance for rounding
        assert max_strike <= expected_max + 100

    def test_get_strikes_with_custom_count(self):
        """Test strikes generation with custom count."""
        current_price = 2500.0
        count = 15
        
        strikes = self.generator.get_typical_strikes(
            "RELIANCE", current_price, range_percent=20, count=count
        )
        
        assert isinstance(strikes, list)
        # Should be close to requested count (may vary due to rounding)
        assert abs(len(strikes) - count) <= 5

    def test_determine_strike_increment_nifty(self):
        """Test strike increment determination for NIFTY."""
        increment = self.generator._determine_strike_increment("NIFTY", 19850)
        assert increment == 50

    def test_determine_strike_increment_banknifty(self):
        """Test strike increment determination for BANKNIFTY."""
        increment = self.generator._determine_strike_increment("BANKNIFTY", 45350)
        assert increment == 100

    def test_determine_strike_increment_finnifty(self):
        """Test strike increment determination for FINNIFTY."""
        increment = self.generator._determine_strike_increment("FINNIFTY", 19500)
        assert increment == 50

    def test_determine_strike_increment_stock_very_high_price(self):
        """Test strike increment for very high-priced stock."""
        increment = self.generator._determine_strike_increment("MRF", 95000)
        # Very high-priced stocks should have large increments
        assert increment >= 500

    def test_determine_strike_increment_stock_medium_price(self):
        """Test strike increment for medium-priced stock."""
        increment = self.generator._determine_strike_increment("RELIANCE", 2500)
        # Medium-priced stocks should have moderate increments
        assert 10 <= increment <= 100

    def test_determine_strike_increment_stock_low_price(self):
        """Test strike increment for low-priced stock."""
        increment = self.generator._determine_strike_increment("TESTSTOCK", 150)
        # Low-priced stocks should have small increments
        assert 1 <= increment <= 10

    def test_get_atm_strike_nifty(self):
        """Test ATM strike calculation for NIFTY."""
        current_price = 19847.5
        atm_strike = self.generator.get_atm_strike("NIFTY", current_price)
        
        # Should round to nearest 50
        expected_atm = round(current_price / 50) * 50
        assert atm_strike == expected_atm

    def test_get_atm_strike_stock(self):
        """Test ATM strike calculation for stock."""
        current_price = 2547.8
        atm_strike = self.generator.get_atm_strike("RELIANCE", current_price)
        
        increment = self.generator._determine_strike_increment("RELIANCE", current_price)
        expected_atm = round(current_price / increment) * increment
        assert atm_strike == expected_atm

    def test_get_otm_strikes_call(self):
        """Test OTM strikes generation for call options."""
        current_price = 2500.0
        count = 5
        
        otm_strikes = self.generator.get_otm_strikes(
            "RELIANCE", current_price, option_type="call", count=count
        )
        
        assert isinstance(otm_strikes, list)
        assert len(otm_strikes) <= count
        
        # For calls, OTM strikes should be above current price
        for strike in otm_strikes:
            assert strike > current_price

    def test_get_otm_strikes_put(self):
        """Test OTM strikes generation for put options."""
        current_price = 2500.0
        count = 5
        
        otm_strikes = self.generator.get_otm_strikes(
            "RELIANCE", current_price, option_type="put", count=count
        )
        
        assert isinstance(otm_strikes, list)
        assert len(otm_strikes) <= count
        
        # For puts, OTM strikes should be below current price
        for strike in otm_strikes:
            assert strike < current_price

    def test_get_itm_strikes_call(self):
        """Test ITM strikes generation for call options."""
        current_price = 2500.0
        count = 5
        
        itm_strikes = self.generator.get_itm_strikes(
            "RELIANCE", current_price, option_type="call", count=count
        )
        
        assert isinstance(itm_strikes, list)
        assert len(itm_strikes) <= count
        
        # For calls, ITM strikes should be below current price
        for strike in itm_strikes:
            assert strike < current_price

    def test_get_itm_strikes_put(self):
        """Test ITM strikes generation for put options."""
        current_price = 2500.0
        count = 5
        
        itm_strikes = self.generator.get_itm_strikes(
            "RELIANCE", current_price, option_type="put", count=count
        )
        
        assert isinstance(itm_strikes, list)
        assert len(itm_strikes) <= count
        
        # For puts, ITM strikes should be above current price
        for strike in itm_strikes:
            assert strike > current_price

    def test_invalid_option_type(self):
        """Test handling of invalid option type."""
        current_price = 2500.0
        
        with pytest.raises(ValueError):
            self.generator.get_otm_strikes(
                "RELIANCE", current_price, option_type="invalid", count=5
            )

    def test_edge_case_very_low_price(self):
        """Test edge case with very low stock price."""
        very_low_price = 5.0
        
        strikes = self.generator.get_typical_strikes("PENNYSTOCK", very_low_price)
        
        assert isinstance(strikes, list)
        assert len(strikes) > 0
        
        # Should handle low prices gracefully
        assert all(strike > 0 for strike in strikes)

    def test_edge_case_very_high_price(self):
        """Test edge case with very high stock price."""
        very_high_price = 150000.0  # Like BRK.A equivalent
        
        strikes = self.generator.get_typical_strikes("VERYEXPENSIVE", very_high_price)
        
        assert isinstance(strikes, list)
        assert len(strikes) > 0
        
        # Should handle high prices gracefully
        assert all(strike > 0 for strike in strikes)

    def test_zero_or_negative_price(self):
        """Test handling of invalid prices."""
        with pytest.raises(ValueError):
            self.generator.get_typical_strikes("INVALID", 0)
        
        with pytest.raises(ValueError):
            self.generator.get_typical_strikes("INVALID", -100)

    def test_symmetrical_strikes(self):
        """Test that strikes are reasonably symmetrical around current price."""
        current_price = 2500.0
        
        strikes = self.generator.get_typical_strikes(
            "RELIANCE", current_price, range_percent=20
        )
        
        # Find ATM strike
        atm_strike = self.generator.get_atm_strike("RELIANCE", current_price)
        
        # Count strikes above and below ATM
        above_atm = [s for s in strikes if s > atm_strike]
        below_atm = [s for s in strikes if s < atm_strike]
        
        # Should have roughly equal number above and below (within 2)
        assert abs(len(above_atm) - len(below_atm)) <= 2

    def test_sorted_strikes(self):
        """Test that returned strikes are sorted."""
        current_price = 2500.0
        
        strikes = self.generator.get_typical_strikes("RELIANCE", current_price)
        
        # Should be sorted in ascending order
        assert strikes == sorted(strikes)

    def test_unique_strikes(self):
        """Test that returned strikes are unique."""
        current_price = 2500.0
        
        strikes = self.generator.get_typical_strikes("RELIANCE", current_price)
        
        # Should have no duplicates
        assert len(strikes) == len(set(strikes))

    def test_reasonable_strike_range(self):
        """Test that strike range is reasonable."""
        current_price = 2500.0
        
        strikes = self.generator.get_typical_strikes(
            "RELIANCE", current_price, range_percent=15
        )
        
        min_strike = min(strikes)
        max_strike = max(strikes)
        
        # Range should be reasonable (not too narrow or too wide)
        strike_range = max_strike - min_strike
        expected_range = current_price * 0.3  # Approximately 30% range
        
        assert strike_range > expected_range * 0.5  # At least 15% range
        assert strike_range < expected_range * 2.0  # Not more than 60% range

    def test_consistent_increments(self):
        """Test that strikes follow consistent increments."""
        current_price = 2500.0
        
        strikes = self.generator.get_typical_strikes("RELIANCE", current_price)
        
        if len(strikes) > 1:
            # Calculate differences between consecutive strikes
            differences = [strikes[i+1] - strikes[i] for i in range(len(strikes)-1)]
            
            # All differences should be the same (consistent increment)
            expected_increment = self.generator._determine_strike_increment("RELIANCE", current_price)
            
            for diff in differences:
                assert diff == expected_increment

    def test_performance_with_large_range(self):
        """Test performance with large range percentage."""
        current_price = 2500.0
        
        # This should complete quickly even with large range
        strikes = self.generator.get_typical_strikes(
            "RELIANCE", current_price, range_percent=50, count=100
        )
        
        assert isinstance(strikes, list)
        assert len(strikes) > 0

    def test_different_symbols_different_increments(self):
        """Test that different symbols get appropriate increments."""
        # Test various symbols and price points
        test_cases = [
            ("NIFTY", 19850, 50),
            ("BANKNIFTY", 45350, 100),
            ("RELIANCE", 2500, None),  # Will be calculated
            ("PENNYSTCK", 50, None)    # Will be calculated
        ]
        
        for symbol, price, expected_increment in test_cases:
            increment = self.generator._determine_strike_increment(symbol, price)
            
            if expected_increment:
                assert increment == expected_increment
            else:
                assert increment > 0  # Should be some positive increment