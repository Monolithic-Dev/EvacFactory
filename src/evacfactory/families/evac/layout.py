"""Footprint sizing, guillotine room subdivision, and deterministic room building."""

from __future__ import annotations

import math
from typing import Any

import numpy as np

from evacfactory.core.constants import MIN_ROOM_CELLS
from evacfactory.core.rng import Streams
from evacfactory.core.schemas import Room, RoomKind
from evacfactory.families.evac.archetypes import ARCHETYPES, Rect
from evacfactory.families.evac.knobs import EvacKnobs


class LayoutError(Exception):
    """Raised when a layout step cannot satisfy geometric constraints."""


class GenFail(Exception):
    """Raised when scene generation fails after the maximum number of attempts."""


class _PoolRng:
    """Deterministic RNG backed by a fixed-size pool of uniform [0, 1) floats."""

    def __init__(self, pool: np.ndarray) -> None:
        self._pool = pool
        self._idx = 0

    def _next(self) -> float:
        val = float(self._pool[self._idx % len(self._pool)])
        self._idx += 1
        return val

    def random(self) -> float:
        return self._next()

    def uniform(self, low: float, high: float) -> float:
        return low + (high - low) * self._next()

    def integers(self, low: int, high: int | None = None) -> int:
        if high is None:
            high = low
            low = 0
        if high <= low:
            return low
        return min(high - 1, low + int(self._next() * (high - low)))


def footprint(n_rooms: int, rng: Any) -> tuple[int, int]:
    """Compute (W, H) cell dimensions for `n_rooms` within [36..200] x [36..140]."""
    area = n_rooms * rng.uniform(90.0, 160.0) * 1.15
    aspect = rng.uniform(1.0, 2.2)
    w = int(round(math.sqrt(area * aspect)))
    h = int(round(math.sqrt(area / aspect)))
    w = max(36, min(200, w))
    h = max(36, min(140, h))
    return w, h


def _max_rooms(rect: Rect) -> int:
    return (rect.w // MIN_ROOM_CELLS) * (rect.h // MIN_ROOM_CELLS)


def guillotine(rect: Rect, quota: int, rng: Any) -> list[Rect]:
    """Recursively split `rect` along its longer side into `quota` >= MIN_ROOM_CELLS rooms."""
    if rect.w < MIN_ROOM_CELLS or rect.h < MIN_ROOM_CELLS:
        raise LayoutError("rect smaller than MIN_ROOM_CELLS")
    if quota <= 0:
        raise LayoutError("quota must be positive")
    if quota == 1:
        return [rect]
    if _max_rooms(rect) < quota:
        raise LayoutError("quota exceeds capacity")

    can_v = rect.w >= 2 * MIN_ROOM_CELLS
    can_h = rect.h >= 2 * MIN_ROOM_CELLS
    if not can_v and not can_h:
        raise LayoutError("quota")

    if can_v and can_h:
        split_v = rect.w >= rect.h
    else:
        split_v = can_v

    if split_v:
        cuts = list(range(rect.x0 + MIN_ROOM_CELLS, rect.x1 - MIN_ROOM_CELLS + 1))
        # Try a few cut positions to find one where both halves can hold their quotas
        for _ in range(min(8, len(cuts))):
            cx = cuts[int(rng.integers(0, len(cuts)))]
            left = Rect(rect.x0, rect.y0, cx, rect.y1)
            right = Rect(cx, rect.y0, rect.x1, rect.y1)
            c_l, c_r = _max_rooms(left), _max_rooms(right)
            if c_l + c_r < quota:
                continue
            q_l = max(1, min(c_l, int(round(quota * (left.area / rect.area)))))
            q_r = quota - q_l
            if q_r < 1:
                q_r = 1
                q_l = quota - 1
            if q_r > c_r:
                q_r = c_r
                q_l = quota - q_r
            if 1 <= q_l <= c_l and 1 <= q_r <= c_r:
                return guillotine(left, q_l, rng) + guillotine(right, q_r, rng)
        raise LayoutError("quota")
    else:
        cuts = list(range(rect.y0 + MIN_ROOM_CELLS, rect.y1 - MIN_ROOM_CELLS + 1))
        for _ in range(min(8, len(cuts))):
            cy = cuts[int(rng.integers(0, len(cuts)))]
            top = Rect(rect.x0, rect.y0, rect.x1, cy)
            bot = Rect(rect.x0, cy, rect.x1, rect.y1)
            c_t, c_b = _max_rooms(top), _max_rooms(bot)
            if c_t + c_b < quota:
                continue
            q_t = max(1, min(c_t, int(round(quota * (top.area / rect.area)))))
            q_b = quota - q_t
            if q_b < 1:
                q_b = 1
                q_t = quota - 1
            if q_b > c_b:
                q_b = c_b
                q_t = quota - q_b
            if 1 <= q_t <= c_t and 1 <= q_b <= c_b:
                return guillotine(top, q_t, rng) + guillotine(bot, q_b, rng)
        raise LayoutError("quota")


def _allocate_quotas(free_rects: list[Rect], total_rooms: int) -> list[int]:
    caps = [_max_rooms(r) for r in free_rects]
    if sum(caps) < total_rooms:
        raise LayoutError("insufficient capacity across free_rects")
    total_area = sum(r.area for r in free_rects)
    quotas = [max(1, int(round(total_rooms * (r.area / total_area)))) for r in free_rects]
    for i in range(len(quotas)):
        quotas[i] = min(quotas[i], caps[i])
    while sum(quotas) < total_rooms:
        best = max(
            (i for i in range(len(quotas)) if quotas[i] < caps[i]),
            key=lambda i: caps[i] - quotas[i],
        )
        quotas[best] += 1
    while sum(quotas) > total_rooms:
        best = max(
            (i for i in range(len(quotas)) if quotas[i] > 1),
            key=lambda i: quotas[i],
        )
        quotas[best] -= 1
    return quotas


def build_rooms(knobs: EvacKnobs, streams: Streams) -> tuple[int, int, list[Room]]:
    """Build deterministic rooms + corridors using a fixed-size 512-float pool per attempt."""
    pool_size = 512
    arch_name = knobs.archetype if knobs.archetype in ARCHETYPES else "double_loaded"
    arch_fn = ARCHETYPES[arch_name]

    for _attempt in range(20):
        pool = streams.layout.random(pool_size)
        rng = _PoolRng(pool)
        try:
            w, h = footprint(knobs.n_rooms, rng)
            corridors, free_rects = arch_fn(w, h, rng)
            quotas = _allocate_quotas(free_rects, knobs.n_rooms)
            leaf_rects: list[Rect] = []
            for rect, q in zip(free_rects, quotas, strict=True):
                leaf_rects.extend(guillotine(rect, q, rng))
            if abs(len(leaf_rects) - knobs.n_rooms) > 1:
                raise LayoutError("room count outside n_rooms +- 1")

            tagged: list[tuple[Rect, RoomKind]] = [(c, RoomKind.CORRIDOR) for c in corridors] + [
                (r, RoomKind.ROOM) for r in leaf_rects
            ]
            tagged.sort(key=lambda item: (item[0].y0, item[0].x0, item[0].y1, item[0].x1))

            rooms: list[Room] = []
            cor_idx = 1
            rm_idx = 1
            for idx, (rect, kind) in enumerate(tagged, start=1):
                rid = f"R{idx:02d}"
                if kind == RoomKind.CORRIDOR:
                    label = f"Corridor C{cor_idx}"
                    cor_idx += 1
                else:
                    label = f"Room {rm_idx}"
                    rm_idx += 1
                rooms.append(
                    Room(
                        id=rid,
                        kind=kind,
                        x0=rect.x0,
                        y0=rect.y0,
                        x1=rect.x1,
                        y1=rect.y1,
                        label=label,
                    )
                )
            return w, h, rooms
        except (LayoutError, ValueError):
            continue

    raise GenFail("layout")
