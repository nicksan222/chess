"""Check one small board that uses every board feature, as KiCad reads it back.

``feature_board`` declares an opening, areas without copper, alignment marks, a
declared layer stack, planes that share a layer, parts on both faces, slots, bare
holes, package marks and legends on the back. The tests save it, load it again
and run KiCad's own rule check, because KiCad decides what the files mean.
"""

import importlib.util
import json
import math
import shutil
import subprocess
import tempfile
import unittest
from enum import StrEnum
from pathlib import Path
from typing import TYPE_CHECKING, cast

from pcb.harness import (
    BoardComponent,
    Circuit,
    ComponentDefinition,
    Courtyard,
    Net,
    Placement,
    Product,
)
from pcb.harness.base.geometry import Side
from pcb.harness.base.pcbnew.land_pattern import LandPattern
from pcb.harness.base.pcbnew.layout import (
    BoardLayout,
    Fiducial,
    Keepout,
    Label,
    Line,
    MountingHole,
    Plane,
)
from pcb.harness.base.pcbnew.markings import PackageMarkings
from pcb.harness.base.pcbnew.outline import BoardOutline, Cutout
from pcb.harness.base.pcbnew.pad import Pad, PadKind, PadShape
from pcb.harness.base.pcbnew.point import Point
from pcb.harness.base.pcbnew.route import CopperLayer, Trace, Via
from pcb.harness.base.pcbnew.routing.settings import RoutingSettings
from pcb.harness.base.pcbnew.stackup import BoardIdentity
from pcb.harness.base.pcbnew.stackup_test import six_layers

if TYPE_CHECKING:
    import pcbnew


class Pin(StrEnum):
    A = "1"
    B = "2"


class Nets(Net):
    POWER = "+5V"
    GROUND = "GND"


OUTLINE = BoardOutline(60, 40, (Cutout(Point(-10, 0), 14, 10, 1.5),))
LAYOUT = BoardLayout(
    copper_layers=6,
    edge_clearance_mm=0.5,
    planes=(
        Plane(Nets.GROUND, CopperLayer.TOP),
        Plane(Nets.GROUND, CopperLayer.INNER_2),
        Plane(
            Nets.POWER,
            CopperLayer.INNER_2,
            clearance_mm=0.8,
            polygon=(Point(0, -19), Point(29, -19), Point(29, 19), Point(0, 19)),
            priority=1,
        ),
        Plane(Nets.GROUND, CopperLayer.BOTTOM),
    ),
    holes=(
        MountingHole("H1", Point(24, 14), 4.2, keepout_diameter_mm=11),
        MountingHole("H2", Point(-24, 14), 2.7),
    ),
    labels=(
        Label("FRONT", Point(-10, 15), height_mm=1.2, width_mm=0.18),
        Label("BACK", Point(-10, 15), side=Side.BOTTOM),
        Label("TURNED", Point(-20, 0), side=Side.BOTTOM, rotation_degrees=90),
    ),
    lines=(Line(Point(-14, 13), Point(-6, 13), 0.25, Side.BOTTOM),),
    keepouts=(Keepout("Antenna", (-30, -20, -18, -10)),),
    fiducials=(
        Fiducial("FID1", Point(-24, 5), Side.TOP),
        Fiducial("FID2", Point(1, -16), Side.BOTTOM),
    ),
    stackup=six_layers(),
    identity=BoardIdentity("FEATURES", "B", "2026-12-24"),
)


def _part(
    key: str,
    courtyard: Courtyard,
    pads: tuple[Pad[Pin], ...],
    markings: PackageMarkings | None = None,
    edge_overhang_mm: float = 0.0,
) -> ComponentDefinition[Pin]:
    """A part with a 3 x 2 mm body, whatever its pads."""
    return ComponentDefinition(
        Product(key, "Maker", key, "Package", (3, 2, 1), "drawing"),
        Pin,
        courtyard,
        land_pattern=LandPattern(Pin, pads),
        markings=markings or PackageMarkings(),
        edge_overhang_mm=edge_overhang_mm,
    )


CAPACITOR = _part(
    "CAPACITOR",
    Courtyard(8, 5),
    (Pad(Pin.A, Point(-1.5, 0), 1, 1.5), Pad(Pin.B, Point(1.5, 0), 1, 1.5)),
    PackageMarkings(
        polarity=Point(-3, 0), reference_at=Point(0, 1.9), body_outline=True
    ),
)
DRIVER = _part(
    "DRIVER",
    Courtyard(8, 4),
    (
        Pad(Pin.A, Point(-2, 1), 1, 0.6),
        Pad(Pin.B, Point(-2, -1), 1, 0.6, number="3"),
        Pad(Pin.B, Point(2, 0), 1, 0.6),
    ),
    PackageMarkings(pin_one=Point(-3.2, 1), reference_at=Point(0, 0)),
)


def _shell(y_mm: float, number: str) -> Pad[Pin]:
    """A flat shell leg of the connector in its oblong plated hole."""
    return Pad(
        Pin.B,
        Point(0, y_mm),
        2.1,
        1.0,
        PadKind.THROUGH_HOLE,
        PadShape.OVAL,
        number=number,
        slot_mm=(1.7, 0.6),
    )


def _peg(y_mm: float, number: str) -> Pad[Pin]:
    """A plastic peg of the connector in a bare hole."""
    return Pad(
        Pin.B,
        Point(1.5, y_mm),
        0.65,
        0.65,
        PadKind.THROUGH_HOLE,
        PadShape.CIRCLE,
        0.65,
        number,
        plated=False,
    )


CONNECTOR = _part(
    "CONNECTOR",
    Courtyard(8, 8),
    (
        Pad(Pin.A, Point(-3, 1), 1, 0.6),
        Pad(Pin.B, Point(-3, -1), 1, 0.6),
        _shell(3, "SH1"),
        _shell(-3, "SH2"),
        _peg(1, "PEG1"),
        _peg(-1.5, "PEG2"),
    ),
    edge_overhang_mm=0.3,
)
TEST_PAD = _part(
    "TEST_PAD",
    Courtyard(5, 3),
    (
        Pad(Pin.A, Point(-1.2, 0), 1.2, 1.2, shape=PadShape.CIRCLE, paste=False),
        Pad(Pin.B, Point(1.2, 0), 1.2, 1.2, shape=PadShape.CIRCLE, paste=False),
    ),
)


def feature_board(
    layout: BoardLayout[Nets] = LAYOUT, outline: BoardOutline = OUTLINE
) -> Circuit[Nets]:
    """Declare the board, with every power pad led to the power plane by a via."""
    circuit = Circuit(Nets, outline=outline)
    circuit.layout = layout
    placed: list[tuple[BoardComponent[Pin], Point]] = []
    for reference, definition, placement, power_via in (
        ("C1", CAPACITOR, Placement(9, 10), Point(3.5, 10)),
        ("J1", CONNECTOR, Placement(26.3, -8), Point(20.5, -7)),
        ("TP1", TEST_PAD, Placement(15, -15, side=Side.BOTTOM), Point(18, -12)),
        ("U1", DRIVER, Placement(9, -8, 90, Side.BOTTOM), Point(10, -2)),
    ):
        part = circuit.place(
            BoardComponent,
            reference=reference,
            definition=definition,
            placement=placement,
            purpose="fixture",
            pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
        )
        placed.append((part, power_via))
    for part, power_via in placed:
        layer = (
            CopperLayer.TOP if part.placement.side is Side.TOP else CopperLayer.BOTTOM
        )
        pad = part.pin_position(Pin.A)
        circuit.trace(Trace(Nets.POWER, pad, power_via, layer, 0.31))
        circuit.via(Via(Nets.POWER, power_via, 0.6, 0.3))
    circuit.via(Via(Nets.GROUND, Point(-2, 14), 0.6, 0.3))
    return circuit


def run_drc(board: Path, *options: str) -> dict[str, list[dict[str, object]]]:
    """KiCad's own findings of every severity."""
    report = board.with_suffix(".drc.json")
    subprocess.run(
        ("kicad-cli", "pcb", "drc", "--severity-all", "--format", "json", *options)
        + ("-o", str(report), str(board)),
        capture_output=True,
        check=True,
    )
    return cast(dict[str, list[dict[str, object]]], json.loads(report.read_text()))


def native(x_mm: float, y_mm: float) -> "pcbnew.VECTOR2I":
    """Where a board position lies in the KiCad file."""
    from pcb.harness.base.pcbnew.render.units import native_point

    return native_point(Point(x_mm, y_mm), OUTLINE)


def xy(vector: "pcbnew.VECTOR2I") -> tuple[int, int]:
    """A native position or size that can be compared, in nanometres."""
    return vector.x, vector.y


@unittest.skipUnless(
    importlib.util.find_spec("pcbnew") and shutil.which("kicad-cli"),
    "KiCad Python and CLI required",
)
class FeatureBoardTest(unittest.TestCase):
    """Inspect the filled board after KiCad has saved and loaded it."""

    @classmethod
    def setUpClass(cls) -> None:
        import pcbnew

        from pcb.harness.base.pcbnew.render.board import write_board
        from pcb.harness.base.pcbnew.render.fill import fill_planes

        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.path = write_board(feature_board(), Path(directory.name) / "one.kicad_pcb")
        cls.unfilled = cls.path.read_bytes()
        fill_planes(cls.path)
        cls.board = pcbnew.LoadBoard(str(cls.path))

    def pads(self, reference: str) -> dict[str, "pcbnew.PAD"]:
        footprint = self.board.FindFootprintByReference(reference)
        assert footprint is not None
        return {pad.GetNumber(): pad for pad in footprint.Pads()}

    def test_kicad_finds_no_fault(self) -> None:
        findings = run_drc(self.path)
        self.assertEqual(findings["violations"], [])
        self.assertEqual(findings["unconnected_items"], [])

    def test_every_run_writes_the_same_bytes(self) -> None:
        """KiCad gives each item a random identifier and sorts equal items by it."""
        from pcb.harness.base.pcbnew.render.board import write_board
        from pcb.harness.base.pcbnew.render.fill import fill_planes

        with tempfile.TemporaryDirectory() as directory:
            for run in range(3):
                path = write_board(
                    feature_board(), Path(directory) / f"{run}.kicad_pcb"
                )
                self.assertEqual(path.read_bytes(), self.unfilled)
                fill_planes(path)
                self.assertEqual(path.read_bytes(), self.path.read_bytes())

    def test_opening_is_a_closed_loop_of_lines_and_arcs(self) -> None:
        import pcbnew

        edges = [
            cast(pcbnew.PCB_SHAPE, item)
            for item in self.board.GetDrawings()
            if item.GetLayer() == pcbnew.Edge_Cuts
        ]
        arcs = [edge for edge in edges if edge.GetShape() == pcbnew.SHAPE_T_ARC]
        self.assertEqual((len(edges), len(arcs)), (12, 4))
        for arc in arcs:
            middle, radius = arc.GetCenter(), pcbnew.FromMM(1.5)
            for point in (arc.GetStart(), arc.GetArcMid(), arc.GetEnd()):
                distance = math.hypot(point.x - middle.x, point.y - middle.y)
                self.assertAlmostEqual(distance, radius, delta=2)
        outlines = pcbnew.SHAPE_POLY_SET()
        self.assertTrue(self.board.GetBoardPolygonOutlines(outlines))
        self.assertEqual((outlines.OutlineCount(), outlines.HoleCount(0)), (1, 1))
        self.assertFalse(outlines.Contains(native(-10, 0)))
        # Only a rounded corner still has board this close to the corner point.
        self.assertTrue(outlines.Contains(native(-3.2, 4.8)))

    def test_planes_stay_out_of_openings_and_areas_without_copper(self) -> None:
        import pcbnew

        layers = (pcbnew.F_Cu, pcbnew.In2_Cu, pcbnew.B_Cu)
        for name, at, expected in (
            ("beside the opening", native(-2.4, 0), {*layers}),
            ("0.4 mm from the opening", native(-2.6, 0), set[int]()),
            ("in the opening", native(-10, 0), set[int]()),
            ("under the antenna", native(-19, -11), set[int]()),
            ("beside the antenna", native(-17, -11), {*layers}),
            ("under the screw head", native(24, 9), {pcbnew.In2_Cu, pcbnew.B_Cu}),
            ("beside a hole without washer", native(-24, 11), {*layers}),
            ("around the top mark", native(-24, 5.9), {pcbnew.In2_Cu, pcbnew.B_Cu}),
            ("around the bottom mark", native(1, -15.1), {pcbnew.F_Cu, pcbnew.In2_Cu}),
        ):
            filled = {
                zone.GetLayer()
                for zone in self.board.Zones()
                if not zone.GetIsRuleArea()
                and zone.GetFilledPolysList(zone.GetLayer()).Contains(at)
            }
            with self.subTest(name):
                self.assertEqual(filled, expected)

    def test_plane_of_higher_priority_takes_the_shared_area(self) -> None:
        """Ground lies on the left, +5V on the right, 0.8 mm of clearance between."""
        import pcbnew

        for x, expected in ((-0.9, ["GND"]), (-0.7, []), (0.1, ["+5V"])):
            at = native(x, 15)
            with self.subTest(x=x):
                self.assertEqual(
                    [
                        zone.GetNetname()
                        for zone in self.board.Zones()
                        if zone.GetLayer() == pcbnew.In2_Cu
                        and not zone.GetIsRuleArea()
                        and zone.GetFilledPolysList(pcbnew.In2_Cu).Contains(at)
                    ],
                    expected,
                )

    def test_rule_areas_keep_their_name_layers_and_bans(self) -> None:
        import pcbnew

        areas = {
            zone.GetZoneName(): zone
            for zone in self.board.Zones()
            if zone.GetIsRuleArea()
        }
        self.assertEqual(
            {
                name: len(list(area.GetLayerSet().CuStack()))
                for name, area in areas.items()
            },
            {"Antenna": 6, "H1 screw head": 1, "FID1 aperture": 1, "FID2 aperture": 1},
        )
        self.assertTrue(areas["H1 screw head"].IsOnLayer(pcbnew.F_Cu))
        self.assertTrue(areas["FID2 aperture"].IsOnLayer(pcbnew.B_Cu))
        for name, area in areas.items():
            with self.subTest(name):
                self.assertTrue(area.GetDoNotAllowTracks())
                self.assertTrue(area.GetDoNotAllowVias())
                self.assertTrue(area.GetDoNotAllowCopperPour())
                self.assertEqual(area.GetDoNotAllowPads(), name == "Antenna")

    def test_kicad_rejects_copper_added_where_none_may_be(self) -> None:
        """The saved rules hold for a person who edits the board in KiCad too."""
        import pcbnew

        for name, start, end, finding in (
            ("antenna", native(-25, -15), native(-22, -15), "items_not_allowed"),
            ("screw head", native(20, 11), native(22, 11), "items_not_allowed"),
            ("opening", native(-2.7, -3), native(-2.7, 3), "copper_edge_clearance"),
        ):
            board = pcbnew.LoadBoard(str(self.path))
            track = pcbnew.PCB_TRACK(board)
            track.SetStart(start)
            track.SetEnd(end)
            track.SetWidth(pcbnew.FromMM(0.2))
            track.SetLayer(pcbnew.F_Cu)
            ground = board.FindNet("GND")
            assert ground is not None
            track.SetNet(ground)
            board.Add(track)
            path = self.path.with_name("damaged.kicad_pcb")
            pcbnew.SaveBoard(str(path), board)
            shutil.copy(
                self.path.with_suffix(".kicad_pro"), path.with_suffix(".kicad_pro")
            )
            with self.subTest(name):
                self.assertIn(
                    finding, [item["type"] for item in run_drc(path)["violations"]]
                )

    def test_bottom_part_is_mirrored_with_mask_and_paste(self) -> None:
        """Turned 90 degrees and seen from above, pad 1 lies right of the centre.

        Seen from its own side the pad starts at (-2, 1) and turns to (-1, -2).
        Looking through the board swaps left and right, which gives (1, -2).
        """
        import pcbnew

        pads = self.pads("U1")
        for number, place in (("1", (10, -10)), ("3", (8, -10)), ("2", (9, -6))):
            with self.subTest(pad=number):
                self.assertEqual(xy(pads[number].GetPosition()), xy(native(*place)))
                self.assertEqual(
                    list(pads[number].GetLayerSet().CuStack()), [pcbnew.B_Cu]
                )
                self.assertTrue(pads[number].IsOnLayer(pcbnew.B_Mask))
                self.assertTrue(pads[number].IsOnLayer(pcbnew.B_Paste))

    def test_marks_follow_the_part_to_the_back(self) -> None:
        import pcbnew

        part = self.board.FindFootprintByReference("U1")
        assert part is not None
        (dot,) = (
            item
            for item in part.GraphicalItems()
            if item.GetShape() == pcbnew.SHAPE_T_CIRCLE
        )
        self.assertEqual(xy(dot.GetCenter()), xy(native(10, -11.2)))
        self.assertEqual(dot.GetLayer(), pcbnew.B_SilkS)
        self.assertTrue(dot.IsFilled())
        printed = dot.GetRadius() + dot.GetWidth() / 2
        self.assertEqual(printed, pcbnew.FromMM(0.25))
        self.assertEqual(part.Reference().GetLayer(), pcbnew.B_SilkS)
        self.assertTrue(part.Reference().IsMirrored())

    def test_top_part_shows_reference_polarity_and_body(self) -> None:
        import pcbnew

        part = self.board.FindFootprintByReference("C1")
        assert part is not None
        text = part.Reference()
        self.assertEqual(text.GetLayer(), pcbnew.F_SilkS)
        self.assertTrue(text.IsVisible())
        self.assertGreaterEqual(text.GetTextHeight(), pcbnew.FromMM(1.0))
        self.assertEqual(text.GetTextThickness(), pcbnew.FromMM(0.15))
        self.assertEqual(xy(text.GetPosition()), xy(native(9, 11.9)))
        strokes = [
            item for item in part.GraphicalItems() if item.GetLayer() == pcbnew.F_SilkS
        ]
        # Two strokes of the plus sign, two whole body sides and four stubs.
        self.assertEqual(len(strokes), 8)
        self.assertEqual({item.GetWidth() for item in strokes}, {pcbnew.FromMM(0.15)})
        plus = {frozenset((xy(item.GetStart()), xy(item.GetEnd()))) for item in strokes}
        self.assertLessEqual(
            {
                frozenset((xy(native(5.5, 10)), xy(native(6.5, 10)))),
                frozenset((xy(native(6, 9.5)), xy(native(6, 10.5)))),
            },
            plus,
        )

    def test_legends_lie_on_their_declared_face_and_place(self) -> None:
        """A place is given as seen from above, on the back too."""
        import pcbnew

        legends = {
            item.GetText(): item
            for item in self.board.GetDrawings()
            if isinstance(item, pcbnew.PCB_TEXT)
        }
        front, back = pcbnew.F_SilkS, pcbnew.B_SilkS
        self.assertEqual(
            {
                name: (item.GetLayer(), item.IsMirrored(), xy(item.GetPosition()))
                for name, item in legends.items()
            },
            {
                "FRONT": (front, False, xy(native(-10, 15))),
                "BACK": (back, True, xy(native(-10, 15))),
                "TURNED": (back, True, xy(native(-20, 0))),
            },
        )
        self.assertEqual(legends["FRONT"].GetTextHeight(), pcbnew.FromMM(1.2))
        self.assertEqual(legends["FRONT"].GetTextThickness(), pcbnew.FromMM(0.18))
        (line,) = (
            cast(pcbnew.PCB_SHAPE, item)
            for item in self.board.GetDrawings()
            if item.GetLayer() == back and not isinstance(item, pcbnew.PCB_TEXT)
        )
        self.assertEqual(
            {xy(line.GetStart()), xy(line.GetEnd())},
            {xy(native(-14, 13)), xy(native(-6, 13))},
        )
        self.assertEqual(line.GetWidth(), pcbnew.FromMM(0.25))

    def test_holes_are_oblong_or_bare_as_declared(self) -> None:
        import pcbnew

        connector = self.board.FindFootprintByReference("J1")
        assert connector is not None
        for number in ("SH1", "SH2"):
            shell = self.pads("J1")[number]
            self.assertEqual(shell.GetAttribute(), pcbnew.PAD_ATTRIB_PTH)
            self.assertEqual(shell.GetDrillShape(), pcbnew.PAD_DRILL_SHAPE_OBLONG)
            self.assertEqual(xy(shell.GetDrillSize()), (1_700_000, 600_000))
        pegs = [
            pad
            for pad in connector.Pads()
            if pad.GetAttribute() == pcbnew.PAD_ATTRIB_NPTH
        ]
        self.assertEqual(
            {xy(peg.GetPosition()) for peg in pegs},
            {xy(native(27.8, -7)), xy(native(27.8, -9.5))},
        )
        for peg in pegs:
            self.assertEqual(peg.GetNetCode(), 0)
            self.assertEqual(xy(peg.GetDrillSize()), (650_000, 650_000))

    def test_bare_hole_is_neither_routed_to_nor_wired(self) -> None:
        """A peg names the contact it stands beside, but it has no copper."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.schematic import symbol_pins
        from pcb.harness.base.pcbnew.routing.engine import RoutingScope, context

        circuit = feature_board()
        routing = context(
            cast(Circuit[Net], circuit),
            self.board,
            RoutingSettings(),
            RoutingScope("U1", frozenset(), frozenset()),
        )
        self.assertNotIn(
            pcbnew.PAD_ATTRIB_NPTH,
            [pad.GetAttribute() for pad in routing.pads_by_endpoint.values()],
        )
        connector = next(
            cast(BoardComponent[StrEnum], part)
            for part in circuit.components()
            if part.reference == "J1"
        )
        self.assertEqual(
            [number for number, _ in symbol_pins(connector)], ["1", "2", "SH1", "SH2"]
        )

    def test_connector_route_joins_every_contact_but_no_peg(self) -> None:
        """The ground contact, both shell legs and the pegs all name one pin."""
        from pcb.harness.base.pcbnew.render.board import render_board
        from pcb.harness.base.pcbnew.routing.definition import NetRoute, PinLaunch
        from pcb.harness.base.pcbnew.routing.engine import RoutingScope, context
        from pcb.harness.base.pcbnew.routing.launch import route_launched_nets

        circuit = Circuit(Nets, outline=BoardOutline(40, 20))
        for reference, definition, x_mm in (
            ("U1", TEST_PAD, -10),
            ("J1", CONNECTOR, 10),
        ):
            circuit.place(
                BoardComponent,
                reference=reference,
                definition=definition,
                placement=Placement(x_mm, 0),
                purpose="route fixture",
                pins={Pin.A: Nets.POWER, Pin.B: Nets.GROUND},
            )
        board = render_board(circuit)
        routing = context(
            cast(Circuit[Net], circuit),
            board,
            RoutingSettings(),
            RoutingScope("U1", frozenset(), frozenset()),
        )
        launch = PinLaunch("U1", (CopperLayer.BOTTOM,))
        route_launched_nets(routing, (NetRoute(Nets.GROUND, launch=launch),))
        ends = {
            xy(end)
            for track in board.GetTracks()
            for end in (track.GetStart(), track.GetEnd())
        }
        connector = board.FindFootprintByReference("J1")
        assert connector is not None
        joined = {
            pad.GetNumber() for pad in connector.Pads() if xy(pad.GetPosition()) in ends
        }
        self.assertEqual(joined, {"2", "SH1", "SH2"})

    def test_schematic_agrees_with_the_board(self) -> None:
        """Marks, holes and pegs have no symbol, and KiCad must not expect one."""
        from pcb.harness.base.pcbnew.render.project import write_schematic_project

        with tempfile.TemporaryDirectory() as directory:
            project = write_schematic_project(
                feature_board(), Path(directory), "features"
            )
            findings = run_drc(project.with_suffix(".kicad_pcb"), "--schematic-parity")
        self.assertEqual(findings["schematic_parity"], [])

    def test_test_pad_is_bare_copper_without_paste(self) -> None:
        import pcbnew

        for pad in self.pads("TP1").values():
            self.assertTrue(pad.IsOnLayer(pcbnew.B_Mask))
            self.assertFalse(pad.IsOnLayer(pcbnew.B_Paste))

    def test_alignment_marks_belong_to_the_bare_board(self) -> None:
        import pcbnew

        for reference, place, copper, mask, paste in (
            ("FID1", (-24, 5), pcbnew.F_Cu, pcbnew.F_Mask, pcbnew.F_Paste),
            ("FID2", (1, -16), pcbnew.B_Cu, pcbnew.B_Mask, pcbnew.B_Paste),
        ):
            footprint = self.board.FindFootprintByReference(reference)
            assert footprint is not None
            (pad,) = footprint.Pads()
            with self.subTest(reference):
                self.assertTrue(footprint.IsExcludedFromBOM())
                self.assertTrue(footprint.IsExcludedFromPosFiles())
                self.assertEqual(xy(pad.GetPosition()), xy(native(*place)))
                self.assertEqual(list(pad.GetLayerSet().CuStack()), [copper])
                self.assertTrue(pad.IsOnLayer(mask))
                self.assertFalse(pad.IsOnLayer(paste))
                self.assertEqual(pad.GetSize().x, pcbnew.FromMM(1))
                self.assertEqual(pad.GetSolderMaskExpansion(mask), pcbnew.FromMM(0.5))

    def test_mounting_holes_are_drilled_where_declared(self) -> None:
        for reference, place, diameter in (
            ("H1", (24, 14), 4_200_000),
            ("H2", (-24, 14), 2_700_000),
        ):
            (hole,) = self.pads(reference).values()
            with self.subTest(reference):
                self.assertEqual(xy(hole.GetPosition()), xy(native(*place)))
                self.assertEqual(xy(hole.GetDrillSize()), (diameter, diameter))

    def test_layer_stack_and_identity_are_in_the_saved_file(self) -> None:
        title = self.board.GetTitleBlock()
        self.assertEqual(
            (title.GetTitle(), title.GetRevision(), title.GetDate()),
            ("FEATURES", "B", "2026-12-24"),
        )
        source = " ".join(self.path.read_text().split())
        for expected in (
            '(layer "F.Cu" (type "copper") (thickness 0.035) )',
            '(layer "In1.Cu" (type "copper") (thickness 0.0152) )',
            '(type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.4)',
            '(type "core") (thickness 0.4) (material "FR4") (epsilon_r 4.6)',
            '(copper_finish "ENIG")',
        ):
            with self.subTest(expected):
                self.assertIn(expected, source)


if __name__ == "__main__":
    unittest.main()
