"""Automatic native checks for any rendered circuit registry.

These checks verify pad assignments, actual copper containment in closed
courtyards and in the areas that allow copper, and printed references. Assigned
nets are design intent; routed connectivity and copper clearance still require
the complete board's KiCad DRC gate.
"""

import math
from collections import Counter
from enum import StrEnum
from typing import cast

import pcbnew

from pcb.harness import BoardComponent, BoardOutline, BoardRegistry, Circuit, Net
from pcb.harness.base.connections import NetConnection
from pcb.harness.base.geometry import Side
from pcb.harness.base.pcbnew.copper_limits import CopperLimits
from pcb.harness.base.pcbnew.land_pattern import LandPattern
from pcb.harness.base.pcbnew.layout import Fiducial, MountingHole
from pcb.harness.base.pcbnew.pad import Pad, PadKind, PasteOpening
from pcb.harness.base.pcbnew.point import Point
from pcb.harness.base.pcbnew.render.units import drawing_point, native_point
from pcb.harness.base.pcbnew.route import CopperLayer

# Copper, solder mask, solder paste and silkscreen of each face.
_FACES = {
    Side.TOP: (pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_Paste, pcbnew.F_SilkS),
    Side.BOTTOM: (pcbnew.B_Cu, pcbnew.B_Mask, pcbnew.B_Paste, pcbnew.B_SilkS),
}


def _check_hole(
    hole: MountingHole, footprint: pcbnew.FOOTPRINT, outline: BoardOutline
) -> None:
    pads = list(footprint.Pads())
    if (
        len(pads) != 1
        or pads[0].GetPosition() != native_point(hole.center, outline)
        or pads[0].GetAttribute() != pcbnew.PAD_ATTRIB_NPTH
        or pads[0].GetNetCode()
        or pads[0].GetDrillSize().x != pcbnew.FromMM(hole.diameter_mm)
        or not footprint.IsExcludedFromBOM()
    ):
        raise ValueError(
            f"{hole.reference}: native mounting hole differs from declaration"
        )


def _check_fiducial(
    mark: Fiducial, footprint: pcbnew.FOOTPRINT, outline: BoardOutline
) -> None:
    """A mark needs bare copper on its own face, without paste, net or purchase."""
    copper, mask, paste, _ = _FACES[mark.side]
    pads = list(footprint.Pads())
    margin = pcbnew.FromMM((mark.mask_mm - mark.copper_mm) / 2)
    if (
        len(pads) != 1
        or pads[0].GetPosition() != native_point(mark.center, outline)
        or not (pads[0].IsOnLayer(copper) and pads[0].IsOnLayer(mask))
        or pads[0].IsOnLayer(paste)
        or len(list(pads[0].GetLayerSet().CuStack())) != 1
        or pads[0].GetNetCode()
        or pads[0].GetSize().x != pcbnew.FromMM(mark.copper_mm)
        or pads[0].GetSolderMaskExpansion(mask) != margin
        or not footprint.IsExcludedFromBOM()
    ):
        raise ValueError(
            f"{mark.reference}: native alignment mark differs from declaration"
        )


def _check_pads(
    part: BoardComponent[StrEnum], pattern: LandPattern[StrEnum], pads: list[pcbnew.PAD]
) -> None:
    contacts = [pad for pad in pads if _has_copper(pad)]
    actual = {pad.GetNumber(): pad for pad in contacts}
    if len(actual) != len(contacts) or set(actual) != {
        pad.physical_number for pad in pattern.contacts
    }:
        raise ValueError(f"{part.reference}: native pad coverage differs")
    for pad in pattern.contacts:
        connection = part.pins[pad.pin]
        expected = connection.net.label if isinstance(connection, NetConnection) else ""
        if actual[pad.physical_number].GetNetname() != expected:
            raise ValueError(
                f"{part.reference}/{pad.physical_number}: wrong or missing net"
            )
        if not _has_declared_layers(
            pad, part.placement.side, actual[pad.physical_number]
        ):
            raise ValueError(
                f"{part.reference}/{pad.physical_number}: wrong copper, mask or paste"
            )


def _has_copper(pad: pcbnew.PAD) -> bool:
    """Whether it is a contact, and neither the hole of a peg nor a paste opening."""
    return pad.GetAttribute() != pcbnew.PAD_ATTRIB_NPTH and not pad.IsAperturePad()


def _has_declared_layers(pad: Pad[StrEnum], side: Side, native: pcbnew.PAD) -> bool:
    """Whether a pad has its copper, mask opening and paste on the intended face."""
    copper, mask, paste, _ = _FACES[side]
    if pad.kind is PadKind.THROUGH_HOLE:
        return native.GetAttribute() == pcbnew.PAD_ATTRIB_PTH and native.IsOnLayer(mask)
    return (
        list(native.GetLayerSet().CuStack()) == [copper]
        and native.IsOnLayer(mask)
        and native.IsOnLayer(paste) == (pad.paste and not pad.paste_openings)
    )


def _check_paste_openings(
    part: BoardComponent[StrEnum],
    pattern: LandPattern[StrEnum],
    footprint: pcbnew.FOOTPRINT,
) -> None:
    """KiCad gives paste openings no number, so they are matched by place and size."""
    declared = [
        (pad, opening) for pad in pattern.pads for opening in pad.paste_openings
    ]
    printed = [pad for pad in footprint.Pads() if pad.IsAperturePad()]
    paste = _FACES[part.placement.side][2]
    if (
        len(printed) != len(declared)
        or not all(opening.IsOnLayer(paste) for opening in printed)
        or not all(
            any(_is_opening_of(part, pad, opening, native) for native in printed)
            for pad, opening in declared
        )
    ):
        raise ValueError(f"{part.reference}: paste openings differ from declaration")


def _is_opening_of(
    part: BoardComponent[StrEnum],
    pad: Pad[StrEnum],
    opening: PasteOpening,
    native: pcbnew.PAD,
) -> bool:
    centre = Point(
        pad.center.x_mm + opening.center.x_mm, pad.center.y_mm + opening.center.y_mm
    )
    return (
        _lies_at(part, centre, native)
        and native.GetSize().x == pcbnew.FromMM(opening.width_mm)
        and native.GetSize().y == pcbnew.FromMM(opening.height_mm)
    )


def _check_bare_holes(
    part: BoardComponent[StrEnum],
    pattern: LandPattern[StrEnum],
    footprint: pcbnew.FOOTPRINT,
) -> None:
    """KiCad gives unplated holes no number, so they are matched by place and size."""
    declared = [pad for pad in pattern.pads if not pad.plated]
    drilled = [
        pad for pad in footprint.Pads() if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
    ]
    if (
        len(drilled) != len(declared)
        or any(hole.GetNetCode() for hole in drilled)
        or not all(
            any(_is_hole_of(part, pad, hole) for hole in drilled) for pad in declared
        )
    ):
        raise ValueError(f"{part.reference}: unplated holes differ from declaration")


def _is_hole_of(
    part: BoardComponent[StrEnum], pad: Pad[StrEnum], hole: pcbnew.PAD
) -> bool:
    """Whether a native hole has the size and place of a declared one."""
    width, height = pad.hole_mm
    return (
        _lies_at(part, pad.center, hole)
        and hole.GetDrillSize().x == pcbnew.FromMM(width)
        and hole.GetDrillSize().y == pcbnew.FromMM(height)
    )


def _lies_at(part: BoardComponent[StrEnum], point: Point, native: pcbnew.PAD) -> bool:
    """Whether a pad lies on a point of the package drawing, whatever way it is turned."""
    footprint = native.GetParentFootprint()
    centre, declared = part.placement, part.drawing_point(point)
    origin, at = footprint.GetPosition(), native.GetPosition()
    return (
        abs(pcbnew.ToMM(at.x - origin.x) - (declared.x_mm - centre.x_mm)) < 0.001
        and abs(pcbnew.ToMM(origin.y - at.y) - (declared.y_mm - centre.y_mm)) < 0.001
    )


def _check_courtyard(
    part: BoardComponent[StrEnum], footprint: pcbnew.FOOTPRINT
) -> pcbnew.SHAPE_POLY_SET:
    """Check the native courtyard outline and return it as a polygon."""
    layer = pcbnew.F_CrtYd if part.placement.side is Side.TOP else pcbnew.B_CrtYd
    edges = [item for item in footprint.GraphicalItems() if item.GetLayer() == layer]
    if len(edges) != 4 or any(
        edge.GetShape() != pcbnew.SHAPE_T_SEGMENT for edge in edges
    ):
        raise ValueError(f"{part.reference}: courtyard needs four line segments")
    endpoints = Counter(
        (point.x, point.y)
        for edge in edges
        for point in (edge.GetStart(), edge.GetEnd())
    )
    if len(endpoints) != 4 or any(count != 2 for count in endpoints.values()):
        raise ValueError(f"{part.reference}: courtyard is not closed")
    centre_x = sum(point[0] for point in endpoints) / 4
    centre_y = sum(point[1] for point in endpoints) / 4
    corners = sorted(
        endpoints, key=lambda p: math.atan2(p[1] - centre_y, p[0] - centre_x)
    )
    expected_edges = {
        frozenset((start, end))
        for start, end in zip(corners, corners[1:] + corners[:1], strict=True)
    }
    actual_edges = {
        frozenset(
            (
                (edge.GetStart().x, edge.GetStart().y),
                (edge.GetEnd().x, edge.GetEnd().y),
            )
        )
        for edge in edges
    }
    if actual_edges != expected_edges:
        raise ValueError(f"{part.reference}: courtyard is crossed or disconnected")
    courtyard = pcbnew.SHAPE_POLY_SET()
    courtyard.NewOutline()
    for x, y in corners:
        courtyard.Append(x, y)
    if courtyard.Area() <= 0:
        raise ValueError(f"{part.reference}: courtyard has no area")
    expected_area = (
        part.definition.courtyard.width_mm * part.definition.courtyard.height_mm
    )
    if not math.isclose(courtyard.Area() / 1e12, expected_area, abs_tol=0.00001):
        raise ValueError(f"{part.reference}: native courtyard differs from declaration")
    return courtyard


def _check_copper_in_courtyard(
    part: BoardComponent[StrEnum],
    pads: list[pcbnew.PAD],
    courtyard: pcbnew.SHAPE_POLY_SET,
) -> None:
    copper_layer = _FACES[part.placement.side][0]
    for pad in pads:
        if not _has_copper(pad):
            continue
        copper = pcbnew.SHAPE_POLY_SET()
        pad.TransformShapeToPolygon(copper, copper_layer, 0, 1000, pcbnew.ERROR_INSIDE)
        if copper.Area() <= 0:
            raise ValueError(f"{part.reference}/{pad.GetNumber()}: pad has no copper")
        copper.BooleanSubtract(courtyard)
        if copper.Area() > 1:
            raise ValueError(
                f"{part.reference}/{pad.GetNumber()}: copper exceeds courtyard"
            )


def _check_land_limits(
    circuit: Circuit[Net], outline: BoardOutline, board: pcbnew.BOARD
) -> None:
    """Keep every solder land off board edges, openings and no-copper areas.

    Fiducials and bare holes are left out: they define such areas themselves.
    """
    limits = CopperLimits.of(outline, circuit.layout)
    for footprint in board.GetFootprints():
        for pad in footprint.Pads():
            on_top, on_bottom = pad.IsOnLayer(pcbnew.F_Cu), pad.IsOnLayer(pcbnew.B_Cu)
            is_mark = pad.GetProperty() == pcbnew.PAD_PROP_FIDUCIAL_GLBL
            if not _has_copper(pad) or is_mark:
                continue
            copper = pcbnew.SHAPE_POLY_SET()
            pad.TransformShapeToPolygon(
                copper,
                pcbnew.F_Cu if on_top else pcbnew.B_Cu,
                0,
                1000,
                pcbnew.ERROR_INSIDE,
            )
            if on_top and on_bottom:
                layers = tuple(CopperLayer)
            else:
                layers = (CopperLayer.TOP if on_top else CopperLayer.BOTTOM,)
            # The polygon of a custom pad may lie apart from its anchor.
            for island in range(copper.OutlineCount()):
                chain = copper.Outline(island)
                corners = tuple(
                    drawing_point(chain.CPoint(index), outline)
                    for index in range(chain.PointCount())
                )
                limits.check_land(
                    f"{footprint.GetReference()}/{pad.GetNumber()}", corners, layers
                )


def _check_references_on_board(board: pcbnew.BOARD, outline: BoardOutline) -> None:
    """Reject a printed reference with no board under it, which KiCad accepts."""
    printed = {silkscreen for *_, silkscreen in _FACES.values()}
    for footprint in board.GetFootprints():
        text = footprint.Reference()
        if (
            text.IsVisible()
            and text.GetLayer() in printed
            and outline.copper_margin(drawing_point(text.GetPosition(), outline)) <= 0
        ):
            raise ValueError(
                f"{footprint.GetReference()}: reference text must lie on the board"
            )


def _check_references(board: pcbnew.BOARD) -> None:
    """Reject a printed reference that crosses the mask opening of any pad.

    Ink on bare copper keeps solder from wetting it, and an interrupted reference
    cannot be read.
    """
    footprints = list(board.GetFootprints())
    for side, (_, mask, _, silkscreen) in _FACES.items():
        printed = [
            footprint
            for footprint in footprints
            if footprint.Reference().IsVisible()
            and footprint.Reference().GetLayer() == silkscreen
        ]
        if not printed:
            continue
        openings = [
            (footprint, pad)
            for footprint in footprints
            for pad in footprint.Pads()
            if pad.IsOnLayer(mask)
        ]
        for footprint in printed:
            text = footprint.Reference()
            box = text.GetBoundingBox()
            for owner, pad in openings:
                opening = pad.GetBoundingBox()
                opening.Inflate(pad.GetSolderMaskExpansion(mask))
                if box.Intersects(opening) and _ink_on_pad(text, pad, mask):
                    raise ValueError(
                        f"{footprint.GetReference()}: {side.value} reference text "
                        f"crosses pad {owner.GetReference()}/{pad.GetNumber()}"
                    )


def _ink_on_pad(text: pcbnew.PCB_TEXT, pad: pcbnew.PAD, mask_layer: int) -> bool:
    ink, opening = pcbnew.SHAPE_POLY_SET(), pcbnew.SHAPE_POLY_SET()
    text.TransformTextToPolySet(ink, 0, 1000, pcbnew.ERROR_INSIDE)
    pad.TransformShapeToPolygon(
        opening,
        mask_layer,
        pad.GetSolderMaskExpansion(mask_layer),
        1000,
        pcbnew.ERROR_INSIDE,
    )
    opening.BooleanIntersection(ink)
    return opening.Area() > 0


def _check_component(component: object, native: dict[str, pcbnew.FOOTPRINT]) -> None:
    if not isinstance(component, BoardComponent):
        raise ValueError("native checks require BoardComponent instances")
    part = cast(BoardComponent[StrEnum], component)
    pattern = part.definition.land_pattern
    if pattern is None:
        raise ValueError(f"{part.reference}: missing land pattern")
    footprint = native[part.reference]
    pads = list(footprint.Pads())
    _check_pads(part, pattern, pads)
    _check_bare_holes(part, pattern, footprint)
    _check_paste_openings(part, pattern, footprint)
    courtyard = _check_courtyard(part, footprint)
    _check_copper_in_courtyard(part, pads, courtyard)


def validate_board(circuit: BoardRegistry, board: pcbnew.BOARD) -> None:
    """Reject omitted parts/pads, incorrect nets and broken native courtyards."""
    circuit.validate()
    footprints = list(board.GetFootprints())
    native = {footprint.GetReference(): footprint for footprint in footprints}
    declared = {component.reference for component in circuit.components()}
    routed = cast(Circuit[Net], circuit) if isinstance(circuit, Circuit) else None
    outline = routed.outline if routed else None
    holes = routed.layout.holes if routed else ()
    fiducials = routed.layout.fiducials if routed else ()
    features = {feature.reference for feature in (*holes, *fiducials)}
    if len(native) != len(footprints) or set(native) != declared | features:
        raise ValueError("native footprints must match the circuit registry exactly")
    if features and outline is None:
        raise ValueError("screw holes and alignment marks need a board outline")
    for component in circuit.components():
        _check_component(component, native)
    if routed and outline:
        for hole in holes:
            _check_hole(hole, native[hole.reference], outline)
        for mark in fiducials:
            _check_fiducial(mark, native[mark.reference], outline)
        _check_land_limits(routed, outline, board)
        _check_references_on_board(board, outline)
    _check_references(board)
