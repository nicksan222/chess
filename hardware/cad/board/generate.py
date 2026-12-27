"""One entry point for the CAD models, assembly and review renders.

Run: PYTHONPATH=hardware python3 -m cad.board.generate /opt/blender/blender.
The same file acts as Blender's worker when given an output directory after --.
"""

from __future__ import annotations

import argparse
import json
import platform
import sys
from dataclasses import asdict
from pathlib import Path

# Blender does not inherit PYTHONPATH unless explicitly configured.
HARDWARE_ROOT = Path(__file__).resolve().parents[2]
if str(HARDWARE_ROOT) not in sys.path:
    sys.path.insert(0, str(HARDWARE_ROOT))

from cad.board.board import Board
from cad.harness.base.generation import publish
from cad.harness.base.pcb import PcbSnapshot

GENERATED = Path(__file__).resolve().parents[1] / "generated"
NATIVE_TESTS = Path(__file__).resolve().parent / "tests" / "blender"

README = """# Generated CAD

Source: `cad.board.board.Board()`. Regenerate with
`just --justfile hardware/cad/justfile generate`; never edit these files.

- `board-case`, `tile-plate`, `hatch-cover`: the three printed parts as Blender model,
  picture and STL file. STL coordinates are millimetres, and every part lies on the bed at
  height 0 the way it is printed.
- `tile-plate-dark.stl` and `tile-plate-light.stl`: the same plate split at its change of
  colour, for a service that wants one file per colour. Use the whole plate or these two.
- `board-assembly`: the exact printed meshes with the circuit board from KiCad's checked
  `chess-board.glb` and all bought parts, finished, pulled apart and from below.
- `manifest.json`: what the mesh, fit and native checks measured.

Bought parts are drawn as boxes of the largest size their maker allows. These are checks of
shapes, no proof of a physical fit, of shrinkage or of approval for manufacture.
"""


def generate(blender: Path, destination: Path = GENERATED) -> None:
    from cad.harness.base.pcb_export import prepare_export

    publish(
        blender,
        Path(__file__).resolve(),
        destination,
        prepare=prepare_export,
    )


def run_in_blender(output: Path) -> None:
    """Build, check, test and photograph everything that is published."""
    import bpy

    from cad.board import worker
    from cad.harness.base.blender.fit import NOISE_MM3
    from cad.harness.base.blender.testing import run_tests
    from cad.harness.base.provenance import record_provenance

    board = Board(
        PcbSnapshot.read(output / "pcb-components.json"), output / "chess-board.glb"
    )
    models = worker.build_models(board, output)
    # The tests and the pictures use the file that is published, not the open scene; a test
    # that leaves something behind cannot show up in a picture.
    worker.open_assembly(output)
    native_tests = run_tests(NATIVE_TESTS)
    worker.open_assembly(output)
    pictures = worker.take_pictures(output)
    (output / "README.md").write_text(README)
    manifest: dict[str, object] = {
        "checks_passed": True,
        "pcb_geometry_source": "chess-board.glb",
        "pcb_geometry_rebuilt": False,
        "pcb_model_report": "3d-models.json",
        "native_board_tests": native_tests,
        "native_tests_reopened_artifact": worker.ASSEMBLY_FILE,
        "blender_runtime": {
            "version": bpy.app.version_string,
            "build_hash": bpy.app.build_hash.decode(),
            "version_cycle": bpy.app.version_cycle,
            "python_version": platform.python_version(),
        },
        "components": len(board.components()),
        "pcb_components": len(board.pcb_parts),
        "print_files": [asdict(file) for file in models.print_files],
        "colour_changes": [
            {
                "part": part.output_name,
                "above_bed_mm": round(change.above_bed_mm, 3),
                "below": change.below,
                "above": change.above,
            }
            for part in board.printable_components()
            if (change := part.colour_change) is not None
        ],
        "assembly": {
            "fit_checks": models.fit.pairs,
            "largest_overlap_mm3": models.fit.largest_mm3,
            "fit_noise_tolerance_mm3": NOISE_MM3,
            "interface_allowances": (
                "solids of one bought product and joints that the parts declare"
            ),
        },
        "outputs": [
            *(f"{part.output_name}.blend" for part in board.printable_components()),
            *(file.name for file in models.print_files),
            worker.ASSEMBLY_FILE,
            *pictures,
            "pcb-components.json",
            "chess-board.glb",
            "3d-models.json",
            "README.md",
        ],
        "manufacturing_approved": False,
        "remaining": (
            "Calibrated print, material shrinkage and physical clearance verification "
            "remain pending."
        ),
    }
    record_provenance(output, manifest)
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2) + "\n")


if __name__ == "__main__":
    if "--" in sys.argv:
        arguments = sys.argv[sys.argv.index("--") + 1 :]
        if len(arguments) != 1:
            raise RuntimeError("Blender worker expects one output directory")
        run_in_blender(Path(arguments[0]).resolve())
    else:
        parser = argparse.ArgumentParser(description=__doc__)
        parser.add_argument("blender", type=Path)

        class Options(argparse.Namespace):
            blender: Path = Path("/opt/blender/blender")

        options = parser.parse_args(namespace=Options())
        generate(options.blender)
