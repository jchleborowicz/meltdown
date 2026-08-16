"""Timer ids: `a`, `b`, ... `z`, `aa`, `ab`, ... — shortest first, then alphabetical."""

from __future__ import annotations

import itertools
import string
from collections.abc import Iterable, Iterator

ALPHABET = string.ascii_lowercase


def id_order(timer_id: str) -> tuple[int, str]:
    """Sort key putting shorter ids first, so `z` comes before `aa`."""
    return (len(timer_id), timer_id)


def all_ids() -> Iterator[str]:
    """Every id in order, indefinitely."""
    for width in itertools.count(1):
        for letters in itertools.product(ALPHABET, repeat=width):
            yield "".join(letters)


def next_free_id(used: Iterable[str]) -> str:
    """The lowest id not in `used`, so ids freed by `del` get reused."""
    taken = set(used)
    for candidate in all_ids():
        if candidate not in taken:
            return candidate
    raise AssertionError("unreachable: id generator is infinite")
