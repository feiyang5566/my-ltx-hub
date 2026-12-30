#!/usr/bin/env python
"""统一入口：python run.py <init|sync|serve|export|stats> [options]"""
import sys

from ltx_catalog.cli import main

if __name__ == "__main__":
    sys.exit(main())
