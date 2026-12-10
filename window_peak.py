"""Measure peak concurrent events over half-open integer intervals."""


def peak(windows) -> int:
    """Return the maximum number of half-open intervals [start, end) active simultaneously.

    Zero-width intervals (start == end) are ignored. Reversed intervals (end < start)
    or malformed pairs raise ValueError. The input iterable is never mutated.
    """
    events = []
    for entry in windows:
        try:
            start, end = entry
        except (TypeError, ValueError) as exc:
            raise ValueError(f"Expected a (start, end) pair, got {entry!r}") from exc
        if end < start:
            raise ValueError(f"Reversed interval: ({start!r}, {end!r})")
        if start == end:
            continue
        events.append((start, 1))
        events.append((end, -1))

    if not events:
        return 0

    # Because -1 < 1, sorting by (coord, delta) processes all closing endpoints
    # before opening endpoints at the same instant, matching half-open [start, end).
    events.sort()
    active = 0
    best = 0
    for _, delta in events:
        active += delta
        if active > best:
            best = active
    return best
