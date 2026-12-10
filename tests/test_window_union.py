"""Behavioral tests for window_union.merged, standard library only."""

import itertools
from pathlib import Path
import random
import sys
import time
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from window_union import merged  # noqa: E402

EDGE = 10**12


def grid_oracle(windows):
    """Independent reference: mark covered unit cells, then read off the runs."""
    covered = set()
    for start, end in windows:
        if end < start:
            raise ValueError("reversed")
        covered.update(range(start, end))
    runs = []
    for cell in sorted(covered):
        if runs and runs[-1][1] == cell:
            runs[-1] = (runs[-1][0], cell + 1)
        else:
            runs.append((cell, cell + 1))
    return runs


class ExamplesTests(unittest.TestCase):
    def test_issue_example(self):
        self.assertEqual(merged([(4, 8), (1, 4), (2, 3), (9, 9)]), [(1, 8)])

    def test_empty(self):
        self.assertEqual(merged([]), [])

    def test_disjoint_sorted_output(self):
        self.assertEqual(merged([(10, 12), (0, 2), (5, 6)]), [(0, 2), (5, 6), (10, 12)])

    def test_touching_coalesce_but_gap_of_one_does_not(self):
        self.assertEqual(merged([(0, 1), (1, 2)]), [(0, 2)])
        self.assertEqual(merged([(0, 1), (2, 3)]), [(0, 1), (2, 3)])

    def test_nested_and_duplicate(self):
        self.assertEqual(merged([(0, 10), (2, 3), (0, 10), (9, 10)]), [(0, 10)])

    def test_chain_through_a_long_window(self):
        self.assertEqual(merged([(5, 6), (0, 3), (2, 7), (7, 8)]), [(0, 8)])

    def test_negative_coordinates(self):
        self.assertEqual(merged([(-5, -2), (-3, 1)]), [(-5, 1)])


class ZeroWidthTests(unittest.TestCase):
    def test_only_zero_width(self):
        self.assertEqual(merged([(3, 3), (3, 3), (0, 0)]), [])

    def test_zero_width_does_not_bridge_or_extend(self):
        self.assertEqual(merged([(0, 1), (2, 2), (3, 4)]), [(0, 1), (3, 4)])
        self.assertEqual(merged([(0, 5), (7, 7)]), [(0, 5)])


class ValidationTests(unittest.TestCase):
    def test_reversed_raises(self):
        for bad in ([(2, 1)], [(0, 1), (5, 4)], [(5, 4), (0, 1)]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    merged(bad)

    def test_reversed_raises_even_after_valid_and_zero_width(self):
        with self.assertRaises(ValueError):
            merged([(0, 1), (3, 3), (9, 8)])

    def test_malformed_entries_raise_value_error(self):
        for bad in ([(1,)], [(1, 2, 3)], [5]):
            with self.subTest(bad=bad):
                with self.assertRaises(ValueError):
                    merged(bad)


class ImmutabilityTests(unittest.TestCase):
    def test_input_list_and_pairs_unchanged(self):
        data = [[4, 8], [1, 4], [2, 3], [9, 9]]
        snapshot = [list(w) for w in data]
        merged(data)
        self.assertEqual(data, snapshot)

    def test_input_order_unchanged(self):
        data = [(4, 8), (1, 4)]
        merged(data)
        self.assertEqual(data, [(4, 8), (1, 4)])

    def test_failed_call_does_not_mutate(self):
        data = [(4, 8), (9, 1), (0, 1)]
        snapshot = list(data)
        with self.assertRaises(ValueError):
            merged(data)
        self.assertEqual(data, snapshot)

    def test_accepts_any_iterable_and_returns_new_list(self):
        self.assertEqual(merged(iter([(0, 1), (1, 2)])), [(0, 2)])
        data = [(0, 1)]
        out = merged(data)
        self.assertIsNot(out, data)

    def test_output_is_tuples(self):
        self.assertEqual(merged([[0, 1], [1, 2]]), [(0, 2)])


class OracleTests(unittest.TestCase):
    def test_exhaustive_small_grid(self):
        """Every list of up to 3 windows on a 0..4 grid, including reversed and zero-width."""
        pairs = list(itertools.product(range(5), repeat=2))
        for count in range(4):
            for combo in itertools.product(pairs, repeat=count):
                with self.subTest(combo=combo):
                    try:
                        expected = grid_oracle(combo)
                    except ValueError:
                        with self.assertRaises(ValueError):
                            merged(list(combo))
                    else:
                        self.assertEqual(merged(list(combo)), expected)

    def test_random_against_oracle(self):
        rng = random.Random(20261210)
        for _ in range(500):
            windows = []
            for _ in range(rng.randint(0, 12)):
                start = rng.randint(-15, 15)
                windows.append((start, start + rng.randint(0, 8)))
            rng.shuffle(windows)
            result = merged(windows)
            self.assertEqual(result, grid_oracle(windows), windows)
            for (_, prev_end), (next_start, _) in zip(result, result[1:]):
                self.assertLess(prev_end, next_start)
            self.assertTrue(all(s < e for s, e in result))


class SparseEndpointTests(unittest.TestCase):
    def test_huge_endpoints_do_not_expand_the_axis(self):
        started = time.monotonic()
        windows = [(-EDGE, -EDGE + 5), (EDGE - 5, EDGE), (-EDGE + 5, 0), (0, EDGE - 5)]
        self.assertEqual(merged(windows), [(-EDGE, EDGE)])
        self.assertEqual(merged([(0, 1), (EDGE, EDGE + 1)]), [(0, 1), (EDGE, EDGE + 1)])
        self.assertLess(time.monotonic() - started, 1.0)

    def test_many_sparse_windows(self):
        windows = [(i * EDGE, i * EDGE + 1) for i in range(1000, 0, -1)]
        self.assertEqual(len(merged(windows)), 1000)


if __name__ == "__main__":
    unittest.main()
