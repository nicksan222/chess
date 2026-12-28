"""Lead every pin of the parts out to a via and let KiCad judge the copper.

Used by the tests only: a package whose stubs or vias would touch is found beside its
own file and not first on the full board.
"""

from collections import Counter
from enum import StrEnum
from math import copysign
from typing import cast

import pcbnew

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    CopperLayer,
    CopperPath,
    Net,
    NetConnection,
    Point,
    RouteStage,
    RoutingPlan,
    Side,
    Via,
)
from pcb.harness.base.pcbnew.design_rules import DesignRules, RuleArea
from pcb.harness.base.pcbnew.render.board import render_board
from pcb.harness.base.pcbnew.render.units import native_point
from pcb.harness.base.pcbnew.routing.rules import CopperRules
from pcb.harness.base.pcbnew.routing.run import route
from pcb.harness.base.pcbnew.routing.settings import RoutingSettings
from pcb.harness.base.pcbnew.rule_area_test import copper_findings


def fan_out[BoardNet: Net](
    circuit: Circuit[BoardNet],
    *,
    power: tuple[BoardNet, ...] = (),
    areas: tuple[RuleArea, ...] = (),
) -> Counter[str]:
    """Add the escapes of the parts on a small board and count KiCad's findings.

    The ``power`` nets go straight down to a plane and the others leave as signals do. A
    net that the package's own copper leads out gets no second escape. Copper that starts
    beside its pad is counted too: KiCad sees no fault in it once a plane joins both ends.
    """
    parts = tuple(cast(BoardComponent[StrEnum], part) for part in circuit.components())
    led = {
        part.net(path.pin) for part in parts for path in part.definition.routing.paths
    }
    settings = RoutingSettings()
    assert circuit.outline is not None
    rules = CopperRules.on_page(settings, areas, circuit.outline)
    stubs = tuple(
        _signal_stub(part, pin, rules, circuit.outline)
        for part in parts
        for pin, connection in part.pins.items()
        if isinstance(connection, NetConnection)
        and connection.net not in led | set(power)
    )
    signals = RouteStage(
        paths=tuple(path for path, _ in stubs), vias=tuple(via for _, via in stubs)
    )
    route(circuit, RoutingPlan(power, stages=(signals,)), settings, areas)
    found = copper_findings(circuit, DesignRules(settings, areas=areas))
    face = pcbnew.B_Cu if parts[0].placement.side is Side.BOTTOM else pcbnew.F_Cu
    if loose := _pieces_without_a_pad(render_board(circuit), face):
        found["copper without a pad"] = loose
    return found


def _signal_stub(
    part: BoardComponent[StrEnum],
    pin: StrEnum,
    rules: CopperRules,
    outline: BoardOutline,
) -> tuple[CopperPath, Via[Net]]:
    """The straight way out that a package declares for a signal, and the via there."""
    package, net, start = part.definition.routing, part.net(pin), part.pin_position(pin)
    dx, dy = start.x_mm - part.placement.x_mm, start.y_mm - part.placement.y_mm
    length = package.signal_distance(str(pin))
    if package.signal_axis.is_horizontal(dx, dy):
        end = Point(start.x_mm + copysign(length, dx), start.y_mm)
    else:
        end = Point(start.x_mm, start.y_mm + copysign(length, dy))
    layer = (
        CopperLayer.BOTTOM if part.placement.side is Side.BOTTOM else CopperLayer.TOP
    )
    width = rules.board.track_width_mm
    if package.clearance is not None:
        width = min(width, package.clearance.track_width_mm)
    via = rules.for_via(native_point(end, outline))
    return (
        CopperPath(net, (part.endpoint(pin), end), layer, width),
        Via(net, end, via.via_diameter_mm, via.via_drill_mm),
    )


def _pieces_without_a_pad(board: pcbnew.BOARD, face: int) -> int:
    """How many pieces of copper on this face of the board touch no pad of their net."""
    pads = [pad for part in board.GetFootprints() for pad in part.Pads()]
    tracks = [track for track in board.GetTracks() if track.IsOnLayer(face)]
    loose = 0
    for net in {track.GetNetname() for track in tracks}:
        own_pads = [
            pad for pad in pads if pad.GetNetname() == net and pad.IsOnLayer(face)
        ]
        copper = pcbnew.SHAPE_POLY_SET()
        for item in (*own_pads, *tracks):
            if item.GetNetname() == net:
                item.TransformShapeToPolygon(
                    copper, face, 0, pcbnew.FromMM(0.001), pcbnew.ERROR_INSIDE
                )
        copper.Simplify()
        loose += sum(
            not any(copper.Contains(pad.GetPosition(), piece) for pad in own_pads)
            for piece in range(copper.OutlineCount())
        )
    return loose
