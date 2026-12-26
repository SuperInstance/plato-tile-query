"""Make the src-layout package importable when the tests run from a checkout."""
import os
import sys

SRC = os.path.join(os.path.dirname(os.path.abspath(__file__)), "src")

if SRC not in sys.path:
    sys.path.insert(0, SRC)
