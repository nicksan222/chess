"""Check stable KiCad IDs for reviewable generated board files."""

import importlib.util
import re
import tempfile
import unittest
from pathlib import Path
from typing import cast

from pcb.harness import BoardComponent, Circuit, Placement
from pcb.harness.base.pcbnew.render.board_test import Pin, sample_board


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class IdentityTest(unittest.TestCase):
    def test_every_serialized_uuid_has_a_unique_stable_replacement(self) -> None:
        """No native item can retain a random ID in a reviewed PCB file."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.board import render_board
        from pcb.harness.base.pcbnew.render.identity import stable_uuid_map

        board = render_board(sample_board())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.kicad_pcb"
            pcbnew.SaveBoard(str(path), board)
            serialized = set(re.findall(r'\(uuid "([0-9a-f-]+)"\)', path.read_text()))
        mapping = stable_uuid_map(board)
        self.assertEqual(serialized, set(mapping))
        self.assertEqual(len(mapping.values()), len(set(mapping.values())))

    def test_existing_part_keeps_its_id_when_another_is_added(self) -> None:
        """A new unrelated footprint should not rekey an existing one."""
        from pcb.harness.base.pcbnew.outline import BoardOutline
        from pcb.harness.base.pcbnew.render.board import render_board
        from pcb.harness.base.pcbnew.render.identity import stable_uuid_map

        baseline = render_board(sample_board())
        original = baseline.FindFootprintByReference("U1")
        assert original is not None
        first = stable_uuid_map(baseline)[original.m_Uuid.AsString()]
        fixture = sample_board()
        template = cast(BoardComponent[Pin], fixture.components()[0])
        definition = template.definition
        expanded = Circuit(fixture.net_type, outline=BoardOutline(20, 10))
        for reference, x in (("U1", 0), ("U2", 5)):
            expanded.place(
                BoardComponent,
                reference=reference,
                definition=definition,
                placement=Placement(x, 0),
                purpose="identity fixture",
                pins=template.pins,
            )
        changed = render_board(expanded)
        existing = changed.FindFootprintByReference("U1")
        assert existing is not None
        self.assertEqual(stable_uuid_map(changed)[existing.m_Uuid.AsString()], first)

    def test_overlaid_tracks_get_the_same_ids_in_any_order(self) -> None:
        """KiCad returns the tracks of a loaded board in the order of random IDs.

        Two paths of one net can lay one segment twice, once from each end. Which of the
        two comes first must not decide which identifier each one gets.
        """
        import pcbnew

        from pcb.harness.base.pcbnew.render.identity import stable_uuid_map

        def ids_by_start(starts: tuple[int, int]) -> dict[int, str]:
            board = pcbnew.BOARD()
            for x in starts:
                track = pcbnew.PCB_TRACK(board)
                track.SetStart(pcbnew.VECTOR2I(x, 0))
                track.SetEnd(pcbnew.VECTOR2I(sum(starts) - x, 0))
                board.Add(track)
            mapping = stable_uuid_map(board)
            return {
                track.GetStart().x: mapping[track.m_Uuid.AsString()]
                for track in board.GetTracks()
            }

        self.assertEqual(ids_by_start((0, 1000)), ids_by_start((1000, 0)))

    def test_items_told_apart_by_place_get_the_same_ids_in_any_order(self) -> None:
        """Pegs have no number, and planes of one net and layer share their name."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.identity import stable_uuid_map

        def peg(board: pcbnew.BOARD, footprint: pcbnew.FOOTPRINT, x: int) -> str:
            pad = pcbnew.PAD(footprint)
            pad.SetPosition(pcbnew.VECTOR2I(x, 0))
            footprint.Add(pad)
            return pad.m_Uuid.AsString()

        def plane(board: pcbnew.BOARD, footprint: pcbnew.FOOTPRINT, x: int) -> str:
            zone = pcbnew.ZONE(board)
            zone.Outline().NewOutline()
            for corner in ((x, 0), (x + 10, 0), (x + 10, 10)):
                zone.Outline().Append(*corner)
            board.Add(zone)
            return zone.m_Uuid.AsString()

        def arc(board: pcbnew.BOARD, footprint: pcbnew.FOOTPRINT, x: int) -> str:
            """Both arcs join the same ends and bulge to either side."""
            shape = pcbnew.PCB_SHAPE(board)
            shape.SetShape(pcbnew.SHAPE_T_ARC)
            shape.SetArcGeometry(
                pcbnew.VECTOR2I(0, 0),
                pcbnew.VECTOR2I(1_000_000, x),
                pcbnew.VECTOR2I(2_000_000, 0),
            )
            board.Add(shape)
            return shape.m_Uuid.AsString()

        for add in (peg, plane, arc):
            found: list[dict[int, str]] = []
            for order in ((-1_000_000, 1_000_000), (1_000_000, -1_000_000)):
                board = pcbnew.BOARD()
                footprint = pcbnew.FOOTPRINT(board)
                footprint.SetReference("J1")
                board.Add(footprint)
                native = {x: add(board, footprint, x) for x in order}
                mapping = stable_uuid_map(board)
                found.append({x: mapping[native[x]] for x in order})
            with self.subTest(add.__name__):
                self.assertEqual(found[0], found[1])

    def test_rule_area_keeps_its_id_when_another_is_added(self) -> None:
        import pcbnew

        from pcb.harness.base.pcbnew.layout import BoardLayout, Keepout
        from pcb.harness.base.pcbnew.outline import BoardOutline
        from pcb.harness.base.pcbnew.render.board_test import Nets
        from pcb.harness.base.pcbnew.render.identity import stable_uuid_map
        from pcb.harness.base.pcbnew.render.zones import render_rule_areas

        antenna = Keepout("Antenna", (0, 0, 5, 5))
        quiet = Keepout("Quiet", (-9, -4, -5, 0))

        def antenna_id(*keepouts: Keepout) -> str:
            board = pcbnew.BOARD()
            layout: BoardLayout[Nets] = BoardLayout(keepouts=keepouts)
            render_rule_areas(board, layout, BoardOutline(20, 10))
            mapping = stable_uuid_map(board)
            (area,) = (
                zone for zone in board.Zones() if zone.GetZoneName() == "Antenna"
            )
            return mapping[area.m_Uuid.AsString()]

        self.assertEqual(antenna_id(antenna), antenna_id(quiet, antenna))

    def test_unmapped_uuid_is_rejected_before_normalizing(self) -> None:
        """An unsupported native item cannot retain a random serialized ID."""
        import pcbnew

        from pcb.harness.base.pcbnew.render.board import render_board
        from pcb.harness.base.pcbnew.render.identity import normalize_board_uuids

        board = render_board(sample_board())
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "sample.kicad_pcb"
            pcbnew.SaveBoard(str(path), board)
            path.write_text(
                path.read_text() + '\n(uuid "00000000-0000-0000-0000-000000000000")\n'
            )
            with self.assertRaisesRegex(ValueError, "unmapped"):
                normalize_board_uuids(board, path)
