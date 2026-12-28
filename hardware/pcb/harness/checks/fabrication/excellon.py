"""Read a drill file as KiCad writes it for JLCPCB, and stop at everything else.

Every hole is one hit of a drill, and a slot is a hit from one end to the other (G85).
"""

import math
import re
from dataclasses import dataclass

from .shapes import Place, Shape

_SETTINGS = ("FMAT,2", "METRIC", "%", "G90", "G05")
_TOOL = re.compile(r"T(\d+)C(\d+\.\d+)")
_CHOICE = re.compile(r"T(\d+)")
_POINT = r"X(-?\d+\.\d+)Y(-?\d+\.\d+)"
_HIT = re.compile(f"{_POINT}(?:G85{_POINT})?")
# KiCad's own note: whether the holes are plated, and which layers they join.
_FUNCTION = re.compile(r"; #@! TF\.FileFunction,(Plated|NonPlated),1,(\d+),N?PTH")


@dataclass(frozen=True)
class Hole:
    """A round hole, or a slot from the centre of one end to that of the other."""

    start: Place
    end: Place
    diameter_mm: float
    plated: bool

    @classmethod
    def round(cls, at: Place, diameter_mm: float, *, plated: bool) -> "Hole":
        return cls(at, at, diameter_mm, plated)

    @property
    def centre(self) -> Place:
        return (self.start[0] + self.end[0]) / 2, (self.start[1] + self.end[1]) / 2

    @property
    def length_mm(self) -> float:
        """From wall to wall along a slot. A round hole is as long as it is wide."""
        return self.diameter_mm + math.dist(self.start, self.end)

    def shape(self) -> Shape:
        return Shape.line((self.start, self.end), self.diameter_mm)


def read_drill(name: str, content: str, copper_layers: int) -> tuple[Hole, ...]:
    """Every hole of one file. All of them must go through the whole board."""
    lines = content.splitlines()
    functions = [found for line in lines if (found := _FUNCTION.fullmatch(line))]
    if lines[:1] != ["M48"] or lines[-1:] != ["M30"] or "METRIC" not in lines:
        raise ValueError(f"{name}: not a complete drill file in millimetres")
    if len(functions) != 1 or int(functions[0][2]) != copper_layers:
        raise ValueError(
            f"{name}: does not say that its holes join {copper_layers} layers"
        )
    plated = functions[0][1] == "Plated"
    diameters: dict[str, float] = {}
    diameter_mm = 0.0
    holes: list[Hole] = []
    for line in lines[1:-1]:
        if line in _SETTINGS or line.startswith(";"):
            continue
        if found := _TOOL.fullmatch(line):
            diameters[found[1]] = float(found[2])
        elif (found := _CHOICE.fullmatch(line)) and found[1] in diameters:
            diameter_mm = diameters[found[1]]
        elif (found := _HIT.fullmatch(line)) and diameter_mm:
            start = float(found[1]), float(found[2])
            end = (float(found[3]), float(found[4])) if found[3] else start
            holes.append(Hole(start, end, diameter_mm, plated))
        else:
            raise ValueError(f"{name}: unknown line {line!r}")
    return tuple(holes)
