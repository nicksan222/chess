"""Generate the chess board project and review outputs from its new circuit.

Run: PYTHONPATH=hardware python3 -m pcb.board.generate.
The harness owns conversion and checks; this file states their execution order.
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

import pcbnew
from build_support import staged_output

from pcb.board.assembly import PcbSnapshot
from pcb.board.board import Board
from pcb.harness.base.pcbnew.design_rules import write_rules
from pcb.harness.base.pcbnew.model_export import source_digest
from pcb.harness.base.pcbnew.render.assembly import write_assembly
from pcb.harness.base.pcbnew.render.bom import write_bom
from pcb.harness.base.pcbnew.render.connections import write_connections
from pcb.harness.base.pcbnew.render.fabrication import (
    FabricationPackage,
    write_fabrication,
)
from pcb.harness.base.pcbnew.render.fill import fill_planes
from pcb.harness.base.pcbnew.render.models import attach_models, record_export
from pcb.harness.base.pcbnew.render.preview import (
    prepare_svg,
    routing_picture_layers,
)
from pcb.harness.base.pcbnew.render.project import write_schematic_project
from pcb.harness.base.pcbnew.render.report import write_report
from pcb.harness.base.spice.render.suite import run_suite
from pcb.harness.checks.pcbnew.netlist import apply_netlist
from pcb.harness.checks.pcbnew.planes import check_planes
from pcb.harness.checks.pcbnew.reports import (
    ErcAllowance,
    check_erc,
    check_routed_copper,
    check_schematic_parity,
)
from shared import dimensions

GENERATED = Path(__file__).resolve().parents[1] / "generated"
NAME = "chess-board"
# The electrical-rule report is judged as soon as this lists the explained
# findings, if only as an empty tuple. That needs pin roles on every placed part.
ERC_ALLOWANCES: tuple[ErcAllowance, ...] | None = None


def run(directory: Path, *arguments: str) -> None:
    """Fail on tool errors; append diagnostics to the staged generation log."""
    result = subprocess.run(
        arguments, capture_output=True, text=True, check=False, timeout=120
    )
    with (directory / "generation.log").open("a") as log:
        log.write(" ".join(arguments) + "\n" + result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError(f"{arguments[0]} failed: {result.stdout}{result.stderr}")


def check_copper(board_path: Path) -> None:
    """Judge what KiCad's own rules do not: the copper that routing left behind."""
    check_planes(pcbnew.LoadBoard(str(board_path)))


def generate(destination: Path = GENERATED) -> Path:
    """Publish the complete export set, preserving previous output on failure."""
    expected_source = source_digest()
    declaration = Board()
    declaration.route()
    with staged_output(destination) as stage:
        write_schematic_project(declaration, stage, NAME)
        electrical_checks = run_suite(
            Path(__file__).resolve().parent / "tests", stage / "electrical-checks"
        )
        if electrical_checks["complete"] is not True:
            raise ValueError("board electrical checks are incomplete")
        write_bom(declaration, stage / "bom.csv")
        board_path = stage / f"{NAME}.kicad_pcb"
        schematic_path = stage / f"{NAME}.kicad_sch"
        netlist_path = stage / "netlist.xml"
        run(
            stage,
            "kicad-cli",
            "sch",
            "export",
            "netlist",
            "--format",
            "kicadxml",
            "-o",
            str(netlist_path),
            str(schematic_path),
        )
        apply_netlist(declaration, netlist_path, board_path, stage / "netlist.json")
        write_rules(declaration, declaration.design_rules, stage, NAME)
        fill_planes(board_path)
        attach_models(declaration, board_path)
        write_connections(declaration, board_path, stage / "board-connections.svg")
        run(
            stage,
            "kicad-cli",
            "sch",
            "erc",
            "--format",
            "json",
            "--severity-all",
            "-o",
            str(stage / "erc.json"),
            str(schematic_path),
        )
        if ERC_ALLOWANCES is not None:
            check_erc(stage / "erc.json", ERC_ALLOWANCES)
        run(
            stage,
            "kicad-cli",
            "pcb",
            "drc",
            "--format",
            "json",
            "--severity-all",
            "--schematic-parity",
            "-o",
            str(stage / "drc.json"),
            str(board_path),
        )
        check_schematic_parity(stage / "drc.json")
        check_routed_copper(stage / "drc.json")
        check_copper(board_path)
        run(
            stage,
            "kicad-cli",
            "sch",
            "export",
            "pdf",
            "-o",
            str(stage / "schematic.pdf"),
            str(schematic_path),
        )
        run(
            stage,
            "kicad-cli",
            "sch",
            "export",
            "svg",
            "-o",
            str(stage / "schematic"),
            str(schematic_path),
        )
        run(
            stage,
            "kicad-cli",
            "pcb",
            "export",
            "svg",
            "--mode-single",
            "--page-size-mode",
            "2",
            "--fit-page-to-board",
            "--exclude-drawing-sheet",
            "--layers",
            "F.Cu,F.SilkS,F.Fab,Edge.Cuts",
            "-o",
            str(stage / "board-top.svg"),
            str(board_path),
        )
        run(
            stage,
            "kicad-cli",
            "pcb",
            "export",
            "svg",
            "--mode-single",
            "--page-size-mode",
            "2",
            "--fit-page-to-board",
            "--exclude-drawing-sheet",
            "--mirror",
            "--layers",
            "B.Cu,B.SilkS,B.Fab,Edge.Cuts",
            "-o",
            str(stage / "board-bottom.svg"),
            str(board_path),
        )
        run(
            stage,
            "kicad-cli",
            "pcb",
            "export",
            "svg",
            "--mode-single",
            "--page-size-mode",
            "2",
            "--fit-page-to-board",
            "--exclude-drawing-sheet",
            "--layers",
            routing_picture_layers(declaration.layout),
            "-o",
            str(stage / "board-routing.svg"),
            str(board_path),
        )
        for side in ("top", "bottom", "routing"):
            prepare_svg(stage / f"board-{side}.svg", side)
            run(
                stage,
                "rsvg-convert",
                "--width",
                "1600",
                "-o",
                str(stage / f"board-{side}.png"),
                str(stage / f"board-{side}.svg"),
            )
        run(
            stage,
            "kicad-cli",
            "pcb",
            "export",
            "glb",
            "--user-origin",
            f"{dimensions.PCB_SIZE_MM[0] / 2}x{dimensions.PCB_SIZE_MM[1] / 2}mm",
            "--include-tracks",
            "--include-pads",
            "--include-zones",
            "--include-silkscreen",
            "--include-soldermask",
            "-o",
            str(stage / f"{NAME}.glb"),
            str(board_path),
        )
        record_export(
            declaration,
            board_path,
            stage / f"{NAME}.glb",
            PcbSnapshot.from_board(declaration),
            expected_source,
        )
        run(
            stage,
            "kicad-cli",
            "pcb",
            "render",
            "--rotate",
            "-35,0,25",
            "-o",
            str(stage / "board-3d.png"),
            str(board_path),
        )
        run(
            stage,
            "kicad-cli",
            "pcb",
            "export",
            "pos",
            "--format",
            "csv",
            "--units",
            "mm",
            "-o",
            str(stage / "positions.csv"),
            str(board_path),
        )
        write_assembly(declaration, stage)
        write_fabrication(
            declaration,
            board_path,
            stage,
            FabricationPackage(NAME, declaration.fabrication_pending),
            run,
        )
        write_report(
            declaration, stage, NAME, declaration.fabrication_pending, electrical_checks
        )
        if source_digest() != expected_source:
            raise RuntimeError(
                "PCB source changed during generation; refusing publication"
            )
    return destination / f"{NAME}.kicad_pro"


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=GENERATED)

    class Options(argparse.Namespace):
        output: Path = GENERATED

    options = parser.parse_args(namespace=Options())
    print(generate(options.output))
