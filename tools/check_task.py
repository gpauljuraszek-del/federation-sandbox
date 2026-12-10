"""Run public pilot acceptance checks from the repository root."""
import argparse
import importlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
NAMES = {2: "window_union", 3: "window_gaps", 4: "window_peak", 5: "window_threshold", 6: "window_report"}
EDGE = 10**12
CASES = {
    2: ("merged", [(([(4, 8), (1, 4), (2, 3), (9, 9)],), [(1, 8)]), (([],), [])]),
    3: ("gaps", [(([(-5, 1), (4, 8), (6, 12)], (0, 10)), [(1, 4)]), (([], (-EDGE, EDGE)), [(-EDGE, EDGE)])]),
    4: ("peak", [(([(0, 2), (2, 4), (1, 3), (2, 2)],), 2), (([],), 0)]),
    5: ("duration_at_least", [(([(-2, 2), (0, 4), (0, 2)], 2), 2), (([(-EDGE, EDGE)] * 2, 2), 2 * EDGE)]),
}


def selected(body, root):
    linked = {int(n) for n in re.findall(r"(?im)^\s*(?:close[sd]?|fix(?:es|ed)?|resolve[sd]?)\s+#(\d+)\b", body or "")}
    return [n for n, name in NAMES.items() if n in linked or (root / (name + ".py")).is_file()]


def check(number):
    path = ROOT / (NAMES[number] + ".py")
    if not path.is_file():
        raise ValueError(f"Missing deliverable for #{number}: {path.name}")
    if number == 6:
        payload = {"windows": [[0, 2], [1, 3]], "bounds": [0, 4], "k": 2}
        expected = {"merged": [[0, 3]], "gaps": [[3, 4]], "peak": 2, "duration_at_least": 1}
        for data, valid in [(json.dumps(payload), True), ("{", False)]:
            result = subprocess.run([sys.executable, str(path)], input=data, text=True, capture_output=True, timeout=5)
            if valid and (result.returncode != 0 or json.loads(result.stdout) != expected):
                raise ValueError("Incorrect JSON report or exit status")
            if not valid and (result.returncode != 2 or result.stdout):
                raise ValueError("Invalid input must exit 2 with empty stdout")
        return
    sys.path.insert(0, str(ROOT))
    symbol, cases = CASES[number]
    function = getattr(importlib.import_module(NAMES[number]), symbol)
    for args, expected in cases:
        original = list(args[0])
        if function(*args) != expected or args[0] != original:
            raise ValueError(f"Failed {symbol}{args!r}; expected {expected!r} and unchanged input")
    invalid = {2: [([(2, 1)],)], 3: [([(2, 1)], (0, 3))], 4: [([(2, 1)],)], 5: [([(2, 1)], 1), ([], 0)]}
    for args in invalid[number]:
        try:
            function(*args)
        except ValueError:
            continue
        raise ValueError(f"Expected ValueError from {symbol}{args!r}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=["ci", *map(str, NAMES)])
    task = parser.parse_args().task
    if task == "ci":
        event = json.loads(Path(os.environ["GITHUB_EVENT_PATH"]).read_text())
        tasks = selected(event["pull_request"].get("body"), ROOT)
        for n in tasks:
            subprocess.run([sys.executable, __file__, str(n)], check=True, timeout=20)
        if not tasks:
            print("Scaffolding only; no pilot product component was tested.")
    else:
        check(int(task))
        print(f"Public cases passed for #{task}")
