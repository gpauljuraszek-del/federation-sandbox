"""Behavioral tests for window_report.py, standard library only.

Run: python3 -m unittest tests.test_window_report -v
"""

import io
import itertools
import json
from pathlib import Path
import random
import subprocess
import sys
import unittest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import window_report  # noqa: E402

SCRIPT = ROOT / "window_report.py"
EDGE = 10**12


def runs(cells):
    """Group a sorted list of integer cells into half-open [start, end] runs."""
    result = []
    for cell in cells:
        if result and result[-1][1] == cell:
            result[-1][1] = cell + 1
        else:
            result.append([cell, cell + 1])
    return result


def grid_oracle(windows, bounds, k):
    """Independent report built by counting every unit cell on a small integer grid."""
    low, high = bounds
    points = [low, high] + [p for window in windows for p in window]
    axis = range(min(points), max(points))
    count = {t: sum(1 for s, e in windows if s <= t < e) for t in axis}
    return {
        "merged": runs([t for t in axis if count[t] > 0]),
        "gaps": runs([t for t in range(low, high) if count[t] == 0]),
        "peak": max(count.values(), default=0),
        "duration_at_least": sum(1 for t in axis if count[t] >= k),
    }


def call(text):
    """Run main() in-process; return (exit status, stdout text, stderr text)."""
    out, err = io.StringIO(), io.StringIO()
    status = window_report.main(io.StringIO(text), out, err)
    return status, out.getvalue(), err.getvalue()


def run_script(text):
    return subprocess.run(
        [sys.executable, str(SCRIPT)], input=text, text=True, capture_output=True, timeout=10, cwd=str(ROOT.parent)
    )


def request(windows, bounds, k):
    return json.dumps({"windows": windows, "bounds": bounds, "k": k})


class ExampleTests(unittest.TestCase):
    def test_issue_example_via_command(self):
        result = run_script(request([[0, 2], [1, 3]], [0, 4], 2))
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(result.stdout), {"merged": [[0, 3]], "gaps": [[3, 4]], "peak": 2, "duration_at_least": 1}
        )
        self.assertEqual(result.stderr, "")

    def test_output_is_one_json_line(self):
        status, out, _ = call(request([[0, 2]], [0, 2], 1))
        self.assertEqual(status, 0)
        self.assertTrue(out.endswith("\n"))
        self.assertEqual(out.count("\n"), 1)

    def test_extra_keys_are_ignored(self):
        payload = {"windows": [[0, 2]], "bounds": [0, 3], "k": 1, "note": "synthetic"}
        status, out, _ = call(json.dumps(payload))
        self.assertEqual(status, 0)
        self.assertEqual(json.loads(out)["gaps"], [[2, 3]])


class BoundaryTests(unittest.TestCase):
    def check(self, windows, bounds, k, expected):
        status, out, err = call(request(windows, bounds, k))
        self.assertEqual(status, 0, err)
        self.assertEqual(json.loads(out), expected)
        self.assertEqual(expected, grid_oracle(windows, bounds, k))

    def test_empty_windows(self):
        self.check([], [0, 5], 1, {"merged": [], "gaps": [[0, 5]], "peak": 0, "duration_at_least": 0})

    def test_zero_width_bounds_have_no_gaps(self):
        self.check([[0, 2]], [7, 7], 1, {"merged": [[0, 2]], "gaps": [], "peak": 1, "duration_at_least": 2})

    def test_touching_windows_merge_but_never_overlap(self):
        self.check([[0, 2], [2, 4]], [0, 4], 2, {"merged": [[0, 4]], "gaps": [], "peak": 1, "duration_at_least": 0})

    def test_zero_width_windows_are_ignored(self):
        self.check([[1, 1], [3, 3]], [0, 4], 1, {"merged": [], "gaps": [[0, 4]], "peak": 0, "duration_at_least": 0})

    def test_windows_outside_bounds_only_affect_other_fields(self):
        self.check(
            [[-5, -1], [8, 9]], [0, 4], 1,
            {"merged": [[-5, -1], [8, 9]], "gaps": [[0, 4]], "peak": 1, "duration_at_least": 5},
        )

    def test_duplicates_count_for_peak_and_threshold(self):
        self.check([[0, 3], [0, 3], [1, 2]], [0, 3], 3, {"merged": [[0, 3]], "gaps": [], "peak": 3, "duration_at_least": 1})


class InvalidInputTests(unittest.TestCase):
    INVALID = {
        "truncated JSON": "{",
        "empty input": "",
        "not an object": "[]",
        "null": "null",
        "missing windows": json.dumps({"bounds": [0, 1], "k": 1}),
        "missing bounds": json.dumps({"windows": [], "k": 1}),
        "missing k": json.dumps({"windows": [], "bounds": [0, 1]}),
        "windows not a list": json.dumps({"windows": {"a": 1}, "bounds": [0, 1], "k": 1}),
        "window too long": request([[0, 1, 2]], [0, 3], 1),
        "window too short": request([[0]], [0, 3], 1),
        "window is a number": request([3], [0, 3], 1),
        "reversed window": request([[2, 1]], [0, 3], 1),
        "reversed bounds": request([[0, 1]], [3, 0], 1),
        "bounds not a pair": request([], 4, 1),
        "float endpoint": request([[0, 1.5]], [0, 3], 1),
        "integral float endpoint": request([[0.0, 1]], [0, 3], 1),
        "bool endpoint": request([[False, True]], [0, 3], 1),
        "string endpoint": request([["0", 1]], [0, 3], 1),
        "NaN endpoint": '{"windows": [[0, NaN]], "bounds": [0, 3], "k": 1}',
        "k zero": request([], [0, 1], 0),
        "k negative": request([], [0, 1], -2),
        "k string": request([], [0, 1], "2"),
        "k bool": request([], [0, 1], True),
        "k float": request([], [0, 1], 2.0),
        "k null": request([], [0, 1], None),
        "trailing garbage": request([], [0, 1], 1) + " x",
    }

    def test_invalid_inputs_exit_2_with_empty_stdout(self):
        for name, text in self.INVALID.items():
            with self.subTest(name=name):
                status, out, err = call(text)
                self.assertEqual(status, 2)
                self.assertEqual(out, "")
                self.assertTrue(err.startswith("window_report: "))

    def test_invalid_inputs_through_the_command(self):
        for name in ("truncated JSON", "reversed window", "k zero", "bool endpoint"):
            with self.subTest(name=name):
                result = run_script(self.INVALID[name])
                self.assertEqual(result.returncode, 2)
                self.assertEqual(result.stdout, "")
                self.assertNotEqual(result.stderr, "")

    def test_late_reversed_window_still_writes_nothing(self):
        windows = [[i, i + 1] for i in range(1000)] + [[5, 4]]
        status, out, _ = call(request(windows, [0, 10], 1))
        self.assertEqual((status, out), (2, ""))


class NoMutationTests(unittest.TestCase):
    def test_report_leaves_inputs_unchanged(self):
        windows = [(4, 8), (1, 4), (2, 3), (9, 9)]
        bounds = (0, 10)
        snapshot = (list(windows), bounds)
        window_report.report(windows, bounds, 2)
        self.assertEqual((windows, bounds), snapshot)

    def test_parse_converts_pairs_to_tuples(self):
        windows, bounds, k = window_report.parse(request([[3, 1 + 3]], [0, 5], 1))
        self.assertEqual((windows, bounds, k), ([(3, 4)], (0, 5), 1))


class OracleTests(unittest.TestCase):
    def test_exhaustive_small_grid(self):
        coords = range(-1, 3)
        intervals = [[a, b] for a in coords for b in coords if a <= b]
        all_bounds = [[0, 0], [-1, 2], [0, 3], [1, 2]]
        checked = 0
        for count in range(3):
            for windows in itertools.product(intervals, repeat=count):
                windows = [list(w) for w in windows]
                for bounds in all_bounds:
                    for k in (1, 2, 3):
                        expected = grid_oracle(windows, bounds, k)
                        self.assertEqual(window_report.report(windows, bounds, k), expected, (windows, bounds, k))
                        checked += 1
        self.assertEqual(checked, (1 + 10 + 100) * 4 * 3)

    def test_seeded_random_through_main(self):
        rng = random.Random(20261210)
        for _ in range(400):
            windows = []
            for _ in range(rng.randint(0, 8)):
                start = rng.randint(-10, 10)
                windows.append([start, rng.randint(start, 12)])
            low = rng.randint(-12, 12)
            bounds = [low, rng.randint(low, 14)]
            k = rng.randint(1, 4)
            status, out, err = call(request(windows, bounds, k))
            self.assertEqual(status, 0, err)
            self.assertEqual(json.loads(out), grid_oracle(windows, bounds, k), (windows, bounds, k))


class SparseEndpointTests(unittest.TestCase):
    def test_sparse_endpoints_through_the_command(self):
        payload = request([[-EDGE, EDGE], [-EDGE, 0], [EDGE - 1, EDGE]], [-EDGE, EDGE + 5], 2)
        result = run_script(payload)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(
            json.loads(result.stdout),
            {
                "merged": [[-EDGE, EDGE]],
                "gaps": [[EDGE, EDGE + 5]],
                "peak": 2,
                "duration_at_least": EDGE + 1,
            },
        )


if __name__ == "__main__":
    unittest.main()
