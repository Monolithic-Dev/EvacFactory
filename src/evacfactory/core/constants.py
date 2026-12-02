"""Canonical constants for EvacFactory (matches docs/project-structure.md §3.4)."""

CELL_M: float = 0.5
MIN_ROOM_CELLS: int = 6

MARGIN_ABS_M: float = 2.0
MARGIN_REL: float = 0.10

NUM_TOL_ABS_M: float = 1.0
NUM_TOL_REL: float = 0.05

O2_NUM_TOL_ABS_M: float = 0.5
O2_NUM_TOL_REL: float = 0.02

VIS_MIN: float = 0.9
OCR_MAX_NLED: float = 0.10

MIN_WALL_PX: int = 2
MIN_DOOR_GAP_PX: int = 8

PHASH_HAMMING_MAX: int = 6
WL_ITER: int = 3
FLIP_MAX_DIFF_FRAC: float = 0.03
BALANCE_P_MIN: float = 0.05

AUDIT_N: int = 120
AUDITORS: int = 3

DEFAULT_RES: int = 1280
PUBLIC_SEED_MAX: int = 9999

ANS_CBD: str = "Cannot be determined"
ANS_NO_EXIT: str = "No exit is reachable"

SEVERITY_WEIGHTS: dict[str, float] = {
    "critical": 1.0,
    "major": 0.5,
    "minor": 0.1,
}

BAND_EDGES: tuple[float, float] = (0.33, 0.66)
CORRIDOR_WIDTH_CELLS: tuple[int, int] = (4, 6)
DOOR_WIDTH_CELLS: tuple[int, int] = (2, 3)
ID_REGEX: str = r"^[a-z0-9_\-]{1,96}$"

# CLI exit codes (docs/api-spec.md §3)
EXIT_OK: int = 0
EXIT_GATE_FAIL: int = 1
EXIT_BAD_ARGS: int = 2
EXIT_BUDGET: int = 3
EXIT_NO_CREDS: int = 4
