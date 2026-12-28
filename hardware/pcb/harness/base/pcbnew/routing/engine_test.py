"""A declared path may use only the nets and pins that the circuit gave it."""

from __future__ import annotations

import importlib.util
import unittest
from typing import TYPE_CHECKING, cast

from pcb.harness import (
    BoardComponent,
    Circuit,
    CopperPath,
    Endpoint,
    Net,
    Placement,
    Point,
)
from pcb.harness.base.pcbnew.render.board_test import Nets, Pin, sample_board

if TYPE_CHECKING:
    from .engine import RoutingContext


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class EngineTest(unittest.TestCase):
    def fixture(self) -> RoutingContext:
        from pcb.harness.base.pcbnew.render.board import render_board

        from .engine import context
        from .settings import RoutingSettings

        circuit = sample_board()
        part = cast(BoardComponent[Pin], circuit.components()[0])
        circuit.place(
            BoardComponent,
            reference="U2",
            definition=part.definition,
            placement=Placement(5, 0),
            purpose="second receiver",
            pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
        )
        return context(
            cast(Circuit[Net], circuit), render_board(circuit), RoutingSettings()
        )

    def test_explicit_path_cannot_rewire_a_component_pin(self) -> None:
        from .engine import apply_paths

        ctx = self.fixture()
        wrong = CopperPath(Nets.POWER, (Endpoint("U1", "1"), Endpoint("U2", "2")))
        with self.assertRaisesRegex(ValueError, "pin's net"):
            apply_paths(ctx, (wrong,))
        self.assertEqual(list(ctx.board.GetTracks()), [])
        self.assertEqual(
            ctx.pads_by_endpoint[Endpoint("U2", "2")].GetNetname(), Nets.GROUND.label
        )

    def test_a_path_on_the_net_of_another_circuit_is_rejected(self) -> None:
        from .engine import apply_paths

        class OtherNet(Net):
            POWER = "+3V3"

        ctx = self.fixture()
        foreign = CopperPath(OtherNet.POWER, (Point(-8, 3), Point(8, 3)))
        with self.assertRaisesRegex(ValueError, "circuit's net enum"):
            apply_paths(ctx, (foreign,))
        self.assertEqual(list(ctx.board.GetTracks()), [])
