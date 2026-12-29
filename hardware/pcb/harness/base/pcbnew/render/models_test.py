"""A moved KiCad project must still export its attached component models."""

import importlib.util
import json
import shutil
import subprocess
import tempfile
import unittest
from collections.abc import Generator
from contextlib import ExitStack, contextmanager
from pathlib import Path
from types import SimpleNamespace
from typing import cast
from unittest.mock import MagicMock, patch

from pcb.board.assembly import PcbSnapshot
from pcb.harness.base.circuit import Circuit
from pcb.harness.base.net import Net
from pcb.harness.base.pcbnew.layout import BoardLayout
from pcb.harness.base.pcbnew.render.board_test import sample_board
from pcb.harness.checks.fabrication.comparison import Comparison


class RecordExportTest(unittest.TestCase):
    def test_record_export_stamps_the_digest_captured_before_generation(self) -> None:
        from .models import record_export

        product = SimpleNamespace(key="TEST")
        model = SimpleNamespace(fidelity="box")
        definition = SimpleNamespace(product=product, drawn_model=model)
        part = SimpleNamespace(reference="U1", definition=definition)
        circuit = SimpleNamespace(components=lambda: (part,))

        def write_snapshot(path: Path) -> None:
            path.write_text("{}\n")

        listed = (SimpleNamespace(reference="U1"),)
        snapshot = SimpleNamespace(write=write_snapshot, parts=listed)
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            board_path = root / "fixture.kicad_pcb"
            glb_path = root / "fixture.glb"
            board_path.write_bytes(b"board")
            glb_path.write_bytes(b"model")
            with (
                patch(
                    "pcb.harness.base.pcbnew.model_export.check_component_coverage"
                ) as check_model,
                patch(
                    "pcb.harness.base.pcbnew.model_export.source_digest",
                    side_effect=AssertionError("source digest must not be recaptured"),
                ),
            ):
                record_export(
                    cast(Circuit[Net], cast(object, circuit)),
                    board_path,
                    glb_path,
                    cast(PcbSnapshot, cast(object, snapshot)),
                    "captured-source",
                )
            report = cast(
                dict[str, object],
                json.loads((root / "3d-models.json").read_text()),
            )
            self.assertEqual(report["source_digest"], "captured-source")
            # The model is held against the list that CAD reads, not against the circuit.
            check_model.assert_called_once_with(glb_path, {"U1"})

    def test_generation_refuses_publication_if_sources_change(self) -> None:
        from pcb.board import generate

        from .report import hash_tests

        source_state = "captured-source"

        with _old_output() as output, _without_tools() as steps:
            board = cast(object, steps["Board"].return_value)

            def change_source() -> object:
                nonlocal source_state
                source_state = "changed-source"
                return board

            steps["Board"].side_effect = change_source
            steps["source_digest"].side_effect = lambda: source_state
            with self.assertRaisesRegex(RuntimeError, "source changed"):
                generate.generate(output)
            self.assertEqual((output / "old").read_text(), "reviewed")
        # A reader of the export can tell which tests ran and on which stack.
        reported = cast(tuple[object, ...], steps["write_report"].call_args.args)
        self.assertIn({"complete": True, "tests": hash_tests(generate.TESTS)}, reported)
        ordered = cast(tuple[object, ...], steps["write_fabrication"].call_args.args)
        self.assertIn(
            generate.FabricationPackage(
                "chess-board", (), generate.STACK_NAME, generate.PRINT_NOTE
            ),
            ordered,
        )

    def test_finding_of_any_check_keeps_the_old_output(self) -> None:
        from pcb.board import generate

        for check in (
            "check_electrical_rules",
            "check_schematic_parity",
            "check_routed_copper",
            "require_explained_checks",
            "check_copper",
            "check_order_files",
        ):
            with (
                self.subTest(check),
                _old_output() as output,
                _without_tools() as steps,
            ):
                steps[check].side_effect = ValueError("a finding")
                with self.assertRaisesRegex(ValueError, "a finding"):
                    generate.generate(output)
                self.assertEqual((output / "old").read_text(), "reviewed")

    def test_order_files_must_match_the_circuit(self) -> None:
        from pcb.board import generate

        board = cast(generate.Board, SimpleNamespace())
        with (
            tempfile.TemporaryDirectory() as directory,
            patch.object(generate, "compare_order_files") as compare,
        ):
            compare.return_value = Comparison((), "two pads on one piece of copper")
            generate.check_order_files(Path(directory), board)
            log = (Path(directory) / "generation.log").read_text()
            self.assertIn("two pads on one piece of copper", log)
            compare.return_value = Comparison(("GND is open", "+5V is open"), "")
            with self.assertRaisesRegex(ValueError, "in 2 places:\n  GND is open"):
                generate.check_order_files(Path(directory), board)


@contextmanager
def _old_output() -> Generator[Path]:
    """The folder of an earlier generation, which a person has reviewed."""
    with tempfile.TemporaryDirectory() as directory:
        output = Path(directory) / "generated"
        output.mkdir()
        (output / "old").write_text("reviewed")
        yield output


@contextmanager
def _without_tools() -> Generator[dict[str, MagicMock]]:
    """Every step of the generation that needs KiCad, the simulator or the real board."""
    from pcb.board import generate

    steps = (
        "run",
        "source_digest",
        "write_schematic_project",
        "write_bom",
        "apply_netlist",
        "write_rules",
        "fill_planes",
        "attach_models",
        "write_connections",
        "check_electrical_rules",
        "check_schematic_parity",
        "check_routed_copper",
        "require_explained_checks",
        "check_copper",
        "prepare_svg",
        "record_export",
        "write_assembly",
        "write_assembly_drawings",
        "write_fabrication",
        "check_order_files",
        "write_report",
    )
    board = SimpleNamespace(
        route=lambda: None,
        design_rules=None,
        fabrication_pending=(),
        layout=BoardLayout(),
    )
    with (
        ExitStack() as stack,
        patch.object(generate, "Board", return_value=board) as build_board,
        patch.object(generate, "run_suite", return_value={"complete": True}),
        patch.object(PcbSnapshot, "from_board", return_value=SimpleNamespace()),
    ):
        patched = {
            name: stack.enter_context(patch.object(generate, name)) for name in steps
        }
        yield {**patched, "Board": build_board}


@unittest.skipUnless(
    importlib.util.find_spec("pcbnew")
    and importlib.util.find_spec("cadquery")
    and shutil.which("kicad-cli"),
    "KiCad and CadQuery required",
)
class ModelsTest(unittest.TestCase):
    def test_portable_step_attachment_survives_project_relocation(self) -> None:
        import pcbnew

        from ..model_export import check_component_coverage
        from .models import attach_models
        from .project import write_project

        circuit = sample_board()
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            original = root / "original"
            write_project(circuit, original, "fixture")
            attach_models(circuit, original / "fixture.kicad_pcb")
            relocated = root / "relocated"
            original.rename(relocated)
            board = pcbnew.LoadBoard(str(relocated / "fixture.kicad_pcb"))
            footprint = board.FindFootprintByReference("U1")
            assert footprint is not None
            self.assertEqual(len(footprint.Models()), 1)
            self.assertGreater((relocated / "models/TEST.step").stat().st_size, 0)
            glb = relocated / "fixture.glb"
            subprocess.run(
                (
                    "kicad-cli",
                    "pcb",
                    "export",
                    "glb",
                    "-o",
                    str(glb),
                    str(relocated / "fixture.kicad_pcb"),
                ),
                check=True,
                capture_output=True,
                text=True,
                timeout=60,
            )
            check_component_coverage(glb, {"U1"})
