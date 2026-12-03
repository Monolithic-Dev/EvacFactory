"""Normalised Levenshtein edit distance for G05 OCR checks."""

from __future__ import annotations


def _levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a:
        return len(b)
    if not b:
        return len(a)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, start=1):
        curr = [i]
        for j, cb in enumerate(b, start=1):
            cost = 0 if ca == cb else 1
            curr.append(min(prev[j] + 1, curr[j - 1] + 1, prev[j - 1] + cost))
        prev = curr
    return prev[-1]


def nled(a: str, b: str) -> float:
    """Return normalised Levenshtein distance in [0.0, 1.0] after casefold/whitespace norm."""
    na = " ".join(a.strip().casefold().split())
    nb = " ".join(b.strip().casefold().split())
    denom = max(len(na), len(nb), 1)
    return _levenshtein(na, nb) / float(denom)
