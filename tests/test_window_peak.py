"""Behavioral tests for window_peak.peak, standard library only."""

import itertools
from pathlib import Path
import random
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from window_peak import peak  # noqa: E402

EDGE = 10**12


def grid_oracle(windows):
    """Independent small integer-grid oracle counting active intervals at every cell."""
    validated = []
    for start, end in windows:
        if end < start:
            raise ValueError("reversed")
        if start < end:
            validated.append((start, end))
    if not validated:
        return 0
    lo = min(s for s, _ in validated)
    hi = max(e for _, e in validated)
    return max(sum(1 for s, e in validated if s <= cell < e) for cell in range(lo, hi))


class ExamplesTests(unittest.TestCase):
    def test_issue_example(self):
        self.assertEqual(peak([(0, 2), (2, 4), (1, 3), (2, 2)]), 2)
        self.assertEqual(peak([]), 0)

    def test_touching_intervals_do_not_overlap(self):
        self.assertEqual(peak([(0, 2), (2, 4), (4, 6)]), 1)

    def test_duplicate_and_negative_intervals(self):
        self.assertEqual(peak([(-5, -1), (-5, -1), (-3, 0)]), 3)


class ZeroWidthAndValidationTests(unittest.TestCase):
    def test_only_zero_width_returns_zero(self):
        self.assertEqual(peak([(0, 0), (5, 5), (-3, -3)]), 0)

    def test_zero_width_does_not_inflate_peak(self):
        self.assertEqual(peak([(0, 4), (2, 2), (2, 2), (2, 2)]), 1)

    def test_reversed_interval_raises_value_error(self):
        for bad in ([(2, 1)], [(0, 2), (5, 4)], [(0, 0), (1, 0)]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    peak(bad)

    def test_malformed_entries_raise_value_error(self):
        for bad in ([(1,)], [(1, 2, 3)], [42]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    peak(bad)


class ImmutabilityTests(unittest.TestCase):
    def test_input_list_and_nested_lists_unchanged(self):
        windows = [[4, 8], [1, 4], [2, 3], [9, 9]]
        snapshot = [list(w) for w in windows]
        self.assertEqual(peak(windows), 2)
        self.assertEqual(windows, snapshot)

    def test_generator_input_accepted(self):
        self.assertEqual(peak((x, x + 2) for x in range(3)), 2)


class OracleAndSparseTests(unittest.TestCase):
    def test_exhaustive_small_grid(self):
        coords = range(-1, 4)
        intervals = [(a, b) for a in coords for b in coords if a <= b]
        for count in range(4):
            for windows in itertools.product(intervals, repeat=count):
                with self.subTest(windows=windows):
                    self.assertEqual(peak(windows), grid_oracle(windows))

    def test_seeded_random_against_oracle(self):
        rng = random.Random(20261210)
        for _ in range(500):
            ws = []
            for _ in range(rng.randint(0, 10)):
                s = rng.randint(-12, 12)
                e = rng.randint(s, 15)
                ws.append((s, e))
            self.assertEqual(peak(ws), grid_oracle(ws))

    def test_sparse_endpoints_do_not_expand_axis(self):
        t0 = time.perf_counter()
        ws = [(-EDGE, EDGE), (-EDGE + 1, 0), (0, EDGE - 1), (EDGE, EDGE)]
        self.assertEqual(peak(ws), 2)
        elapsed = time.perf_counter() - t0
        self.assertLess(elapsed, 0.5)


if __name__ == "__main__":
    unittest.main()
