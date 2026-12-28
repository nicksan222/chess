"""The pad shapes that a Gerber file defines before it uses them.

KiCad writes three standard shapes, one macro for rounded rectangles and one for each pad
that is a free polygon. Any other shape stops the reader.
"""

import re
from collections.abc import Mapping

from .shapes import Shape

# KiCad's rounded rectangle: the area between four corners, a circle on every corner and a
# bar along every side. Together that is the area thickened by the radius of the circles.
_ROUND_RECT = (
    "4,1,4,$2,$3,$4,$5,$6,$7,$8,$9,$2,$3,0",
    "1,1,$1+$1,$2,$3",
    "1,1,$1+$1,$4,$5",
    "1,1,$1+$1,$6,$7",
    "1,1,$1+$1,$8,$9",
    "20,1,$1+$1,$2,$3,$4,$5,0",
    "20,1,$1+$1,$4,$5,$6,$7,0",
    "20,1,$1+$1,$6,$7,$8,$9,0",
    "20,1,$1+$1,$8,$9,$2,$3,0",
)
# One solid outline: the number of its sides, its corners, and a turn as the parameter.
_POLYGON = re.compile(r"4,1,(\d+),([-\d.,]+),\$1")


def aperture_shape(
    template: str, values: tuple[float, ...], macros: Mapping[str, str]
) -> Shape:
    """The shape around the point where it will be printed."""
    match template, values:
        case "C", (diameter,):
            return Shape.disc((0, 0), diameter)
        case "R", (width, height):
            x, y = width / 2, height / 2
            return Shape.area([(-x, -y), (x, -y), (x, y), (-x, y)])
        case "O", (width, height):
            radius = min(width, height) / 2
            x, y = width / 2 - radius, height / 2 - radius
            return Shape.line([(-x, -y), (x, y)], 2 * radius)
        case _ if template in macros:
            return _macro_shape(template, _primitives(macros[template]), values)
        case _:
            raise ValueError(f"unknown aperture {template} with {len(values)} values")


def _primitives(body: str) -> tuple[str, ...]:
    """The lines of a macro without its comments, which start with a zero."""
    return tuple(line for line in body.split("*") if not line.startswith("0 "))


def _macro_shape(
    name: str, primitives: tuple[str, ...], values: tuple[float, ...]
) -> Shape:
    if primitives == _ROUND_RECT and len(values) == 10 and values[-1] == 0:
        radius, *corners = values[:-1]
        return Shape.area(_pairs(corners), radius)
    if len(primitives) == 1 and (found := _POLYGON.fullmatch(primitives[0])):
        corners = _pairs([float(value) for value in found[2].split(",")])
        if values != (0,):
            raise ValueError(f"aperture {name} is turned")
        if len(corners) != int(found[1]) + 1 or corners[0] != corners[-1]:
            raise ValueError(f"the outline of aperture {name} does not close")
        return Shape.area(corners)
    raise ValueError(f"unknown macro in aperture {name}")


def _pairs(numbers: list[float]) -> list[tuple[float, float]]:
    return list(zip(numbers[::2], numbers[1::2], strict=True))
