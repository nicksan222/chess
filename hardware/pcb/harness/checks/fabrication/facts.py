"""What a board expects of its order files, for the board to fill in."""

from collections.abc import Mapping
from dataclasses import dataclass

from .holes import HoleSize


@dataclass(frozen=True)
class FileLimits:
    """The least that must be left in the files, in millimetres."""

    joint_mm: float  # The width of every joint between two shapes of copper.
    gap_mm: float  # Between copper of two nets.
    hole_gap_mm: float  # Between two holes, and from a bare hole to copper.
    edge_gap_mm: float  # From copper to every cut.
    mask_bridge_mm: float  # The mask between two openings.
    opening_gap_mm: float  # From an opening to foreign copper.


@dataclass(frozen=True)
class BoardFacts:
    """What a board expects of its files, written by hand.

    ``planes`` gives for each layer, from top to bottom, the nets of its filled areas with
    the least copper of every area in mm2. ``holes`` counts the holes of each part by size.
    ``note_lines`` are the lines of the order note beside its size and its layer stack.
    """

    planes: tuple[Mapping[str, tuple[float, ...]], ...]
    holes: Mapping[str, Mapping[HoleSize, int]]
    limits: FileLimits
    note_lines: tuple[str, ...]
