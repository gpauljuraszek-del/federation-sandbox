"""Total time covered by at least ``k`` half-open windows at once.

A window is a ``(start, end)`` pair meaning ``start <= t < end``.
"""

import operator


def duration_at_least(windows, k):
    """Return the total length of time during which at least ``k`` windows are active.

    Windows are half-open, may have negative endpoints and may repeat; each
    copy counts. Zero-width windows are never active. ``k`` must be a positive
    integer: zero, negative or non-integer ``k`` raises ``ValueError``. A
    reversed window (``end < start``) or a malformed entry also raises
    ``ValueError``; every entry is validated before anything is returned. The
    input is never modified.

    Runs in O(n log n) in the number of windows, never in the length of the
    time axis, so sparse endpoints such as 10**12 are cheap.
    """
    try:
        k = operator.index(k)
    except TypeError:
        raise ValueError(f"k must be a positive integer: {k!r}") from None
    if k < 1:
        raise ValueError(f"k must be a positive integer: {k!r}")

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

    events.sort()
    total = 0
    active = 0
    previous = None
    for time, delta in events:
        if active >= k:
            total += time - previous
        active += delta
        previous = time
    return total
