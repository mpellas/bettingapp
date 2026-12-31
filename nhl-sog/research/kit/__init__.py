"""Shared research kit for the NHL shots model: one way to load data, score rules and features, and count tests.

Run from nhl-sog/:  python3 -m research.kit.selftest      (checks the kit reproduces known results)
Use:                from research.kit import data, stats, wf, ledger
See research/kit/README.md for recipes and rules.
"""
from . import data, stats, wf, ledger  # noqa: F401
