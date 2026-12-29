"""Read a part back from the native board, for the tests beside the component files.

The tests compare what KiCad holds with the numbers of the maker's drawing, so a slip in
a land pattern, in the order of the pins or in the renderer shows up as a difference.
"""

from dataclasses import dataclass
from enum import StrEnum
from typing import cast

import pcbnew

from pcb.harness import BoardComponent, Circuit, Net, PadShape
from pcb.harness.base.pcbnew.render.board import render_board

_SHAPES = {
    pcbnew.PAD_SHAPE_RECT: PadShape.RECTANGLE,
    pcbnew.PAD_SHAPE_CIRCLE: PadShape.CIRCLE,
    pcbnew.PAD_SHAPE_OVAL: PadShape.OVAL,
    pcbnew.PAD_SHAPE_CUSTOM: PadShape.CUSTOM,
}


@dataclass(frozen=True, slots=True)
class NativePad:
    """One pad seen from above, measured from the middle of its part with Y upwards."""

    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float
    shape: PadShape
    net: str
    drill_mm: float = 0.0


def native_pads[BoardNet: Net](circuit: Circuit[BoardNet]) -> dict[str, NativePad]:
    """The pads of the only part on a board, by number."""
    footprint = _only_footprint(circuit)
    middle = footprint.GetPosition()
    return {
        pad.GetNumber(): NativePad(
            x_mm=_millimetres(pad.GetPosition().x - middle.x),
            y_mm=_millimetres(middle.y - pad.GetPosition().y),
            width_mm=_millimetres(pad.GetSize().x),
            height_mm=_millimetres(pad.GetSize().y),
            shape=_SHAPES[pad.GetShape()],
            net=pad.GetNetname(),
            drill_mm=_millimetres(pad.GetDrillSize().x),
        )
        for pad in footprint.Pads()
        if not pad.IsAperturePad()
    }


def native_paste_openings[BoardNet: Net](
    circuit: Circuit[BoardNet],
) -> set[tuple[float, float, float, float]]:
    """X, Y, width and height of the paste on pads that do not take it all over."""
    footprint = _only_footprint(circuit)
    middle = footprint.GetPosition()
    return {
        (
            _millimetres(pad.GetPosition().x - middle.x),
            _millimetres(middle.y - pad.GetPosition().y),
            _millimetres(pad.GetSize().x),
            _millimetres(pad.GetSize().y),
        )
        for pad in footprint.Pads()
        if pad.IsAperturePad()
    }


def reference_obstacles[BoardNet: Net](circuit: Circuit[BoardNet]) -> list[str]:
    """What keeps an assembler from reading the reference of the only part on a board.

    The part must lie unturned on the top side. Ink on solder is not looked at here:
    ``render_board`` rejects that for every part of every board.
    """
    footprint = _only_footprint(circuit)
    text = footprint.Reference()
    if text.GetLayer() != pcbnew.F_SilkS:
        return ["not printed"]
    ink = pcbnew.SHAPE_POLY_SET()
    text.TransformTextToPolySet(ink, 0, 1000, pcbnew.ERROR_INSIDE)
    written = ink.BBox()
    marks = [
        "mark"
        for mark in footprint.GraphicalItems()
        if mark.GetLayer() == pcbnew.F_SilkS
        and mark.GetBoundingBox().Intersects(written)
    ]
    return ["body"] * _body_box(circuit, footprint).Intersects(written) + marks


def _body_box[BoardNet: Net](
    circuit: Circuit[BoardNet], footprint: pcbnew.FOOTPRINT
) -> pcbnew.BOX2I:
    """The area that the fitted part hides."""
    (part,) = circuit.components()
    length, width, _ = cast(BoardComponent[StrEnum], part).definition.product.body_mm
    middle = footprint.GetPosition()
    body = pcbnew.SHAPE_POLY_SET()
    body.NewOutline()
    for x, y in ((-1, -1), (1, -1), (1, 1), (-1, 1)):
        body.Append(
            middle.x + pcbnew.FromMM(x * length / 2),
            middle.y + pcbnew.FromMM(y * width / 2),
        )
    return body.BBox()


def _only_footprint[BoardNet: Net](circuit: Circuit[BoardNet]) -> pcbnew.FOOTPRINT:
    (footprint,) = render_board(circuit).GetFootprints()
    return footprint


def _millimetres(native: int) -> float:
    """KiCad's nanometres, rounded to 0.1 um; the sum turns a negative zero around."""
    return round(pcbnew.ToMM(native), 4) + 0.0
