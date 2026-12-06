"""Finite Boolean-signature partitions, independent of records or rendering."""

MAX_WIDTH = 8


def partition_signatures(signatures, *, width):
    """Return ``(pattern, row_indices)`` regions in ascending bit-code order.

    ``signatures`` is a finite iterable of Boolean iterables of exactly ``width``
    entries. The first entry is bit zero. All 2**width regions are returned,
    including empty regions; equal signatures retain distinct source indices
    in source order. Width is an exact integer from 0 through MAX_WIDTH, so the
    complete region list is bounded at 256 entries. Values are never coerced.

    Each input signature is consumed once. Partitioning takes O(rows * width)
    work, plus O(2**width * width) for the complete pattern enumeration. This
    function partitions supplied truth values; it does not evaluate conditions
    or establish their scientific meaning.
    """
    if type(width) is not int or not 0 <= width <= MAX_WIDTH:
        raise ValueError(f"width must be an integer from 0 through {MAX_WIDTH}")
    try:
        source = iter(signatures)
    except TypeError as exc:
        raise ValueError("signatures must be a finite iterable") from exc
    groups = [[] for _ in range(1 << width)]
    for index, signature in enumerate(source):
        try:
            values = tuple(signature)
        except TypeError as exc:
            raise ValueError(f"signature {index} must be a Boolean iterable") from exc
        if len(values) != width or any(type(value) is not bool for value in values):
            raise ValueError(f"signature {index} must contain exactly {width} Boolean values")
        code = 0
        for bit, value in enumerate(values):
            if value:
                code |= 1 << bit
        groups[code].append(index)
    return [(tuple(bool(code & (1 << bit)) for bit in range(width)), indices)
            for code, indices in enumerate(groups)]
