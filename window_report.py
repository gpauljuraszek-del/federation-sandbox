"""Report all four window measurements as JSON.

Usage::

    echo '{"windows": [[0, 2], [1, 3]], "bounds": [0, 4], "k": 2}' | python3 window_report.py

Reads one JSON object from stdin with ``windows`` (a list of ``[start, end]``
integer pairs), ``bounds`` (one ``[start, end]`` integer pair) and ``k`` (a
positive integer). Writes one JSON object to stdout::

    {"merged": [[0, 3]], "gaps": [[3, 4]], "peak": 2, "duration_at_least": 1}

``merged``, ``peak`` and ``duration_at_least`` measure the windows as given;
only ``gaps`` uses ``bounds``. Windows are half-open (``start <= t < end``).

Any invalid input (bad JSON, a missing key, a non-integer value, a reversed
window or bounds, or ``k`` below 1) prints a message to stderr and exits with
status 2 without writing anything to stdout. Extra keys are ignored.
"""

import json
import sys

from window_gaps import gaps
from window_peak import peak
from window_threshold import duration_at_least
from window_union import merged

USAGE_ERROR = 2


def _integer(value, what):
    # JSON true/false load as bool, a subclass of int; floats include NaN and 1.0.
    if isinstance(value, bool) or not isinstance(value, int):
        raise ValueError(f"{what} must be an integer: {value!r}")
    return value


def _pair(value, what):
    if not isinstance(value, list) or len(value) != 2:
        raise ValueError(f"{what} must be a [start, end] pair: {value!r}")
    start = _integer(value[0], f"{what} start")
    end = _integer(value[1], f"{what} end")
    if end < start:
        raise ValueError(f"reversed {what}: {value!r}")
    return start, end


def parse(text):
    """Turn the JSON request text into ``(windows, bounds, k)`` or raise ValueError."""
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as exc:
        raise ValueError(f"input is not valid JSON: {exc}") from None
    if not isinstance(data, dict):
        raise ValueError("input must be a JSON object")
    missing = [key for key in ("windows", "bounds", "k") if key not in data]
    if missing:
        raise ValueError(f"missing key(s): {', '.join(missing)}")
    if not isinstance(data["windows"], list):
        raise ValueError("windows must be a list of [start, end] pairs")
    windows = [_pair(window, "window") for window in data["windows"]]
    bounds = _pair(data["bounds"], "bounds")
    k = _integer(data["k"], "k")
    if k < 1:
        raise ValueError(f"k must be a positive integer: {k!r}")
    return windows, bounds, k


def report(windows, bounds, k):
    """Return the report dictionary for already-validated inputs."""
    return {
        "merged": [list(window) for window in merged(windows)],
        "gaps": [list(window) for window in gaps(windows, bounds)],
        "peak": peak(windows),
        "duration_at_least": duration_at_least(windows, k),
    }


def main(stdin=None, stdout=None, stderr=None):
    stdin = sys.stdin if stdin is None else stdin
    stdout = sys.stdout if stdout is None else stdout
    stderr = sys.stderr if stderr is None else stderr
    try:
        windows, bounds, k = parse(stdin.read())
        # Build the whole output before writing, so a failure leaves stdout empty.
        output = json.dumps(report(windows, bounds, k))
    except ValueError as exc:
        print(f"window_report: {exc}", file=stderr)
        return USAGE_ERROR
    stdout.write(output + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
