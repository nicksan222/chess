"""Whether a file prints each pad where it is wanted, in its size, and nothing else."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from .gaps import gaps_between
from .gerber import GerberFile, Kind
from .shapes import SAME_PLACE_MM, Box, Place, Shape, words

# The files round the corners of a shape, which changes its area by much less than this. A
# square pad and a round one of the same size differ by 21 %.
_SAME_AREA = 0.01


@dataclass(frozen=True)
class Print:
    """One pad or opening. Its shapes overlap when it has more than one."""

    name: str
    at: Place
    shapes: tuple[Shape, ...]

    @classmethod
    def disc(cls, name: str, at: Place, diameter_mm: float) -> "Print":
        return cls(name, at, (Shape.disc(at, diameter_mm),))

    @property
    def extent(self) -> Box:
        """The rectangle around it."""
        boxes = [shape.box() for shape in self.shapes]
        return Box(
            min(box.left for box in boxes),
            min(box.lower for box in boxes),
            max(box.right for box in boxes),
            max(box.upper for box in boxes),
        )

    def has_area(self, mm2: float) -> bool:
        """Shapes that overlap cover less than their sum, and more than the largest."""
        areas = [shape.area_mm2() for shape in self.shapes]
        least, most = max(areas), sum(areas)
        return least * (1 - _SAME_AREA) <= mm2 <= most * (1 + _SAME_AREA)


def print_findings(file: GerberFile, wanted: Sequence[Print]) -> Iterator[str]:
    """Compare every flash of the file with the wanted ones."""
    flashes = [item for item in file.items if item.kind is Kind.FLASH]
    near = gaps_between(
        [Shape((print_.at,)) for print_ in wanted],
        [Shape((flash.at,)) for flash in flashes],
        SAME_PLACE_MM,
    )
    found: dict[int, list[int]] = {}
    for number, flash in near:
        found.setdefault(number, []).append(flash)
    for number, print_ in enumerate(wanted):
        if number not in found:
            yield f"{file.name}: nothing at {print_.name}, {words(print_.at)}"
        for flash in found.get(number, ()):
            shape, extent = flashes[flash].shape, print_.extent
            box = shape.box()
            if not (box.holds(extent) and extent.holds(box)):
                yield (
                    f"{file.name}: {print_.name} is {_size(box)}, not {_size(extent)}"
                )
            elif not print_.has_area(shape.area_mm2()):
                yield (
                    f"{file.name}: {print_.name} has another shape in its {_size(box)}"
                )
    known = {flash for _, flash in near}
    for number, flash in enumerate(flashes):
        if number not in known:
            yield f"{file.name}: nobody wants what is at {words(flash.at)}"


def drawing_findings(file: GerberFile) -> Iterator[str]:
    """A file for the mask or the paste prints pads alone, so nobody wants more in it."""
    for item in file.items:
        if item.kind is not Kind.FLASH:
            yield f"{file.name}: nobody wants the {item.kind} at {words(item.at)}"


def _size(box: Box) -> str:
    return " x ".join(f"{length:.3f}" for length in box.size_mm) + " mm"
