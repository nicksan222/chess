"""Draw board legends and package marks on the silkscreen of either face.

Positions are always board coordinates seen from above. Text on the back is
mirrored in the file, so it reads normally when the board is turned over.
"""

from __future__ import annotations

import math
from enum import StrEnum

import pcbnew

from ...component import BoardComponent
from ...geometry import Side
from ..layout import Label, Line
from ..markings import (
    DRAWN_NAME_HEIGHT_MM,
    DRAWN_NAME_STROKE_MM,
    PIN_ONE_DIAMETER_MM,
    POLARITY_SPAN_MM,
    STROKE_MM,
    TEXT_HEIGHT_MM,
    Stroke,
    body_outline,
)
from ..outline import BoardOutline
from ..point import Point
from .units import native_point

SILK_LAYERS = {Side.TOP: pcbnew.F_SilkS, Side.BOTTOM: pcbnew.B_SilkS}


def render_label(board: pcbnew.BOARD, label: Label, outline: BoardOutline) -> None:
    """Add one line of text to the board's own silkscreen."""
    if (
        not label.text.strip()
        or any(
            not math.isfinite(value) or value <= 0
            for value in (label.height_mm, label.width_mm)
        )
        or not math.isfinite(label.rotation_degrees)
    ):
        raise ValueError("labels need text and positive dimensions")
    if outline.copper_margin(label.center) <= 0:
        raise ValueError(f"label {label.text!r} must lie on the board")
    text = pcbnew.PCB_TEXT(board)
    text.SetText(label.text)
    text.SetPosition(native_point(label.center, outline))
    text.SetLayer(SILK_LAYERS[label.side])
    height = pcbnew.FromMM(label.height_mm)
    text.SetTextSize(pcbnew.VECTOR2I(height, height))
    text.SetTextThickness(pcbnew.FromMM(label.width_mm))
    # KiCad turns text counterclockwise seen from above, even on the back, where
    # the reader sees the opposite turn.
    if label.side is Side.BOTTOM:
        text.SetMirrored(True)
        text.SetTextAngleDegrees(-label.rotation_degrees % 360)
    else:
        text.SetTextAngleDegrees(label.rotation_degrees)
    board.Add(text)


def render_line(board: pcbnew.BOARD, line: Line, outline: BoardOutline) -> None:
    """Add one straight stroke to the board's own silkscreen."""
    if line.start == line.end or not math.isfinite(line.width_mm) or line.width_mm <= 0:
        raise ValueError("silkscreen lines need distinct endpoints and positive width")
    if outline.track_margin(line.start, line.end) <= 0:
        raise ValueError("silkscreen lines must lie on the board")
    shape = pcbnew.PCB_SHAPE(board)
    shape.SetShape(pcbnew.SHAPE_T_SEGMENT)
    shape.SetStart(native_point(line.start, outline))
    shape.SetEnd(native_point(line.end, outline))
    shape.SetWidth(pcbnew.FromMM(line.width_mm))
    shape.SetLayer(SILK_LAYERS[line.side])
    board.Add(shape)


def render_markings[Pin: StrEnum](
    footprint: pcbnew.FOOTPRINT, component: BoardComponent[Pin], outline: BoardOutline
) -> None:
    """Add a package's marks to its footprint, drawn as if mounted on top.

    KiCad moves the marks with the footprint when it is flipped or turned.
    """
    definition = component.definition
    marks, pattern = definition.markings, definition.land_pattern
    centre = component.placement

    def at(point: Point) -> pcbnew.VECTOR2I:
        return native_point(
            Point(centre.x_mm + point.x_mm, centre.y_mm + point.y_mm), outline
        )

    strokes: list[Stroke] = []
    if marks.body_outline:
        length, width, _ = definition.product.body_mm
        strokes.extend(body_outline((length, width), pattern.pads if pattern else ()))
    if marks.polarity is not None:
        strokes.extend(_plus_sign(marks.polarity))
    for start, end in strokes:
        stroke = pcbnew.PCB_SHAPE(footprint)
        stroke.SetShape(pcbnew.SHAPE_T_SEGMENT)
        stroke.SetStart(at(start))
        stroke.SetEnd(at(end))
        stroke.SetWidth(pcbnew.FromMM(STROKE_MM))
        stroke.SetLayer(pcbnew.F_SilkS)
        footprint.Add(stroke)
    if marks.pin_one is not None:
        dot = pcbnew.PCB_SHAPE(footprint)
        dot.SetShape(pcbnew.SHAPE_T_CIRCLE)
        dot.SetCenter(at(marks.pin_one))
        # The stroke adds half its width to the radius of the filled disc.
        radius = (PIN_ONE_DIAMETER_MM - STROKE_MM) / 2
        dot.SetEnd(at(Point(marks.pin_one.x_mm + radius, marks.pin_one.y_mm)))
        dot.SetFilled(True)
        dot.SetWidth(pcbnew.FromMM(STROKE_MM))
        dot.SetLayer(pcbnew.F_SilkS)
        footprint.Add(dot)
    reference = footprint.Reference()
    if marks.reference_at is None:
        # Centred on the package, the text would cross solder pads if printed.
        reference.SetLayer(pcbnew.F_Fab)
        height, stroke = DRAWN_NAME_HEIGHT_MM, DRAWN_NAME_STROKE_MM
    else:
        reference.SetLayer(pcbnew.F_SilkS)
        reference.SetPosition(at(marks.reference_at))
        height, stroke = TEXT_HEIGHT_MM, STROKE_MM
    size = pcbnew.FromMM(height)
    reference.SetTextSize(pcbnew.VECTOR2I(size, size))
    reference.SetTextThickness(pcbnew.FromMM(stroke))


def _plus_sign(center: Point) -> tuple[Stroke, Stroke]:
    """Two crossing strokes at the positive terminal."""
    reach = POLARITY_SPAN_MM / 2
    return (
        (
            Point(center.x_mm - reach, center.y_mm),
            Point(center.x_mm + reach, center.y_mm),
        ),
        (
            Point(center.x_mm, center.y_mm - reach),
            Point(center.x_mm, center.y_mm + reach),
        ),
    )
