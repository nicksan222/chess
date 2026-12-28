"""Whether a file draws every declared track in its place and width, and no other line.

A track that lost part of its width still joins its pads, but carries less current.
"""

import math
from collections.abc import Iterator, Sequence

from .gaps import gaps_between
from .gerber import GerberFile, Kind
from .shapes import SAME_PLACE_MM, Shape, words


def track_findings(file: GerberFile, wanted: Sequence[Shape]) -> Iterator[str]:
    """Compare the lines of one copper file with the tracks of its layer."""
    lines = [item.shape for item in file.items if item.kind is Kind.LINE]
    pairs = [
        (track, line)
        for track, line in gaps_between(
            [_middle(track) for track in wanted],
            [_middle(line) for line in lines],
            SAME_PLACE_MM,
        )
        if _is_same(wanted[track], lines[line])
    ]
    drawn, known = {track for track, _ in pairs}, {line for _, line in pairs}
    for number, track in enumerate(wanted):
        if number not in drawn:
            yield f"{file.name}: does not draw the track {_words(track)}"
    for number, line in enumerate(lines):
        if number not in known:
            yield f"{file.name}: nobody wants the line {_words(line)}"


def _middle(line: Shape) -> Shape:
    (x, y), (end_x, end_y) = line.corners[0], line.corners[-1]
    return Shape((((x + end_x) / 2, (y + end_y) / 2),))


def _is_same(track: Shape, line: Shape) -> bool:
    """Either end can come first. The middle is known to be the same."""
    start = line.corners[0]
    return (
        len(line.corners) == 2
        and any(math.dist(end, start) <= SAME_PLACE_MM for end in track.corners)
        and abs(track.radius_mm - line.radius_mm) <= SAME_PLACE_MM
    )


def _words(line: Shape) -> str:
    return (
        f"from {words(line.corners[0])} to {words(line.corners[-1])}, "
        f"{2 * line.radius_mm:.3f} mm wide"
    )
