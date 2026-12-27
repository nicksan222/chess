"""Runs the tests that need Blender's Python on the open assembly."""

import unittest
from pathlib import Path

_HARDWARE = Path(__file__).resolve().parents[4]


def run_tests(directory: Path, pattern: str = "*_test.py") -> int:
    """How many tests passed; a failed, skipped or missing test is an error."""
    suite = unittest.defaultTestLoader.discover(
        str(directory), pattern=pattern, top_level_dir=str(_HARDWARE)
    )
    result = unittest.TextTestRunner(verbosity=2).run(suite)
    if not result.wasSuccessful() or result.skipped or not result.testsRun:
        raise RuntimeError("Native CAD tests failed, skipped or were not discovered")
    return result.testsRun
