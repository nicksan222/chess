"""Whether every layer carries the planes that the board gives it.

A test of connections cannot see this. Every hole goes through all layers, so two inner
layers that are exchanged, or a ground plane that is missing, still leave every net whole.
"""

from collections import defaultdict
from collections.abc import Iterator, Mapping, Sequence

from .gerber import Kind
from .wiring import Wiring


def plane_findings(
    wiring: Wiring, wanted: Sequence[Mapping[str, Sequence[float]]]
) -> Iterator[str]:
    """Compare the filled areas of each layer with the least copper of each one in mm2."""
    for file, pieces, planes in zip(
        wiring.copper, wiring.board.pieces, wanted, strict=True
    ):
        found: dict[str, list[float]] = defaultdict(list)
        for item, piece in zip(file.items, pieces, strict=False):
            if item.kind is Kind.AREA:
                found[wiring.name(piece)].append(item.shape.area_mm2())
        for net in sorted(found.keys() | planes.keys()):
            areas, least = sorted(found[net]), sorted(planes.get(net, ()))
            if len(areas) != len(least):
                yield (
                    f"{file.name}: has {len(areas)} filled areas of {net} instead of "
                    f"{len(least)}"
                )
                continue
            for area, least_mm2 in zip(areas, least, strict=True):
                if area < least_mm2:
                    yield (
                        f"{file.name}: an area of {net} covers {area:.0f} mm2, less than "
                        f"{least_mm2:.0f} mm2"
                    )
