"""Read a Gerber file as KiCad writes it, and stop at everything else.

A command that this reader does not know may add or take away copper, so none is skipped:
clear polarity, turned or repeated blocks, inches, other number formats, a second contour in
one area, a line drawn with a square aperture. Comments carry no copper; of these only the
one that names the purpose of the file is kept.
"""

import math
import re
from collections.abc import Iterator
from dataclasses import dataclass
from enum import StrEnum

from .apertures import aperture_shape
from .shapes import Place, Shape


class Kind(StrEnum):
    """How the file draws a thing."""

    FLASH = "flash"  # One print of an aperture: a pad or a via.
    LINE = "line"  # An aperture that moves: a track or an outline.
    AREA = "area"  # A filled contour: a plane or a pour.


@dataclass(frozen=True, eq=False)
class Item:
    """One thing that the file draws. ``at`` is its centre, or where the line starts."""

    kind: Kind
    at: Place
    shape: Shape


@dataclass(frozen=True, eq=False)
class GerberFile:
    """``function`` is KiCad's own note about the purpose, such as ``Copper,L1,Top``.

    ``cleared`` is what a print file takes away again at its end.
    """

    name: str
    function: str
    items: tuple[Item, ...]
    cleared: tuple[Item, ...] = ()


_UNITS_PER_MM = 1_000_000  # Format 4.6.
_HEADER: frozenset[str] = frozenset(("%FSLAX46Y46*%", "%MOMM*%", "%LPD*%"))
_COMMAND = re.compile(r"\s*(%[^%]*%|[^%*]*\*)")
_POINT = re.compile(r"X(-?\d+)Y(-?\d+)(?:I(-?\d+)J(-?\d+))?D0([123])")
_FUNCTION = "G04 #@! TF.FileFunction,"
# An arc becomes straight lines that leave it by no more than this.
_ARC_ERROR_MM = 0.0005


def read_gerber(name: str, content: str) -> GerberFile:
    """Read the items of one file, in the order in which it draws them."""
    plotter = _Plotter()
    try:
        for command in _commands(content):
            plotter.run(command)
        plotter.require_finished()
    except ValueError as error:
        raise ValueError(f"{name}: {error}") from error
    return GerberFile(name, plotter.function, tuple(plotter.items))


def _commands(content: str) -> Iterator[str]:
    """Every command without its end mark. All text must belong to one."""
    content = content.rstrip()
    position = 0
    while position < len(content):
        found = _COMMAND.match(content, position)
        if found is None:
            raise ValueError(f"unfinished command {content[position:][:40]!r}")
        yield found[1].replace("\n", "").removesuffix("*")
        position = found.end()


class _Plotter:
    """The state that each command leaves for the next one."""

    def __init__(self) -> None:
        self.items: list[Item] = []
        self.function = ""
        self._header: set[str] = set()
        self._macros: dict[str, str] = {}
        self._apertures: dict[str, Shape] = {}
        self._aperture: Shape | None = None
        self._at: Place | None = None
        self._move = "G01"
        self._contour: list[Place] | None = None
        self._ended = False

    def require_finished(self) -> None:
        if not self._ended or self._contour is not None:
            raise ValueError("cut off before its end")

    def run(self, command: str) -> None:
        if self._ended:
            raise ValueError(f"{command!r} after the end")
        match command:
            case "G01" | "G02" | "G03":
                self._move = command
            case "G75":
                pass  # An arc may be longer than a quarter of a circle.
            case "G36" if self._contour is None:
                self._contour, self._at = [], None
            case "G37":
                self._fill_contour()
            case "M02":
                self._ended = True
            case _ if command in _HEADER:
                self._header.add(command)
            case _:
                self._run_with_values(command)

    def _run_with_values(self, command: str) -> None:
        if found := _POINT.fullmatch(command):
            self._go(found)
        elif command.startswith("G04"):
            if command.startswith(_FUNCTION):
                self.function = command.removeprefix(_FUNCTION)
        elif found := re.fullmatch(r"%AM(\w+)\*(.*)\*%", command):
            self._macros[found[1]] = found[2]
        elif found := re.fullmatch(r"%ADD(\d+)([A-Za-z]\w*),([-\d.X]+)\*%", command):
            values = tuple(map(float, found[3].split("X")))
            self._apertures[found[1]] = aperture_shape(found[2], values, self._macros)
        elif found := re.fullmatch(r"D(\d{2,})", command):
            if found[1] not in self._apertures:
                raise ValueError(f"aperture D{found[1]} is not defined")
            self._aperture = self._apertures[found[1]]
        else:
            raise ValueError(f"unknown command {command[:40]!r}")

    def _go(self, point: re.Match[str]) -> None:
        """Move to a point with the pen up (2), draw a line to it (1) or print it (3)."""
        if _HEADER - self._header:
            raise ValueError("not in millimetres with six decimals")
        x, y, i, j, operation = point.groups()
        start, to = self._at, (int(x) / _UNITS_PER_MM, int(y) / _UNITS_PER_MM)
        self._at = to
        if operation == "2":
            if self._contour:
                raise ValueError("an area with a second contour")
            if self._contour is not None:
                self._contour.append(to)
        elif operation == "3":
            if self._contour is not None:
                raise ValueError("a pad inside an area")
            self.items.append(Item(Kind.FLASH, to, self._selected().moved(to)))
        else:
            if start is None:
                raise ValueError("a line without a start")
            self._line(start, to, _centre(start, i, j) if i else None)

    def _selected(self) -> Shape:
        if self._aperture is None:
            raise ValueError("no aperture is chosen")
        return self._aperture

    def _line(self, start: Place, to: Place, centre: Place | None) -> None:
        if (centre is None) != (self._move == "G01"):
            raise ValueError("an arc needs a centre, and a straight line has none")
        bends = [to] if centre is None else _arc(start, to, centre, self._move == "G02")
        if self._contour is not None:
            self._contour.extend(bends)
            return
        pen = self._selected()
        if len(pen.corners) != 1:
            raise ValueError("a line drawn with an aperture that is not round")
        line = Shape.line([start, *bends], 2 * pen.radius_mm)
        self.items.append(Item(Kind.LINE, start, line))

    def _fill_contour(self) -> None:
        contour, self._contour = self._contour, None
        if not contour or len(contour) < 4 or contour[0] != contour[-1]:
            raise ValueError("the contour of an area does not close")
        area = Shape.area(contour)
        self.items.append(Item(Kind.AREA, contour[0], area))


def _centre(start: Place, i: str, j: str) -> Place:
    """An arc names its centre by the way there from its start."""
    return start[0] + int(i) / _UNITS_PER_MM, start[1] + int(j) / _UNITS_PER_MM


def _arc(start: Place, end: Place, centre: Place, clockwise: bool) -> list[Place]:
    """The points of a circle after ``start``, up to and with ``end``."""
    radius = math.dist(start, centre)
    if abs(radius - math.dist(end, centre)) > _ARC_ERROR_MM:
        raise ValueError("an arc whose ends have different radii")
    first, last = (
        math.atan2(place[1] - centre[1], place[0] - centre[0]) for place in (start, end)
    )
    turn = (first - last if clockwise else last - first) % (2 * math.pi)
    turn = turn or 2 * math.pi  # A full circle ends where it starts.
    steps = math.ceil(turn / (2 * math.acos(1 - _ARC_ERROR_MM / radius)))
    angles = (
        first + (-turn if clockwise else turn) * step / steps
        for step in range(1, steps)
    )
    return [
        *(
            (centre[0] + radius * math.cos(angle), centre[1] + radius * math.sin(angle))
            for angle in angles
        ),
        end,
    ]
