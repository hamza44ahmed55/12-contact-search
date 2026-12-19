"""The searches themselves, and what they cost.

Everything here works on the sorted list. A prefix search finds the first name that
could match with a binary search and then walks forward while the names still start
with what was typed. A word search does the same on the list of words. A neighbour
search is the sorted order doing the work: the names either side of where this one
would sit.

Every comparison is counted, so the claim that this is fast is a number the caller
can check against what reading the whole list would have cost.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from contactsearch.index import Contact, ContactError, Index
from contactsearch.names import normalize, words as split


@dataclass
class Counters:
    """How much work one search did, and how much the obvious search would have."""

    comparisons: int = 0
    scanned: int = 0
    linear: int = 0

    def compare(self) -> None:
        self.comparisons += 1

    def walk(self) -> None:
        self.scanned += 1


@dataclass
class Result:
    """What a search found, and what it cost."""

    query: str
    mode: str
    matches: list[Contact] = field(default_factory=list)
    positions: list[int] = field(default_factory=list)
    counters: Counters = field(default_factory=Counters)

    def __len__(self) -> int:
        return len(self.matches)


def _lower_bound(keys: list[str], target: str, counters: Counters) -> int:
    """The first position whose key is not less than target, counted as it goes."""
    low, high = 0, len(keys)
    while low < high:
        middle = (low + high) // 2
        counters.compare()
        if keys[middle] < target:
            low = middle + 1
        else:
            high = middle
    return low


def _need(query: str) -> str:
    key = normalize(query)
    if not key:
        raise ContactError("there is nothing to search for")
    return key


def prefix(index: Index, query: str, limit: int = 20) -> Result:
    """Names that start with what was typed, in order."""
    key = _need(query)
    counters = Counters(linear=len(index))
    keys = index.keys
    start = _lower_bound(keys, key, counters)
    result = Result(query=query, mode="prefix", counters=counters)
    position = start
    while position < len(keys):
        counters.compare()
        if not keys[position].startswith(key):
            break
        counters.walk()
        result.matches.append(index.contacts[position])
        result.positions.append(position)
        position += 1
        if limit and len(result.matches) >= limit:
            break
    return result


def any_word(index: Index, query: str, limit: int = 20) -> Result:
    """Names where one of the words starts with what was typed.

    Typing "ahmed hamza" finds the person saved as "Hamza Ahmed", because the words
    are matched one at a time and the name that matches more of them comes first.
    """
    parts = split(query)
    if not parts:
        raise ContactError("there is nothing to search for")
    counters = Counters(linear=len(index) * len(parts))
    word_keys = index.word_keys
    scored: dict[int, set[str]] = {}
    for part in parts:
        at = _lower_bound(word_keys, part, counters)
        while at < len(word_keys):
            counters.compare()
            if not word_keys[at].startswith(part):
                break
            for position in index.words[word_keys[at]]:
                counters.walk()
                # Count the query words a name matched, not how often: "Ahmed Ahmed"
                # matches one of the two words typed, not both.
                scored.setdefault(position, set()).add(part)
            at += 1
    order = sorted(scored, key=lambda position: (-len(scored[position]), index.contacts[position].key))
    if limit:
        order = order[:limit]
    return Result(query=query, mode="word",
                  matches=[index.contacts[position] for position in order],
                  positions=order, counters=counters)


def near(index: Index, query: str, limit: int = 5) -> Result:
    """The names either side of where this one sits in the sorted list.

    A person who is not in the list still has neighbours, and those neighbours are
    usually the right spelling of the name that was mistyped.
    """
    key = _need(query)
    counters = Counters(linear=len(index))
    keys = index.keys
    at = _lower_bound(keys, key, counters)
    result = Result(query=query, mode="near", counters=counters)
    low = max(0, at - limit)
    high = min(len(keys), at + limit + 1)
    for position in range(low, high):
        counters.walk()
        result.matches.append(index.contacts[position])
        result.positions.append(position)
    return result
