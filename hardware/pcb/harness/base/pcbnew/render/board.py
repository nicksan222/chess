"""Assemble a complete native KiCad board from one typed circuit.

This is the top-level adapter from harness vocabulary to ``pcbnew`` objects:
outline segments, named ``NETINFO_ITEM`` records, footprints/pads, tracks, and
vias. The circuit remains the declarative input; the returned ``pcbnew.BOARD``
is the native design that KiCad can open and check.
"""

from __future__ import annotations

from enum import StrEnum
from pathlib import Path
from typing import cast

import pcbnew

from ...circuit import Circuit
from ...component import BoardComponent
from ...connections import NetConnection
from ...net import Net
from ..copper_limits import check_copper_limits
from .footprint import render_footprint
from .identity import normalize_board_uuids
from .layout import configure_board, render_layout
from .outline import render_outline
from .route import render_trace, render_via
from .stackup import write_stackup


def _check_enabled_layers[BoardNet: Net](circuit: Circuit[BoardNet]) -> None:
    from ..route import CopperLayer

    inner_layers = (
        CopperLayer.INNER_1,
        CopperLayer.INNER_2,
        CopperLayer.INNER_3,
        CopperLayer.INNER_4,
        CopperLayer.INNER_5,
        CopperLayer.INNER_6,
    )
    available = {
        CopperLayer.TOP,
        CopperLayer.BOTTOM,
        *inner_layers[: circuit.layout.copper_layers - 2],
    }
    if any(route.layer not in available for route in circuit.traces()) or any(
        plane.layer not in available or type(plane.net) is not circuit.net_type
        for plane in circuit.layout.planes
    ):
        raise ValueError("copper must use the board's enabled layers and typed nets")
    for keepout in circuit.layout.keepouts:
        for layer in keepout.layers:
            if layer not in available:
                raise ValueError(f"{keepout.name}: the board has no {layer} layer")


def render_board[BoardNet: Net](circuit: Circuit[BoardNet]) -> pcbnew.BOARD:
    """Build a fresh native board after checking all required physical facts.

    A SPICE-only circuit may omit the physical outline and package land
    patterns. PCB rendering needs both, so this function asks the registry to
    check each courtyard against the edge and neighbouring components before
    creating KiCad objects.
    It then creates the board edge, maps typed design nets to KiCad nets,
    creates footprints, and adds only the traces and vias explicitly declared
    by the circuit. It does not autoroute or run KiCad's design-rule checks.
    Trace width and via diameter must keep the declared distance to the board
    edge and its openings, and stay out of every area declared free of copper.
    This check does not prove that copper meets a pad, joins the intended net,
    clears other copper, or obeys all manufacturing constraints; KiCad DRC
    must inspect the saved board for those properties.
    """
    outline = circuit.outline
    if outline is None:
        raise ValueError("PCB rendering needs a board outline")
    circuit.validate()
    circuit.validate_physical(outline)
    components = circuit.components()
    if any(not isinstance(component, BoardComponent) for component in components):
        raise ValueError("PCB rendering needs BoardComponent instances")
    for component in components:
        part = cast(BoardComponent[StrEnum], component)
        if part.definition.land_pattern is None:
            raise ValueError(f"{part.reference}: no PCB land pattern")
        if not part.fits(outline):
            raise ValueError(f"{part.reference}: courtyard exceeds board outline")
    declared = {
        connection.net
        for component in components
        for _, connection in component.pin_connections()
        if isinstance(connection, NetConnection)
    }
    if any(route.net not in declared for route in (*circuit.traces(), *circuit.vias())):
        raise ValueError("route net must appear on a component pin")
    _check_enabled_layers(circuit)
    check_copper_limits(circuit, outline)
    board = pcbnew.BOARD()
    configure_board(board, circuit.layout)
    render_outline(board, outline)
    nets: dict[str, pcbnew.NETINFO_ITEM] = {}
    for name in sorted(declared, key=lambda item: item.label):
        native = pcbnew.NETINFO_ITEM(board, name.label, board.GetNetCount())
        board.Add(native)
        nets[name.label] = native
    for component in components:
        render_footprint(board, cast(BoardComponent[StrEnum], component), outline, nets)
    for route in circuit.traces():
        render_trace(board, route, outline, nets[route.net.label])
    for route in circuit.vias():
        render_via(board, route, outline, nets[route.net.label])
    from pcb.harness.checks.pcbnew.board import validate_board

    render_layout(board, circuit.layout, outline)
    validate_board(circuit, board)
    return board


def write_board[BoardNet: Net](circuit: Circuit[BoardNet], path: Path) -> Path:
    """Render and save a KiCad PCB file, raising if KiCad reports failure.

    The returned path identifies the file written. Saving is not the same as
    opening the file in the KiCad editor, running DRC/ERC, or proving that a
    board can be manufactured. The parent directory must already exist.
    """
    save_board(circuit, render_board(circuit), path)
    return path


def save_board[BoardNet: Net](
    circuit: Circuit[BoardNet], board: pcbnew.BOARD, path: Path
) -> None:
    """Save a rendered board with its layer stack and stable item identities."""
    if not pcbnew.SaveBoard(str(path), board):
        raise OSError(f"could not write KiCad board: {path}")
    if circuit.layout.stackup is not None:
        write_stackup(path, circuit.layout.stackup)
    normalize_board_uuids(board, path)
