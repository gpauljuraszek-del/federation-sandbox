"""Union of half-open integer time windows.

A window is a ``(start, end)`` pair meaning ``start <= t < end``.
"""


def merged(windows):
    """Return sorted, disjoint, non-touching half-open windows covering the same time.

    Overlapping and touching windows are coalesced, zero-width windows are
    ignored, and the input is never modified. A reversed window (``end < start``)
    or a malformed entry raises ``ValueError``; every entry is validated before
    anything is returned.

    Runs in O(n log n) and depends only on the number of windows, never on the
    size of the time axis, so sparse endpoints such as 10**12 are cheap.
    """
    cleaned = []
    for window in windows:
        try:
            start, end = window
        except (TypeError, ValueError):
            raise ValueError(f"window must be a (start, end) pair: {window!r}") from None
        if end < start:
            raise ValueError(f"reversed window: {window!r}")
        if start != end:
            cleaned.append((start, end))

    cleaned.sort()
    result = []
    for start, end in cleaned:
        if result and start <= result[-1][1]:
            if end > result[-1][1]:
                result[-1] = (result[-1][0], end)
        else:
            result.append((start, end))
    return result
