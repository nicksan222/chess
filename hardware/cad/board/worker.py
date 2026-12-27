"""What runs inside Blender: build, check, assemble, export and photograph one board."""

from __future__ import annotations

from collections.abc import Callable, Generator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

import bpy

from cad.board.assembly_order import bundle_of
from cad.board.board import Board
from cad.board.views import FINISHED, VIEWS, View, shown
from cad.harness.base.blender import assembly, studio
from cad.harness.base.blender.fit import FitReport
from cad.harness.base.blender.print_files import PrintFile, write_print_files
from cad.harness.checks.clearance import violations
from shared import dimensions

ASSEMBLY_FILE = "board-assembly.blend"


@dataclass(frozen=True, slots=True)
class Models:
    """What the checks of the finished models measured."""

    print_files: tuple[PrintFile, ...]
    fit: FitReport


def build_models(board: Board, output: Path) -> Models:
    """Printed parts, their print files and the assembly, each checked when it is made."""
    dimensions.validate()
    if faults := violations(board.pcb_definition):
        raise RuntimeError(f"The circuit board does not fit the assembly: {faults}")
    print_files = [
        file
        for part in board.printable_components()
        for file in write_print_files(
            part, assembly.save_printed_part(part, output), output
        )
    ]
    fit = assembly.assemble(board.components(), output)
    with posed(FINISHED):
        bpy.ops.wm.save_as_mainfile(filepath=str(output / ASSEMBLY_FILE))
    return Models(tuple(print_files), fit)


def open_assembly(directory: Path) -> None:
    """Open the saved assembly in place of whatever is open."""
    bpy.ops.wm.open_mainfile(filepath=str(directory / ASSEMBLY_FILE))


def take_pictures(
    output: Path, take: Callable[[Path], None] = studio.take_picture
) -> tuple[str, ...]:
    """Every published view of the open assembly; returns the file names."""
    for view in VIEWS:
        with posed(view):
            take(output / view.file_name)
    return tuple(view.file_name for view in VIEWS)


def assembled_objects() -> list[bpy.types.Object]:
    """Every object of the product in the open assembly, without the studio."""
    return [
        part
        for name in assembly.COLLECTIONS
        for part in bpy.data.collections[name].all_objects
    ]


@contextmanager
def posed(view: View) -> Generator[list[bpy.types.Object]]:
    """Lift and hide parts for one picture and set the studio up around what it shows.

    Afterwards every part is back on its seat; the studio stays as it is.
    """
    parts, wanted = assembled_objects(), shown(view)
    hidden = {part: part.hide_render for part in parts}
    try:
        for part in parts:
            bundle = bundle_of(part.name)
            part.hide_render |= bundle not in wanted
            # Parts of the circuit board follow their parent.
            if not part.parent:
                part.delta_location.z = view.lifts.get(bundle, 0.0)
        visible = [
            part for part in parts if part.type == "MESH" and not part.hide_render
        ]
        studio.set_up(
            visible, view.towards_camera, view.size_px, turned_over=view.turned_over
        )
        yield visible
    finally:
        for part, was_hidden in hidden.items():
            part.hide_render = was_hidden
            part.delta_location.z = 0.0
        bpy.context.view_layer.update()
