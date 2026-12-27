"""The composed board may only change on purpose.

Each digest covers one subject of ``golden.py``. When a digest differs, run that
module on both versions of the source and compare the two texts. Record a new digest
only together with the reason for the change.

The digests leave out a field at its default. `HARNESS_DEFAULTS` therefore records the
defaults that the board relies on, because changing one in the harness changes this
board as well. An optional field that is new in the harness needs no entry.
"""

import subprocess
import sys
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

from pcb.board.board import Board
from pcb.board.nets import BoardNet
from pcb.board.tests.golden import (
    board_defaults,
    board_facts,
    component_facts,
    describe,
    digest,
    omitted_defaults,
)
from pcb.components.capacitors.capacitor_1_microfarad import Capacitor1Microfarad
from pcb.components.capacitors.capacitor_100_nanofarad import Capacitor100Nanofarad
from pcb.harness import Circuit, CopperLayer, Placement, Side

GOLDEN = {
    "nets": "6a65d3e3a67f42f07bb0c96f5575a52e12db2f5004d5dd41886f4d56d87e026b",
    "components": "af9dda65bbfe54ac8296d6bee8c25f9564a7b2ecec188fc2585e8ffd312b2d45",
    "named parts": "fe78221ef18a80015c9bc7e0955a8544473cc4e0561e51274850f4da2afe924b",
    "outline and rules": "22a63b1a375214edf0e77e14df6bbe520743ba4edfad0a18f42cd4d4a2527dbe",
    "layout": "d48a22b306044701b7710f55051fbef44d0c97e11dc38c8fca0808f78cc5d8fe",
    "routing": "46152f4e3b587a911888ae847ab030f330346b3ceaebe08a3654dcccf7993ebb",
}

HARNESS_DEFAULTS = {
    "BoardLayout.thickness_mm": "1.6",
    "CopperPath.bend": "None",
    "CopperPath.layer": "top",
    "CopperPath.width_mm": "0.31",
    "DesignRules.hole_clearance_mm": "0.25",
    "DesignRules.hole_to_hole_mm": "0.25",
    "DesignRules.minimum_drill_mm": "0.2",
    "DesignRules.process_annular_ring_mm": "0.13",
    "DesignRules.process_clearance_mm": "0.152",
    "DesignRules.process_track_width_mm": "0.127",
    "Label.height_mm": "1.0",
    "Label.width_mm": "0.2",
    "NetConnection.peers": "()",
    "NetRoute.allow_vias": "True",
    "NetRoute.area": "None",
    "NetRoute.diagonals": "False",
    "NetRoute.escapes": "()",
    "NetRoute.last_reference": "None",
    "NetRoute.launch": "None",
    "NetRoute.layers": "(top, bottom)",
    "NetRoute.omit": "()",
    "NetRoute.preferred_layer": "None",
    "NetRoute.priority": "0.0",
    "NetRoute.prune_unused_vias": "False",
    "NetRoute.reserve_group": "False",
    "NetRoute.via_keepout_mm": "0.0",
    "NetRoute.width_mm": "0.31",
    "PinLaunch.keepout_half_width_mm": "1.2",
    "PinLaunch.keepout_length_mm": "6.0",
    "PinLaunch.length_mm": "4.5",
    "Placement.rotation_degrees": "0.0",
    "Placement.side": "top",
    "Plane.clearance_mm": "0.5",
    "Plane.inset_mm": "1.0",
    "RouteStage.links": "()",
    "RouteStage.nets": "()",
    "RouteStage.paths": "()",
    "RouteStage.vias": "()",
    "RoutingSettings.clearance_mm": "0.3",
    "RoutingSettings.edge_clearance_mm": "0.5",
    "RoutingSettings.track_width_mm": "0.31",
    "RoutingSettings.via_diameter_mm": "0.9",
    "RoutingSettings.via_drill_mm": "0.4",
}

CENTRE = Placement(0, 0)


def changed_subjects(board: Board) -> set[str]:
    return {
        subject
        for subject, facts in board_facts(board).items()
        if digest(facts) != GOLDEN[subject]
    }


def changed_defaults(relied_on: dict[str, str]) -> set[str]:
    return {
        name
        for name, default in HARNESS_DEFAULTS.items()
        if relied_on.get(name) != default
    }


def bypass_facts(
    *,
    part: type[Capacitor100Nanofarad | Capacitor1Microfarad] = Capacitor100Nanofarad,
    reference: str = "C1",
    placement: Placement = CENTRE,
    supply: BoardNet = BoardNet.FIVE_VOLTS,
    ground: BoardNet = BoardNet.GROUND,
) -> tuple[str, ...]:
    circuit = Circuit(BoardNet)
    circuit.place(
        part,
        reference=reference,
        placement=placement,
        purpose="Bypass",
        terminal_a=supply,
        terminal_b=ground,
    )
    return tuple(component_facts(circuit))


def test_the_composed_board_matches_every_recorded_digest() -> None:
    assert board_facts(Board()).keys() == GOLDEN.keys()
    assert changed_subjects(Board()) == set()


def test_the_harness_defaults_behind_the_board_match_the_record() -> None:
    assert changed_defaults(board_defaults(Board())) == set()


def test_a_changed_harness_default_is_noticed() -> None:
    @dataclass(frozen=True)
    class Plane:
        """Stands in for the harness type after an edit of its default."""

        net: BoardNet
        inset_mm: float = 2.0

    edited = dict(omitted_defaults((Plane(BoardNet.GROUND),)))
    assert edited == {"Plane.inset_mm": "2.0"}
    assert changed_defaults(board_defaults(Board()) | edited) == {"Plane.inset_mm"}
    assert changed_defaults({}) == HARNESS_DEFAULTS.keys()


def test_boards_do_not_share_parts() -> None:
    first, second = Board(), Board()
    assert first.sensors["A1"] is not second.sensors["A1"]
    first.leds.clear()
    assert len(second.leds) == 64


def test_declaring_a_board_needs_no_kicad_and_writes_no_file(tmp_path: Path) -> None:
    declare = (
        "import sys; from pcb.board.board import Board; Board(); "
        "sys.exit('pcbnew' in sys.modules)"
    )
    hardware = Path(__file__).resolve().parents[3]
    subprocess.run(
        (sys.executable, "-c", declare),
        cwd=tmp_path,
        env={"PYTHONPATH": str(hardware)},
        check=True,
    )
    assert not tuple(tmp_path.iterdir())


def test_a_changed_plane_and_a_changed_route_are_noticed() -> None:
    board = Board()
    ground, *others = board.layout.planes
    board.layout = replace(
        board.layout, planes=(replace(ground, layer=CopperLayer.INNER_4), *others)
    )
    assert changed_subjects(board) == {"layout"}

    board = Board()
    first, *others = board.wiring
    board.wiring = (replace(first, width_mm=0.4), *others)
    assert changed_subjects(board) == {"routing"}

    board = Board()
    board.wiring = board.wiring[::-1]
    assert changed_subjects(board) == {"routing"}


def test_every_fact_of_a_part_is_noticed() -> None:
    changes = (
        bypass_facts(part=Capacitor1Microfarad),
        bypass_facts(reference="C2"),
        bypass_facts(placement=Placement(0.000001, 0)),
        bypass_facts(placement=Placement(0, 0, 180)),
        bypass_facts(placement=Placement(0, 0, side=Side.BOTTOM)),
        bypass_facts(supply=BoardNet.LED_5V),
        bypass_facts(supply=BoardNet.GROUND, ground=BoardNet.FIVE_VOLTS),
    )
    assert len({digest(facts) for facts in (bypass_facts(), *changes)}) == 8


def test_text_ignores_differences_below_one_nanometre() -> None:
    assert describe(Placement(-0.0, 1.0000000004)) == describe(Placement(0, 1))


def test_a_value_without_stable_text_is_refused() -> None:
    with pytest.raises(ValueError, match="no stable text for object"):
        describe(object())
