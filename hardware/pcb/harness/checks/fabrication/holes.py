"""Whether the drill files hold every hole of the board in its size, and no other hole."""

import math
from collections import Counter, defaultdict
from collections.abc import Iterator, Mapping, Sequence
from dataclasses import dataclass

from .excellon import Hole
from .gaps import gaps_among, gaps_between, is_below
from .gerber import GerberFile
from .shapes import SAME_PLACE_MM, Shape, words

# KiCad writes drill files in thousandths of a millimetre.
_DECIMALS = 3


@dataclass(frozen=True, order=True)
class HoleSize:
    """A round hole, or a slot by its width and its whole length."""

    width_mm: float
    length_mm: float
    plated: bool

    @classmethod
    def of(cls, hole: Hole) -> "HoleSize":
        return cls(
            round(hole.diameter_mm, _DECIMALS),
            round(hole.length_mm, _DECIMALS),
            hole.plated,
        )

    def __str__(self) -> str:
        kind = "plated" if self.plated else "bare"
        return f"{self.width_mm:g} x {self.length_mm:g} mm {kind}"


@dataclass(frozen=True)
class WantedHole:
    """A hole for a leg of ``part``, or one of the board itself: a via or a screw hole."""

    name: str
    hole: Hole
    part: str | None = None


def hole_findings(
    holes: Sequence[Hole],
    wanted: Sequence[WantedHole],
    drawn: Mapping[str, Mapping[HoleSize, int]],
    least_gap_mm: float,
) -> Iterator[str]:
    """Compare the holes with the wanted ones, and those of each part with its drawing.

    ``drawn`` counts the holes of each part by size, copied by hand from its drawing.
    """
    found = _at_wanted_places(holes, wanted)
    by_part: dict[str, Counter[HoleSize]] = defaultdict(Counter)
    for number, each in enumerate(wanted):
        there = found[number]
        if len(there) != 1:
            yield f"{each.name}: {len(there)} holes instead of one"
        for hole in (holes[one] for one in there):
            if not _is_same(hole, each.hole):
                yield f"{each.name}: the hole is {_words(hole)}, not {_words(each.hole)}"
            if each.part is not None:
                by_part[each.part][HoleSize.of(hole)] += 1
    for part in sorted(by_part.keys() | drawn.keys()):
        if by_part[part] != drawn.get(part, {}):
            yield (
                f"{part}: is drilled {_counts(by_part[part])}, but its drawing asks for "
                f"{_counts(drawn.get(part, {}))}"
            )
    used = {number for there in found.values() for number in there}
    for number, hole in enumerate(holes):
        if number not in used:
            yield f"a hole that nobody wants: {_words(hole)}"
    for (one, other), gap in gaps_among(
        [hole.shape() for hole in holes], least_gap_mm
    ).items():
        if is_below(gap, least_gap_mm):
            yield (
                f"{gap:.3f} mm between two holes: {_words(holes[one])}, "
                f"{_words(holes[other])}"
            )


def bare_hole_findings(
    holes: Sequence[Hole], copper: Sequence[GerberFile], least_gap_mm: float
) -> Iterator[str]:
    """A screw or a peg must not touch copper. Plated walls are copper themselves."""
    bare = [hole for hole in holes if not hole.plated]
    for file in copper:
        near = gaps_between(
            [hole.shape() for hole in bare],
            [item.shape for item in file.items],
            least_gap_mm,
        )
        for (number, item), gap in near.items():
            if is_below(gap, least_gap_mm):
                yield (
                    f"{file.name}: the {file.items[item].kind} at "
                    f"{words(file.items[item].at)} is {gap:.3f} mm from the bare hole at "
                    f"{words(bare[number].centre)}"
                )


def _at_wanted_places(
    holes: Sequence[Hole], wanted: Sequence[WantedHole]
) -> dict[int, list[int]]:
    found: dict[int, list[int]] = defaultdict(list)
    for number, hole in gaps_between(
        [Shape((each.hole.centre,)) for each in wanted],
        [Shape((hole.centre,)) for hole in holes],
        SAME_PLACE_MM,
    ):
        found[number].append(hole)
    return found


def _is_same(hole: Hole, wanted: Hole) -> bool:
    """A slot has no first end, so either order will do."""
    ends = ((wanted.start, wanted.end), (wanted.end, wanted.start))
    return (
        hole.plated == wanted.plated
        and abs(hole.diameter_mm - wanted.diameter_mm) <= SAME_PLACE_MM
        and any(
            math.dist(hole.start, start) <= SAME_PLACE_MM
            and math.dist(hole.end, end) <= SAME_PLACE_MM
            for start, end in ends
        )
    )


def _words(hole: Hole) -> str:
    if hole.start == hole.end:
        return f"{HoleSize.of(hole)} at {words(hole.centre)}"
    return f"{HoleSize.of(hole)} from {words(hole.start)} to {words(hole.end)}"


def _counts(sizes: Mapping[HoleSize, int]) -> str:
    return (
        ", ".join(f"{count} of {size}" for size, count in sorted(sizes.items())) or "0"
    )
