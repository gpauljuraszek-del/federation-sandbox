"""Peak number of simultaneously active half-open time windows.

A window is a ``(start, end)`` pair meaning ``start <= t < end``.
"""


def peak(windows):
    """Return the largest number of windows active at any single instant.

    Windows are half-open, so one that ends at ``t`` and one that starts at
    ``t`` never overlap. Zero-width windows are never active. An empty input
    gives 0. A reversed window (``end < start``) or a malformed entry raises
    ``ValueError``; every entry is validated before anything is returned. The
    input is never modified.

    Runs in O(n log n) in the number of windows, never in the length of the
    time axis, so sparse endpoints such as 10**12 are cheap.
    """
    events = []
    for window in windows:
        try:
            start, end = window
        except (TypeError, ValueError):
            raise ValueError(f"window must be a (start, end) pair: {window!r}") from None
        if end < start:
            raise ValueError(f"reversed window: {window!r}")
        if start != end:
            events.append((start, 1))
            events.append((end, -1))

    # At equal times -1 sorts before +1, so an ending window is released
    # before a starting one is counted.
    events.sort()
    active = best = 0
    for _, delta in events:
        active += delta
        if active > best:
            best = active
    return best
