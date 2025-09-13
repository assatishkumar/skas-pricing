#!/usr/bin/env python3
"""
Convenience script to run the NSE Options Pricing CLI

This script provides a shorthand way to run the CLI without having to use 
the full module syntax. Instead of:
    python -m nse_options.cli <command> <args>

You can use:
    python run.py <command> <args>
"""

import sys
from nse_options.cli import main

if __name__ == "__main__":
    main()