"""Execute circuit-owned routing declarations through the native KiCad adapter."""

from dataclasses import replace
from enum import StrEnum
from functools import partial
from itertools import pairwise
from typing import cast

import pcbnew

from ...circuit import Circuit
from ...component import BoardComponent
from ...geometry import Side
from ...net import Net
from ..design_rules import RuleArea
from ..render.units import native_point
from . import copper
from .circuit import route_circuit
from .definition import DirectLink, RoutingPlan, validate_routes
from .engine import (
    RoutingContext,
    RoutingScope,
    apply_paths,
    context,
    fanout_power,
    meet_pads,
    prune_unused_signal_vias,
    route_between,
    route_plan,
)
from .launch import launch_keepouts
from .settings import RoutingSettings
from .width import split_package_escapes


def route[BoardNet: Net](
    circuit: Circuit[BoardNet],
    plan: RoutingPlan,
    settings: RoutingSettings,
    areas: tuple[RuleArea, ...] = (),
) -> None:
    """Route the circuit once; `areas` are those of its design rules."""
    references = {part.reference for part in circuit.components()}
    if (
        plan.root_reference not in references
        or not set(plan.power_exclusions) <= references
    ):
        raise ValueError("routing plan must select components from this circuit")
    if any(type(net) is not circuit.net_type for net in plan.power_nets):
        raise ValueError("power fanout must use circuit's net enum")
    nets = tuple(net for stage in plan.stages for net in stage.nets)
    validate_routes(circuit.net_type, nets)
    route_circuit(
        circuit, partial(_apply, cast(Circuit[Net], circuit), plan, settings, areas)
    )


def _apply(
    circuit: Circuit[Net],
    plan: RoutingPlan,
    settings: RoutingSettings,
    areas: tuple[RuleArea, ...],
    board: pcbnew.BOARD,
) -> None:
    nets = tuple(net for stage in plan.stages for net in stage.nets)
    ctx = context(
        circuit,
        board,
        settings,
        RoutingScope(
            plan.root_reference,
            launch_keepouts(board, nets),
            frozenset(net.net.label for net in nets if net.prune_unused_vias),
            areas,
        ),
    )
    fanout_power(
        ctx,
        frozenset(net.label for net in plan.power_nets),
        frozenset(plan.power_exclusions),
    )
    _route_package_paths(circuit, ctx)
    deferred: list[DirectLink] = []
    for stage in plan.stages:
        apply_paths(ctx, stage.paths)
        for via in stage.vias:
            if type(via.net) is not circuit.net_type:
                raise ValueError("via must use circuit's net enum")
            ctx.copper.via(
                "declared via",
                ctx.nets_by_name[via.net.label],
                native_point(via.center, ctx.outline),
                replace(
                    settings,
                    via_diameter_mm=via.diameter_mm,
                    via_drill_mm=via.drill_mm,
                ),
            )
        for link in stage.links:
            if not _direct_link(ctx, link):
                deferred.append(link)
        route_plan(ctx, stage.nets)
    for link in deferred:
        start, end = ctx.pads_by_endpoint[link.start], ctx.pads_by_endpoint[link.end]
        route_between(
            ctx,
            ctx.nets_by_name[link.net.label],
            start.GetPosition(),
            end.GetPosition(),
            **meet_pads(
                {"preferred_layer_index": 0, "required_end_layer_index": 0}, start, end
            ),
        )
    prune_unused_signal_vias(ctx)
    ctx.copper.settle()
    for placed in circuit.components():
        component = cast(BoardComponent[StrEnum], placed)
        if component.definition.routing.clearance is not None:
            split_package_escapes(board, component, ctx.rules)


def _route_package_paths(circuit: Circuit[Net], ctx: RoutingContext) -> None:
    # Package geometry is transformed from the actual instance, never a reference table.
    for placed in circuit.components():
        component = cast(BoardComponent[StrEnum], placed)
        face = pcbnew.B_Cu if component.placement.side is Side.BOTTOM else pcbnew.F_Cu

        def add_via(
            pin: StrEnum,
            at: pcbnew.VECTOR2I,
            component: BoardComponent[StrEnum] = component,
        ) -> None:
            ctx.copper.via(
                f"package via of {component.reference}/{pin}",
                ctx.nets_by_name[component.net(pin).label],
                at,
                ctx.rules.for_via(ctx.settings, at),
            )

        for path in component.definition.routing.paths:
            points = tuple(
                native_point(component.local_point(point.x_mm, point.y_mm), ctx.outline)
                for point in path.points
            )
            for start, end in pairwise(points):
                ctx.copper.trace(
                    f"package path of {component.reference}/{path.pin}",
                    ctx.nets_by_name[component.net(path.pin).label],
                    start,
                    end,
                    layer=face,
                    width=path.width_mm,
                )
            if path.via:
                add_via(path.pin, points[-1])
        for via in component.definition.routing.vias:
            at = component.local_point(via.center.x_mm, via.center.y_mm)
            add_via(via.pin, native_point(at, ctx.outline))


def _direct_link(ctx: RoutingContext, link: DirectLink) -> bool:
    """Join two aligned pads on the face they share, unless a part is in the way."""
    if type(link.net) is not ctx.net_type:
        raise ValueError("direct link must use circuit's net enum")
    pads = (ctx.pads_by_endpoint[link.start], ctx.pads_by_endpoint[link.end])
    if any(pad.GetNetname() != link.net.label for pad in pads):
        raise ValueError("direct link cannot change a pin's net")
    start, end = (pad.GetPosition() for pad in pads)
    if start.y != end.y:
        raise ValueError("direct links require aligned pads")
    faces = {face for pad in pads if (face := copper.pad_face(pad)) is not None}
    if len(faces) > 1:
        return False
    x0, x1 = sorted((start.x, end.x))
    for footprint in ctx.board.GetFootprints():
        if footprint.GetReference() in (link.start.reference, link.end.reference):
            continue
        box = footprint.GetBoundingBox()
        if (
            box.GetLeft() <= x1
            and box.GetRight() >= x0
            and box.GetTop() <= start.y <= box.GetBottom()
        ):
            return False
    ctx.copper.trace(
        "direct link",
        ctx.nets_by_name[link.net.label],
        start,
        end,
        layer=next(iter(faces), pcbnew.F_Cu),
        width=ctx.rules.for_track(ctx.settings, start, end).track_width_mm,
    )
    return True
