"""Read a connector back from KiCad at its real place in the control strip.

A cable or a Pi meets the contacts where they are, so a mirrored land pattern makes
the board useless. These helpers ask KiCad where every pad ends up, in board
millimetres and seen from the top, instead of repeating the harness's arithmetic.
"""

from dataclasses import dataclass
from enum import StrEnum

import pcbnew

from pcb.harness import (
    BoardOutline,
    Circuit,
    ComponentDefinition,
    Net,
    Placement,
    Side,
)
from pcb.harness.base.pcbnew.render.board import render_board
from pcb.harness.base.pcbnew.render.units import drawing_point
from shared.dimensions import (
    PCB_CENTER_OFFSET_Y_MM,
    PCB_SIZE_MM,
    STRIP_PLACEMENTS,
)
from shared.electronics.references import ComponentReference

BOARD = BoardOutline(PCB_SIZE_MM[0], PCB_SIZE_MM[1])


def strip_placement(reference: ComponentReference) -> Placement:
    """The shared place of a strip part, measured from the middle of the board."""
    place = STRIP_PLACEMENTS[reference]
    return Placement(
        place.x_mm,
        place.y_mm - PCB_CENTER_OFFSET_Y_MM,
        place.rotation_degrees,
        Side.BOTTOM if place.bottom else Side.TOP,
    )


@dataclass(frozen=True)
class NativeLand:
    """One pad as KiCad stores it, with its extent along the board's own axes."""

    x_mm: float
    y_mm: float
    width_mm: float
    height_mm: float
    hole_mm: tuple[float, float]
    net: str
    on_top: bool
    on_bottom: bool

    @property
    def place(self) -> tuple[float, float]:
        return self.x_mm, self.y_mm

    @property
    def size(self) -> tuple[float, float]:
        return self.width_mm, self.height_mm


def native_lands[BoardNet: Net](
    circuit: Circuit[BoardNet], reference: ComponentReference
) -> dict[str, NativeLand]:
    """Every numbered pad of one placed part."""
    return {
        pad.GetNumber(): _land(pad)
        for pad in _footprint(circuit, reference).Pads()
        if pad.GetNumber()
    }


def bare_holes[BoardNet: Net](
    circuit: Circuit[BoardNet], reference: ComponentReference
) -> set[tuple[float, float, float]]:
    """Place and diameter of every unplated hole; KiCad gives them no number."""
    holes = (
        _land(pad)
        for pad in _footprint(circuit, reference).Pads()
        if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
    )
    return {(*hole.place, hole.hole_mm[0]) for hole in holes}


def paste_openings[BoardNet: Net](
    circuit: Circuit[BoardNet], reference: ComponentReference
) -> list[NativeLand]:
    """The paste on pads that do not take it all over; KiCad gives it no number."""
    pads = _footprint(circuit, reference).Pads()
    return [_land(pad) for pad in pads if pad.IsAperturePad()]


def pin_one_mark[BoardNet: Net](
    circuit: Circuit[BoardNet], reference: ComponentReference
) -> tuple[float, float]:
    """Where the dot is printed that shows the assembler the first contact."""
    (dot,) = (
        mark
        for mark in _footprint(circuit, reference).GraphicalItems()
        if mark.GetShape() == pcbnew.SHAPE_T_CIRCLE
        and mark.GetLayer() in (pcbnew.F_SilkS, pcbnew.B_SilkS)
    )
    return _place(dot.GetCenter())


def courtyard_margin_mm[Pin: StrEnum](
    definition: ComponentDefinition[Pin], envelope_mm: tuple[float, float, float]
) -> float:
    """The least room between the courtyard and the lands or the centred envelope.

    The definition only asks that both fit inside. Assembly needs some room as well.
    """
    pattern = definition.land_pattern
    if pattern is None:
        raise ValueError(f"{definition.product.key} has no land pattern")
    reach_x = [abs(pad.center.x_mm) + pad.width_mm / 2 for pad in pattern.pads]
    reach_y = [abs(pad.center.y_mm) + pad.height_mm / 2 for pad in pattern.pads]
    return round(
        min(
            definition.courtyard.width_mm / 2 - max(*reach_x, envelope_mm[0] / 2),
            definition.courtyard.height_mm / 2 - max(*reach_y, envelope_mm[1] / 2),
        ),
        4,
    )


def _footprint[BoardNet: Net](
    circuit: Circuit[BoardNet], reference: ComponentReference
) -> pcbnew.FOOTPRINT:
    footprint = render_board(circuit).FindFootprintByReference(reference)
    if footprint is None:
        raise ValueError(f"{reference} is not on the board")
    return footprint


def _place(native: pcbnew.VECTOR2I) -> tuple[float, float]:
    """Board millimetres, seen from the top."""
    at = drawing_point(native, BOARD)
    return round(at.x_mm, 4), round(at.y_mm + PCB_CENTER_OFFSET_Y_MM, 4)


def _land(pad: pcbnew.PAD) -> NativeLand:
    box, hole = pad.GetBoundingBox(), pad.GetDrillSize()
    return NativeLand(
        *_place(pad.GetPosition()),
        round(pcbnew.ToMM(box.GetRight() - box.GetLeft()), 4),
        round(pcbnew.ToMM(box.GetBottom() - box.GetTop()), 4),
        (round(pcbnew.ToMM(hole.x), 4), round(pcbnew.ToMM(hole.y), 4)),
        pad.GetNetname(),
        pad.IsOnLayer(pcbnew.F_Cu),
        pad.IsOnLayer(pcbnew.B_Cu),
    )
