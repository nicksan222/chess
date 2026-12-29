"""Turn one declarative land pattern entry into a native KiCad pad.

The harness records a pad's number, shape, dimensions, kind, drill, and
logical pin without importing KiCad. The renderer materialises that record as
a ``pcbnew.PAD`` owned by a native footprint, including its copper-layer set
and optional ``NETINFO_ITEM``. A pad is physical copper geometry; it is not
evidence that a real component, solder joint, or route will fit it.
"""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum

import pcbnew

from ...connections import NetConnection, PinConnection
from ..outline import BoardOutline
from ..pad import Pad, PadKind, PadShape, PasteOpening
from ..point import Point
from .units import native_point


@dataclass(frozen=True)
class PadPlacement:
    """The board outline and component centre a pad's offset is measured from."""

    outline: BoardOutline
    centre: Point


def render_pad[Pin: StrEnum](
    footprint: pcbnew.FOOTPRINT,
    pad: Pad[Pin],
    connection: PinConnection,
    placement: PadPlacement,
    net: pcbnew.NETINFO_ITEM | None,
) -> pcbnew.PAD:
    """Create one native copper land/drill and assign its intended network.

    The component centre and package-local pad offset determine its board
    position in the centred harness coordinate system. Dimensions convert
    from millimetres to KiCad's internal units.
    Surface pads receive front/back surface-mount layers; through-hole pads
    receive plated-hole layers and a drill size. A ``NoConnect`` intentionally
    has no native net. A connected pad must receive the matching native net
    from the board renderer, except a bare peg hole, which has no copper to
    connect. This creates geometry and metadata; it does not
    prove the pad fits the physical component lead, clears neighbouring
    copper, or is connected by a routed track.

    Declared paste openings follow as pads of their own.
    """
    outline, centre = placement.outline, placement.centre
    if isinstance(connection, NetConnection) != (net is not None) or (
        isinstance(connection, NetConnection)
        and net is not None
        and net.GetNetname() != connection.net.label
    ):
        raise ValueError("native pad net must match its logical connection")
    pad_centre = _moved(centre, pad.center)
    native = pcbnew.PAD(footprint)
    native.SetNumber(pad.physical_number)
    native.SetPosition(native_point(pad_centre, outline))
    native.SetSize(
        pcbnew.VECTOR2I(pcbnew.FromMM(pad.width_mm), pcbnew.FromMM(pad.height_mm))
    )
    native.SetShape(
        {
            PadShape.RECTANGLE: pcbnew.PAD_SHAPE_RECT,
            PadShape.CIRCLE: pcbnew.PAD_SHAPE_CIRCLE,
            PadShape.OVAL: pcbnew.PAD_SHAPE_OVAL,
            PadShape.CUSTOM: pcbnew.PAD_SHAPE_CUSTOM,
        }[pad.shape]
    )
    if pad.shape is PadShape.CUSTOM:
        native.SetAnchorPadShape(pcbnew.F_Cu, pcbnew.PAD_SHAPE_RECT)
        points = pcbnew.VECTOR_VECTOR2I()
        for point in pad.polygon:
            points.append(
                pcbnew.VECTOR2I(pcbnew.FromMM(point.x_mm), pcbnew.FromMM(-point.y_mm))
            )
        native.AddPrimitivePoly(pcbnew.F_Cu, points, 0, True)
    if pad.solder_mask_margin_mm is not None:
        native.SetLocalSolderMaskMargin(pcbnew.FromMM(pad.solder_mask_margin_mm))
    if pad.solid_zone_connection:
        native.SetLocalZoneConnection(pcbnew.ZONE_CONNECTION_FULL)
    if pad.kind is PadKind.SURFACE:
        native.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
        layers = native.SMDMask()
        if not pad.paste or pad.paste_openings:
            layers.RemoveLayer(pcbnew.F_Paste)
        native.SetLayerSet(layers)
    else:
        _render_hole(native, pad)
    if net is not None and pad.plated:
        native.SetNet(net)
    footprint.Add(native)
    for opening in pad.paste_openings:
        at = native_point(_moved(pad_centre, opening.center), outline)
        _render_paste_opening(footprint, opening, at)
    return native


def _moved(point: Point, by: Point) -> Point:
    return Point(point.x_mm + by.x_mm, point.y_mm + by.y_mm)


def _render_paste_opening(
    footprint: pcbnew.FOOTPRINT, opening: PasteOpening, at: pcbnew.VECTOR2I
) -> None:
    """Print paste alone. KiCad has pads without copper and number for this."""
    native = pcbnew.PAD(footprint)
    native.SetPosition(at)
    native.SetSize(
        pcbnew.VECTOR2I(
            pcbnew.FromMM(opening.width_mm), pcbnew.FromMM(opening.height_mm)
        )
    )
    native.SetShape(pcbnew.PAD_SHAPE_RECT)
    native.SetAttribute(pcbnew.PAD_ATTRIB_SMD)
    native.SetLayerSet(native.ApertureMask())
    footprint.Add(native)


def _render_hole[Pin: StrEnum](native: pcbnew.PAD, pad: Pad[Pin]) -> None:
    """Give a pad its round or oblong hole, plated or bare."""
    width, height = pad.hole_mm
    if pad.slot_mm is not None:
        native.SetDrillShape(pcbnew.PAD_DRILL_SHAPE_OBLONG)
    native.SetDrillSize(pcbnew.VECTOR2I(pcbnew.FromMM(width), pcbnew.FromMM(height)))
    if pad.plated:
        native.SetAttribute(pcbnew.PAD_ATTRIB_PTH)
        native.SetLayerSet(native.PTHMask())
    else:
        native.SetAttribute(pcbnew.PAD_ATTRIB_NPTH)
        native.SetLayerSet(native.UnplatedHoleMask())
