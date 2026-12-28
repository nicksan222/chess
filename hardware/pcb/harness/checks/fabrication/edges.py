"""Whether the outline cuts out the declared board, and stays away from its copper."""

import math
from collections.abc import Iterator, Sequence

from pcb.harness.base.pcbnew.outline import BoardOutline
from pcb.harness.base.pcbnew.point import Point
from pcb.harness.base.pcbnew.region import Region

from .gaps import gaps_between, is_below
from .gerber import GerberFile
from .lands import file_place
from .shapes import Box, Place, Shape, words

# Arcs are read as short straight lines, which leave out this much at most.
_SAME_AREA_MM2 = 0.02


def edge_findings(
    edge: GerberFile,
    outline: BoardOutline,
    copper: Sequence[GerberFile],
    least_gap_mm: float,
) -> Iterator[str]:
    """Follow every cut, compare it with the declared ones, and measure to all copper."""
    loops = list(_loops([item.shape.corners for item in edge.items]))
    board = Region(Point(0, 0), outline.width_mm, outline.height_mm, 0)
    openings: list[Shape] = []
    for region in (board, *outline.cutouts):
        cuts = [loop for loop in loops if _is_cut(loop, region, outline)]
        if len(cuts) != 1:
            at = words(file_place(outline, region.center))
            yield (
                f"{edge.name}: {len(cuts)} cuts of {region.width_mm:g} x "
                f"{region.height_mm:g} mm around {at} instead of one"
            )
        loops = [loop for loop in loops if loop not in cuts]
        openings += cuts if region is not board else []
    for loop in loops:
        yield f"{edge.name}: nobody wants the cut at {words(loop.corners[0])}"
    for file in copper:
        yield from _near_edge(file, _box(board, outline), openings, least_gap_mm)


def _near_edge(
    file: GerberFile, board: Box, openings: Sequence[Shape], least_gap_mm: float
) -> Iterator[str]:
    shapes = [item.shape for item in file.items]
    gaps = {number: board.margin(shape.box()) for number, shape in enumerate(shapes)}
    for (number, _), gap in gaps_between(shapes, openings, least_gap_mm).items():
        gaps[number] = min(gap, gaps[number])
    for number, gap in gaps.items():
        if is_below(gap, least_gap_mm):
            item = file.items[number]
            yield (
                f"{file.name}: the {item.kind} at {words(item.at)} is {gap:.3f} mm from "
                "an edge"
            )


def _is_cut(loop: Shape, region: Region, outline: BoardOutline) -> bool:
    """The area shows how round the corners are."""
    wanted, box = _box(region, outline), loop.box()
    area_mm2 = region.width_mm * region.height_mm
    area_mm2 -= (4 - math.pi) * region.corner_radius_mm**2
    return (
        wanted.holds(box)
        and box.holds(wanted)
        and abs(loop.area_mm2() - area_mm2) <= _SAME_AREA_MM2
    )


def _box(region: Region, outline: BoardOutline) -> Box:
    return Shape(tuple(file_place(outline, at) for at in region.corners())).box()


def _loops(lines: list[tuple[Place, ...]]) -> Iterator[Shape]:
    """Go from line to line. At every end exactly one other line must go on."""
    while lines:
        path = list(lines.pop())
        while path[0] != path[-1]:
            end = path[-1]
            following = [line for line in lines if end in (line[0], line[-1])]
            if len(following) != 1:
                raise ValueError(
                    f"the outline goes on in {len(following)} lines at {words(end)}"
                )
            (line,) = following
            lines.remove(line)
            path.extend(line[1:] if line[0] == end else line[-2::-1])
        yield Shape.area(path)
