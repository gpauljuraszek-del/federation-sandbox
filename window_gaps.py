"""Uncovered time inside a requested half-open window.

A window is a ``(start, end)`` pair meaning ``start <= t < end``.
"""


def _pair(value, what):
    try:
        start, end = value
    except (TypeError, ValueError):
        raise ValueError(f"{what} must be a (start, end) pair: {value!r}") from None
    if end < start:
        raise ValueError(f"reversed {what}: {value!r}")
    return start, end


def gaps(windows, bounds):
    """Return the sorted, disjoint half-open intervals inside ``bounds`` that no window covers.

    Every window is clipped to ``bounds``; zero-width windows cover nothing.
    Empty bounds (``start == end``) give an empty list. A reversed window or
    reversed bounds (``end < start``), or a malformed entry, raises
    ``ValueError``; every entry is validated before anything is returned. The
    input is never modified.

    Runs in O(n log n) in the number of windows, never in the length of the
    time axis, so sparse endpoints such as 10**12 are cheap.
    """
    low, high = _pair(bounds, "bounds")
    clipped = []
    for window in windows:
        start, end = _pair(window, "window")
        start, end = max(start, low), min(end, high)
        if start < end:
            clipped.append((start, end))

    clipped.sort()
    result = []
    cursor = low
    for start, end in clipped:
        if start > cursor:
            result.append((cursor, start))
        if end > cursor:
            cursor = end
    if cursor < high:
        result.append((cursor, high))
    return result
