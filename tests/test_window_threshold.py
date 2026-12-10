"""Behavioral tests for window_threshold.duration_at_least, standard library only."""

import itertools
from pathlib import Path
import random
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from window_threshold import duration_at_least  # noqa: E402

EDGE = 10**12


def grid_oracle(windows, k):
    """Independent reference: count the unit cells covered by at least k windows."""
    if k < 1 or any(end < start for start, end in windows):
        raise ValueError("invalid")
    cells = {cell for start, end in windows for cell in range(start, end)}
    return sum(1 for cell in cells if sum(start <= cell < end for start, end in windows) >= k)


class ExamplesTests(unittest.TestCase):
    def test_issue_examples(self):
        self.assertEqual(duration_at_least([(-2, 2), (0, 4), (0, 2)], 2), 2)
        self.assertEqual(duration_at_least([], 1), 0)

    def test_k_one_is_union_length(self):
        self.assertEqual(duration_at_least([(0, 3), (2, 5), (7, 8)], 1), 6)

    def test_k_above_any_overlap_gives_zero(self):
        self.assertEqual(duration_at_least([(0, 3), (2, 5)], 3), 0)

    def test_duplicates_count_separately(self):
        self.assertEqual(duration_at_least([(1, 4)] * 3, 3), 3)
        self.assertEqual(duration_at_least([(1, 4)] * 3, 4), 0)

    def test_negative_endpoints(self):
        self.assertEqual(duration_at_least([(-10, -2), (-6, 0), (-4, -3)], 2), 4)
        self.assertEqual(duration_at_least([(-10, -2), (-6, 0), (-4, -3)], 3), 1)


class BoundaryTests(unittest.TestCase):
    def test_touching_windows_do_not_overlap(self):
        self.assertEqual(duration_at_least([(0, 2), (2, 4)], 2), 0)
        self.assertEqual(duration_at_least([(0, 2), (2, 4)], 1), 4)

    def test_one_unit_of_overlap(self):
        self.assertEqual(duration_at_least([(0, 2), (1, 3)], 2), 1)

    def test_zero_width_windows_never_count(self):
        self.assertEqual(duration_at_least([(3, 3)], 1), 0)
        self.assertEqual(duration_at_least([(0, 5), (2, 2), (2, 2)], 2), 0)

    def test_disjoint_stretches_above_threshold_add_up(self):
        windows = [(0, 3), (1, 2), (10, 14), (11, 13), (20, 21)]
        self.assertEqual(duration_at_least(windows, 2), 3)


class ValidationTests(unittest.TestCase):
    def test_nonpositive_k_raises(self):
        for k in (0, -1, -EDGE):
            with self.subTest(k=k):
                with self.assertRaises(ValueError):
                    duration_at_least([(0, 1)], k)
                with self.assertRaises(ValueError):
                    duration_at_least([], k)

    def test_non_integer_k_raises(self):
        for k in (1.5, 2.0, "2", None):
            with self.subTest(k=k):
                with self.assertRaises(ValueError):
                    duration_at_least([(0, 1)], k)

    def test_reversed_window_raises(self):
        for bad in ([(2, 1)], [(0, 1), (5, 4)], [(5, 4), (0, 1)]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    duration_at_least(bad, 1)

    def test_reversed_raises_even_when_k_is_unreachable(self):
        with self.assertRaises(ValueError):
            duration_at_least([(0, 1), (3, 3), (9, 8)], 50)

    def test_malformed_entries_raise_value_error(self):
        for bad in ([(1,)], [(1, 2, 3)], [5]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    duration_at_least(bad, 1)


class NoMutationTests(unittest.TestCase):
    def test_input_list_unchanged(self):
        windows = [(0, 4), (-2, 2), (0, 2), (1, 1)]
        snapshot = list(windows)
        duration_at_least(windows, 2)
        self.assertEqual(windows, snapshot)

    def test_list_pairs_unchanged(self):
        windows = [[0, 4], [-2, 2]]
        self.assertEqual(duration_at_least(windows, 2), 2)
        self.assertEqual(windows, [[0, 4], [-2, 2]])

    def test_failed_call_does_not_mutate(self):
        windows = [(0, 1), (3, 2)]
        with self.assertRaises(ValueError):
            duration_at_least(windows, 1)
        self.assertEqual(windows, [(0, 1), (3, 2)])

    def test_generator_input_is_accepted(self):
        self.assertEqual(duration_at_least((w for w in [(0, 2), (1, 3)]), 2), 1)


class OracleTests(unittest.TestCase):
    def test_exhaustive_small_cases(self):
        coords = range(-1, 4)
        intervals = [(a, b) for a in coords for b in coords if a <= b]
        checked = 0
        for count in range(4):
            for windows in itertools.product(intervals, repeat=count):
                for k in (1, 2, 3):
                    with self.subTest(windows=windows, k=k):
                        self.assertEqual(duration_at_least(list(windows), k), grid_oracle(windows, k))
                    checked += 1
        self.assertGreater(checked, 10000)

    def test_seeded_random_cases(self):
        rng = random.Random(20261210)
        for _ in range(2000):
            windows = []
            for _ in range(rng.randint(0, 12)):
                start = rng.randint(-15, 15)
                windows.append((start, start + rng.randint(0, 10)))
            k = rng.randint(1, 5)
            with self.subTest(windows=windows, k=k):
                self.assertEqual(duration_at_least(windows, k), grid_oracle(windows, k))


class SparseEndpointTests(unittest.TestCase):
    def test_huge_endpoints_are_not_expanded(self):
        began = time.perf_counter()
        self.assertEqual(duration_at_least([(-EDGE, EDGE)] * 2, 2), 2 * EDGE)
        self.assertEqual(duration_at_least([(-EDGE, EDGE), (0, EDGE + 9)], 2), EDGE)
        self.assertEqual(duration_at_least([(-EDGE, EDGE), (0, EDGE + 9)], 1), 2 * EDGE + 9)
        self.assertLess(time.perf_counter() - began, 1.0)

    def test_many_windows_on_a_huge_axis(self):
        windows = [(i * 10**9, EDGE) for i in range(-1000, 1000)]
        began = time.perf_counter()
        self.assertEqual(duration_at_least(windows, 2000), EDGE - 999 * 10**9)
        self.assertLess(time.perf_counter() - began, 1.0)


if __name__ == "__main__":
    unittest.main()
