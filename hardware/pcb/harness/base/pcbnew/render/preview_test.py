"""The routing picture must show every layer that carries tracks, and no other."""

import tempfile
import unittest
from pathlib import Path

from pcb.harness import Net
from pcb.harness.base.pcbnew.layout import BoardLayout, Plane
from pcb.harness.base.pcbnew.route import CopperLayer

from .preview import prepare_svg, routing_picture_layers


class Rail(Net):
    GROUND = "GND"
    SUPPLY = "+3V3"
    LED = "LED_5V"


class RoutingPictureTest(unittest.TestCase):
    def test_inner_layers_with_a_plane_are_left_out(self) -> None:
        layout = BoardLayout(
            copper_layers=8,
            planes=(
                Plane(Rail.GROUND, CopperLayer.INNER_1),
                Plane(Rail.SUPPLY, CopperLayer.INNER_3),
                Plane(Rail.LED, CopperLayer.INNER_6),
            ),
        )
        self.assertEqual(
            routing_picture_layers(layout),
            "F.Cu,B.Cu,In2.Cu,In4.Cu,In5.Cu,F.SilkS,Edge.Cuts",
        )

    def test_a_layer_the_board_does_not_have_is_never_drawn(self) -> None:
        """A six-layer board has no In5, so the picture cannot ask for it."""
        planes = tuple(
            Plane(Rail.GROUND, layer)
            for layer in (
                CopperLayer.INNER_1,
                CopperLayer.INNER_2,
                CopperLayer.INNER_3,
                CopperLayer.INNER_4,
            )
        )
        self.assertEqual(
            routing_picture_layers(BoardLayout(copper_layers=6, planes=planes)),
            "F.Cu,B.Cu,F.SilkS,Edge.Cuts",
        )

    def test_a_pour_on_an_outer_layer_does_not_hide_its_tracks(self) -> None:
        layout = BoardLayout(planes=(Plane(Rail.LED, CopperLayer.TOP),))
        self.assertEqual(routing_picture_layers(layout), "F.Cu,B.Cu,F.SilkS,Edge.Cuts")


class PrepareSvgTest(unittest.TestCase):
    def test_the_picture_gets_a_substrate_behind_its_copper(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "board-top.svg"
            path.write_text(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 20 10">'
                "<title>SVG</title><path/></svg>"
            )
            prepare_svg(path, "top")
            drawn = path.read_text()
        self.assertIn("PCB top copper", drawn)
        self.assertLess(drawn.index("<rect"), drawn.index("<path"))
        self.assertIn('width="20" height="10"', drawn)
