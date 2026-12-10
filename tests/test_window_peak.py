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
    """Independent reference: count the active windows in every unit cell and take the maximum."""
    if any(end < start for start, end in windows):
        raise ValueError("reversed")
    cells = {cell for start, end in windows for cell in range(start, end)}
    return max((sum(start <= cell < end for start, end in windows) for cell in cells), default=0)


class ExamplesTests(unittest.TestCase):
    def test_issue_examples(self):
        self.assertEqual(peak([(0, 2), (2, 4), (1, 3), (2, 2)]), 2)
        self.assertEqual(peak([]), 0)

    def test_single_window(self):
        self.assertEqual(peak([(5, 9)]), 1)

    def test_nested_windows_stack(self):
        self.assertEqual(peak([(0, 10), (1, 9), (2, 8), (3, 7)]), 4)

    def test_duplicates_count_separately(self):
        self.assertEqual(peak([(1, 3)] * 5), 5)

    def test_negative_coordinates(self):
        self.assertEqual(peak([(-5, -1), (-3, 0), (-2, -1)]), 3)


class BoundaryTests(unittest.TestCase):
    def test_touching_windows_do_not_overlap(self):
        self.assertEqual(peak([(0, 1), (1, 2), (2, 3)]), 1)
        self.assertEqual(peak([(0, 2), (2, 4), (2, 4)]), 2)

    def test_one_unit_of_overlap_counts(self):
        self.assertEqual(peak([(0, 2), (1, 3)]), 2)

    def test_zero_width_windows_are_never_active(self):
        self.assertEqual(peak([(3, 3)]), 0)
        self.assertEqual(peak([(3, 3), (3, 3), (0, 0)]), 0)
        self.assertEqual(peak([(0, 5), (2, 2), (2, 2)]), 1)

    def test_zero_width_at_an_edge_does_not_count(self):
        self.assertEqual(peak([(0, 2), (2, 2), (2, 4)]), 1)

    def test_peak_late_after_early_dip(self):
        self.assertEqual(peak([(0, 1), (5, 9), (6, 9), (7, 9), (8, 9)]), 4)


class ValidationTests(unittest.TestCase):
    def test_reversed_window_raises(self):
        for bad in ([(2, 1)], [(0, 1), (5, 4)], [(5, 4), (0, 1)]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    peak(bad)

    def test_reversed_raises_even_after_valid_and_zero_width(self):
        with self.assertRaises(ValueError):
            peak([(0, 1), (3, 3), (9, 8)])

    def test_malformed_entries_raise_value_error(self):
        for bad in ([(1,)], [(1, 2, 3)], [5]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    peak(bad)


class NoMutationTests(unittest.TestCase):
    def test_input_list_unchanged(self):
        windows = [(2, 4), (0, 2), (1, 3), (2, 2)]
        snapshot = list(windows)
        peak(windows)
        self.assertEqual(windows, snapshot)

    def test_list_pairs_unchanged(self):
        windows = [[2, 4], [0, 3]]
        self.assertEqual(peak(windows), 2)
        self.assertEqual(windows, [[2, 4], [0, 3]])

    def test_failed_call_does_not_mutate(self):
        windows = [(0, 1), (3, 2)]
        with self.assertRaises(ValueError):
            peak(windows)
        self.assertEqual(windows, [(0, 1), (3, 2)])

    def test_generator_input_is_accepted(self):
        self.assertEqual(peak(w for w in [(0, 2), (1, 3)]), 2)


class OracleTests(unittest.TestCase):
    def test_exhaustive_small_cases(self):
        coords = range(-1, 4)
        intervals = [(a, b) for a in coords for b in coords if a <= b]
        checked = 0
        for count in range(4):
            for windows in itertools.product(intervals, repeat=count):
                with self.subTest(windows=windows):
                    self.assertEqual(peak(list(windows)), grid_oracle(windows))
                checked += 1
        self.assertGreater(checked, 3000)

    def test_seeded_random_cases(self):
        rng = random.Random(20261210)
        for _ in range(2000):
            windows = []
            for _ in range(rng.randint(0, 12)):
                start = rng.randint(-15, 15)
                windows.append((start, start + rng.randint(0, 10)))
            with self.subTest(windows=windows):
                self.assertEqual(peak(windows), grid_oracle(windows))


class SparseEndpointTests(unittest.TestCase):
    def test_huge_endpoints_are_not_expanded(self):
        began = time.perf_counter()
        self.assertEqual(peak([(-EDGE, EDGE), (EDGE - 1, EDGE), (0, EDGE), (EDGE, EDGE + 5)]), 3)
        self.assertEqual(peak([(-EDGE, -EDGE + 1), (EDGE - 1, EDGE)]), 1)
        self.assertLess(time.perf_counter() - began, 1.0)

    def test_many_windows_on_a_huge_axis(self):
        windows = [(i * 10**9, EDGE) for i in range(-1000, 1000)]
        began = time.perf_counter()
        self.assertEqual(peak(windows), 2000)
        self.assertLess(time.perf_counter() - began, 1.0)


if __name__ == "__main__":
    unittest.main()
