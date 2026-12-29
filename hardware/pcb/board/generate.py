"""Generate the KiCad project of the board and its review files from the circuit.

Run: PYTHONPATH=hardware python3 -m pcb.board.generate.
The harness owns conversion and checks; this file states their execution order.
"""

from __future__ import annotations

import argparse
import subprocess
from pathlib import Path

from build_support import staged_output

from pcb.board.assembly import PcbSnapshot
from pcb.board.board import Board
from pcb.board.copper_checks import check_limits, copper_limits
from pcb.board.markings import PRINT_NOTE
from pcb.board.order_file_checks import compare_order_files
from pcb.harness import Side
from pcb.harness.base.pcbnew.design_rules import write_rules
from pcb.harness.base.pcbnew.ignored_checks import require_explained_checks
from pcb.harness.base.pcbnew.model_export import source_digest
from pcb.harness.base.pcbnew.render.assembly import write_assembly
from pcb.harness.base.pcbnew.render.assembly_drawing import write_assembly_drawings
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
    three_d_picture,
)
from pcb.harness.base.pcbnew.render.project import write_schematic_project
from pcb.harness.base.pcbnew.render.report import hash_tests, write_report
from pcb.harness.base.spice.render.suite import run_suite
from pcb.harness.checks.pcbnew.netlist import apply_netlist
from pcb.harness.checks.pcbnew.reports import (
    GENERATED_FOOTPRINTS,
    ErcAllowance,
    check_erc,
    check_routed_copper,
    check_schematic_parity,
)
from shared import dimensions

GENERATED = Path(__file__).resolve().parents[1] / "generated"
NAME = "chess-board"
TESTS = Path(__file__).resolve().parent / "tests"
# Every other finding of KiCad's electrical rules stops the export.
ERC_ALLOWANCES: tuple[ErcAllowance, ...] = (GENERATED_FOOTPRINTS,)
# How a person at PCBWay finds the layers of `stackup.py` in PCBWay's table: number of
# layers, thickness, number of the row, and what is in it. PCBWay has no shorter name.
STACK_NAME = "PCBWay 6 layers, 1.6 mm, No. 1 (1 oz inside, 2116 / 7628 / 2116)"


def run(directory: Path, *arguments: str) -> None:
    """Fail on tool errors; append diagnostics to the staged generation log."""
    result = subprocess.run(
        arguments, capture_output=True, text=True, check=False, timeout=120
    )
    with (directory / "generation.log").open("a") as log:
        log.write(" ".join(arguments) + "\n" + result.stdout + result.stderr)
    if result.returncode:
        raise RuntimeError(f"{arguments[0]} failed: {result.stdout}{result.stderr}")


def draw_board(
    directory: Path, board_path: Path, side: str, layers: str, *, mirror: bool = False
) -> None:
    """Export these layers as `board-<side>.svg`; mirrored, as seen from below."""
    run(
        directory,
        *("kicad-cli", "pcb", "export", "svg", "--mode-single"),
        *("--page-size-mode", "2", "--fit-page-to-board", "--exclude-drawing-sheet"),
        *(("--mirror",) if mirror else ()),
        *("--layers", layers),
        *("-o", str(directory / f"board-{side}.svg")),
        str(board_path),
    )


def check_electrical_rules(directory: Path, schematic: Path) -> None:
    """Let KiCad compare the roles of all pins that share a net."""
    report = directory / "erc.json"
    run(
        directory,
        "kicad-cli",
        "sch",
        "erc",
        "--format",
        "json",
        "--severity-all",
        "-o",
        str(report),
        str(schematic),
    )
    check_erc(report, ERC_ALLOWANCES)


def check_copper(directory: Path, declaration: Board, board_path: Path) -> None:
    """Judge what KiCad's own rules do not, and log the calculated values."""
    readings = check_limits(copper_limits(declaration), board_path)
    with (directory / "generation.log").open("a") as log:
        log.writelines(
            f"calculated from {board_path.name}: {line}\n" for line in readings
        )


def check_order_files(directory: Path, declaration: Board) -> None:
    """Read the finished files back as a factory would, and compare them with the circuit."""
    comparison = compare_order_files(declaration, directory, NAME)
    if comparison.findings:
        shown = "\n".join(f"  {finding}" for finding in comparison.findings[:10])
        raise ValueError(
            f"the order files differ from the circuit in {len(comparison.findings)} "
            f"places:\n{shown}"
        )
    with (directory / "generation.log").open("a") as log:
        log.write(f"read from the order files: {comparison.summary}\n")


def circuit_findings(generated: Path) -> tuple[str, ...]:
    """What the release command asks about files that were generated earlier."""
    declaration = Board()
    declaration.route()
    return compare_order_files(declaration, generated, NAME).findings


def generate(destination: Path = GENERATED) -> Path:
    """Publish the complete export set, preserving previous output on failure."""
    expected_source = source_digest()
    declaration = Board()
    declaration.route()
    with staged_output(destination) as stage:
        write_schematic_project(declaration, stage, NAME)
        tested = {"tests": hash_tests(TESTS)}
        electrical_checks = run_suite(TESTS, stage / "electrical-checks") | tested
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
        check_electrical_rules(stage, schematic_path)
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
        require_explained_checks(stage / f"{NAME}.kicad_pro")
        check_copper(stage, declaration, board_path)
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
        draw_board(stage, board_path, "top", "F.Cu,F.SilkS,F.Fab,Edge.Cuts")
        draw_board(
            stage, board_path, "bottom", "B.Cu,B.SilkS,B.Fab,Edge.Cuts", mirror=True
        )
        draw_board(
            stage, board_path, "routing", routing_picture_layers(declaration.layout)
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
        for side in Side:
            picture = stage / f"board-3d-{side}.png"
            run(stage, *three_d_picture(board_path, picture, side))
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
        write_assembly(declaration, stage, PRINT_NOTE)
        write_assembly_drawings(declaration, board_path, stage, PRINT_NOTE, run)
        write_fabrication(
            declaration,
            board_path,
            stage,
            FabricationPackage(
                NAME, declaration.fabrication_pending, STACK_NAME, PRINT_NOTE
            ),
            run,
        )
        check_order_files(stage, declaration)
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
