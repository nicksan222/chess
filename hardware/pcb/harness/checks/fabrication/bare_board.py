"""Which copper of the files is one piece, without any note about nets.

Shapes of one layer belong together where they touch. The plated wall of a hole is copper
too: it touches shapes on every layer and so joins the layers. A bare hole joins nothing.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import accumulate

from pcb.harness.base.geometry import Side

from .gaps import Gaps, gaps_among, gaps_between
from .shapes import Place, Shape

# The files count in millionths of a millimetre, so this gap is only their rounding.
TOUCH_MM = 1e-6


@dataclass(frozen=True, eq=False)
class BareBoard:
    """The copper of every layer, from top to bottom, and the pieces that it forms.

    On every layer the walls are numbered after the shapes of that layer. ``gaps`` holds
    what is nearer than the reach, and ``pieces`` the number of the piece of each shape.
    """

    layers: tuple[tuple[Shape, ...], ...]
    walls: tuple[Shape, ...]
    gaps: tuple[Gaps, ...]
    pieces: tuple[tuple[int, ...], ...]

    @classmethod
    def joined(
        cls,
        layers: Sequence[Sequence[Shape]],
        walls: Sequence[Shape],
        reach_mm: float = TOUCH_MM,
    ) -> "BareBoard":
        copper = tuple(tuple(layer) for layer in layers)
        gaps = tuple(gaps_among((*layer, *walls), reach_mm) for layer in copper)
        # The walls come first in the common numbers, because every layer shares them.
        starts = tuple(accumulate(map(len, copper), initial=len(walls)))
        numbers = tuple(
            (*range(start, start + len(layer)), *range(len(walls)))
            for start, layer in zip(starts, copper, strict=False)
        )
        pieces = _Pieces(starts[-1])
        for number, near in zip(numbers, gaps, strict=True):
            for (one, other), gap in near.items():
                if gap <= TOUCH_MM:
                    pieces.join(number[one], number[other])
        return cls(
            copper,
            tuple(walls),
            gaps,
            tuple(tuple(map(pieces.of, number)) for number in numbers),
        )

    def outer_layer(self, side: Side) -> int:
        return 0 if side is Side.TOP else len(self.layers) - 1

    def pieces_at(self, layer: int, places: Sequence[Place]) -> list[int | None]:
        """The piece of copper that covers each place of a layer, if there is any."""
        points = [Shape((place,)) for place in places]
        found: list[int | None] = [None] * len(points)
        for point, shape in gaps_between(points, self.layers[layer], TOUCH_MM):
            found[point] = self.pieces[layer][shape]
        return found


class _Pieces:
    """Numbers that name the same piece lead to the same first number."""

    def __init__(self, count: int) -> None:
        self._before = list(range(count))

    def of(self, number: int) -> int:
        while self._before[number] != number:
            self._before[number] = self._before[self._before[number]]
            number = self._before[number]
        return number

    def join(self, one: int, other: int) -> None:
        self._before[self.of(one)] = self.of(other)
