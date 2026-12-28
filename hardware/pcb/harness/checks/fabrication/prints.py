"""Whether a file prints each pad where it is wanted, in its size, and nothing else."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from .gaps import gaps_between
from .gerber import GerberFile, Kind
from .shapes import SAME_PLACE_MM, Box, Place, Shape, words


@dataclass(frozen=True)
class Print:
    """One pad or opening, with the rectangle around it."""

    name: str
    at: Place
    extent: Box

    @classmethod
    def disc(cls, name: str, at: Place, diameter_mm: float) -> "Print":
        return cls(name, at, Shape.disc(at, diameter_mm).box())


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
            box = flashes[flash].shape.box()
            if not (box.holds(print_.extent) and print_.extent.holds(box)):
                yield (
                    f"{file.name}: {print_.name} is {_size(box)}, not "
                    f"{_size(print_.extent)}"
                )
    known = {flash for _, flash in near}
    for number, flash in enumerate(flashes):
        if number not in known:
            yield f"{file.name}: nobody wants what is at {words(flash.at)}"


def _size(box: Box) -> str:
    return " x ".join(f"{length:.3f}" for length in box.size_mm) + " mm"
