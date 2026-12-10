"""Behavioral tests for window_gaps.gaps, standard library only."""

import itertools
from pathlib import Path
import random
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from window_gaps import gaps  # noqa: E402

EDGE = 10**12


def grid_oracle(windows, bounds):
    """Independent reference: walk every unit cell in bounds and keep the uncovered runs."""
    low, high = bounds
    if high < low or any(end < start for start, end in windows):
        raise ValueError("reversed")
    runs = []
    for cell in range(low, high):
        if any(start <= cell < end for start, end in windows):
            continue
        if runs and runs[-1][1] == cell:
            runs[-1] = (runs[-1][0], cell + 1)
        else:
            runs.append((cell, cell + 1))
    return runs


class ExamplesTests(unittest.TestCase):
    def test_issue_example(self):
        self.assertEqual(gaps([(-5, 1), (4, 8), (6, 12)], (0, 10)), [(1, 4)])

    def test_no_windows_gives_whole_bounds(self):
        self.assertEqual(gaps([], (0, 5)), [(0, 5)])
        self.assertEqual(gaps([], (-EDGE, EDGE)), [(-EDGE, EDGE)])

    def test_full_cover_gives_nothing(self):
        self.assertEqual(gaps([(-1, 11)], (0, 10)), [])
        self.assertEqual(gaps([(0, 4), (4, 10)], (0, 10)), [])

    def test_unsorted_overlapping_input(self):
        self.assertEqual(gaps([(7, 8), (1, 3), (2, 4)], (0, 10)), [(0, 1), (4, 7), (8, 10)])

    def test_negative_coordinates(self):
        self.assertEqual(gaps([(-8, -6)], (-10, -4)), [(-10, -8), (-6, -4)])


class BoundaryTests(unittest.TestCase):
    def test_empty_bounds_give_empty_list(self):
        self.assertEqual(gaps([], (3, 3)), [])
        self.assertEqual(gaps([(0, 10)], (3, 3)), [])
        self.assertEqual(gaps([(5, 9)], (3, 3)), [])

    def test_windows_outside_bounds_are_clipped_away(self):
        self.assertEqual(gaps([(-5, 0), (10, 15)], (0, 10)), [(0, 10)])

    def test_windows_touching_bounds_from_inside(self):
        self.assertEqual(gaps([(0, 1), (9, 10)], (0, 10)), [(1, 9)])

    def test_gap_of_one_cell_and_touching_windows(self):
        self.assertEqual(gaps([(0, 2), (3, 5)], (0, 5)), [(2, 3)])
        self.assertEqual(gaps([(0, 2), (2, 5)], (0, 5)), [])

    def test_zero_width_windows_cover_nothing(self):
        self.assertEqual(gaps([(2, 2), (5, 5)], (0, 6)), [(0, 6)])
        self.assertEqual(gaps([(0, 2), (2, 2), (4, 6)], (0, 6)), [(2, 4)])

    def test_nested_and_duplicate_windows(self):
        self.assertEqual(gaps([(1, 9), (2, 3), (1, 9)], (0, 10)), [(0, 1), (9, 10)])

    def test_window_inside_but_shorter_than_an_earlier_one(self):
        self.assertEqual(gaps([(0, 6), (1, 2), (7, 8)], (0, 10)), [(6, 7), (8, 10)])


class ValidationTests(unittest.TestCase):
    def test_reversed_window_raises(self):
        for bad in ([(2, 1)], [(0, 1), (5, 4)], [(5, 4), (0, 1)]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    gaps(bad, (0, 3))

    def test_reversed_window_raises_even_outside_or_with_empty_bounds(self):
        with self.assertRaises(ValueError):
            gaps([(50, 40)], (0, 3))
        with self.assertRaises(ValueError):
            gaps([(2, 1)], (5, 5))

    def test_reversed_bounds_raise(self):
        with self.assertRaises(ValueError):
            gaps([], (3, 2))
        with self.assertRaises(ValueError):
            gaps([(0, 1)], (EDGE, -EDGE))

    def test_malformed_entries_raise_value_error(self):
        for bad_windows, bad_bounds in (([(1,)], (0, 3)), ([(1, 2, 3)], (0, 3)), ([5], (0, 3)),
                                        ([], (1,)), ([], 4)):
            with self.subTest(windows=bad_windows, bounds=bad_bounds):
                with self.assertRaises(ValueError):
                    gaps(bad_windows, bad_bounds)


class NoMutationTests(unittest.TestCase):
    def test_input_list_and_bounds_unchanged(self):
        windows = [(6, 12), (-5, 1), (4, 8), (3, 3)]
        snapshot = list(windows)
        bounds = (0, 10)
        gaps(windows, bounds)
        self.assertEqual(windows, snapshot)
        self.assertEqual(bounds, (0, 10))

    def test_list_windows_unchanged(self):
        windows = [[6, 12], [-5, 1]]
        bounds = [0, 10]
        self.assertEqual(gaps(windows, bounds), [(1, 6)])
        self.assertEqual(windows, [[6, 12], [-5, 1]])
        self.assertEqual(bounds, [0, 10])

    def test_generator_input_is_accepted(self):
        self.assertEqual(gaps((w for w in [(1, 2)]), (0, 3)), [(0, 1), (2, 3)])


class OracleTests(unittest.TestCase):
    def test_exhaustive_small_cases(self):
        coords = range(-1, 5)
        intervals = [(a, b) for a in coords for b in coords if a <= b]
        checked = 0
        for count in range(3):
            for windows in itertools.product(intervals, repeat=count):
                for bounds in intervals:
                    with self.subTest(windows=windows, bounds=bounds):
                        self.assertEqual(gaps(list(windows), bounds), grid_oracle(windows, bounds))
                    checked += 1
        self.assertGreater(checked, 9000)

    def test_seeded_random_cases(self):
        rng = random.Random(20261210)
        for _ in range(2000):
            windows = []
            for _ in range(rng.randint(0, 8)):
                start = rng.randint(-15, 15)
                windows.append((start, start + rng.randint(0, 10)))
            low = rng.randint(-20, 20)
            bounds = (low, low + rng.randint(0, 25))
            with self.subTest(windows=windows, bounds=bounds):
                self.assertEqual(gaps(windows, bounds), grid_oracle(windows, bounds))

    def test_output_is_sorted_disjoint_and_inside_bounds(self):
        rng = random.Random(7)
        for _ in range(500):
            windows = [(s, s + rng.randint(0, 6)) for s in (rng.randint(-10, 10) for _ in range(5))]
            bounds = (rng.randint(-12, 0), rng.randint(0, 12))
            result = gaps(windows, bounds)
            for start, end in result:
                self.assertTrue(bounds[0] <= start < end <= bounds[1])
            for (_, end), (start, _) in zip(result, result[1:]):
                self.assertLess(end, start)


class SparseEndpointTests(unittest.TestCase):
    def test_huge_endpoints_are_not_expanded(self):
        began = time.perf_counter()
        result = gaps([(-EDGE, -EDGE + 5), (0, 1), (EDGE - 3, EDGE + 7)], (-EDGE, EDGE))
        self.assertEqual(result, [(-EDGE + 5, 0), (1, EDGE - 3)])
        self.assertEqual(gaps([(-EDGE, EDGE)], (-EDGE, EDGE)), [])
        self.assertEqual(gaps([(5, 6)], (EDGE, EDGE)), [])
        self.assertLess(time.perf_counter() - began, 1.0)

    def test_many_windows_on_a_huge_axis(self):
        windows = [(i * 10**9, i * 10**9 + 1) for i in range(-1000, 1000)]
        began = time.perf_counter()
        result = gaps(windows, (-EDGE, EDGE))
        # The first window starts exactly at -EDGE, so there is no leading gap.
        self.assertEqual(len(result), 2000)
        self.assertEqual(result[0], (-EDGE + 1, -EDGE + 10**9))
        self.assertEqual(result[-1], (999 * 10**9 + 1, EDGE))
        self.assertLess(time.perf_counter() - began, 1.0)


if __name__ == "__main__":
    unittest.main()
