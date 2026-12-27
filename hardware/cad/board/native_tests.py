"""Runs the tests that need Blender on a board made from the shared contract alone.

Role: shows in minutes whether the enclosure can be built, assembled and exported, without
the export of `hardware/pcb` and without the pictures. Generation runs the same tests again
on the published files. The assembly is built once; then every test module gets its own
Blender, a few at a time.

Run: PYTHONPATH=hardware python3 -m cad.board.native_tests /opt/blender/blender
"""

from __future__ import annotations

import argparse
import subprocess
import sys
import tempfile
from collections.abc import Callable, Iterable, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

# Blender does not inherit PYTHONPATH unless explicitly configured.
HARDWARE_ROOT = Path(__file__).resolve().parents[2]
if str(HARDWARE_ROOT) not in sys.path:
    sys.path.insert(0, str(HARDWARE_ROOT))

from cad.harness.base.generation import blender_command

TESTS = Path(__file__).resolve().parent / "tests" / "blender"
BUILD = "build"
# One Blender takes about half a gigabyte.
_AT_ONCE = 3

Run = Callable[[str], subprocess.CompletedProcess[str]]


def modules_named(names: Iterable[str] = ()) -> tuple[str, ...]:
    """The file names of all native tests, or of those that contain one of the names."""
    every = sorted(path.name for path in TESTS.glob("*_test.py"))
    wanted = tuple(names)
    chosen = tuple(
        name for name in every if not wanted or any(part in name for part in wanted)
    )
    if not chosen:
        raise ValueError(f"No native test is called {' or '.join(wanted)}")
    return chosen


def failures(
    run: Run, modules: Iterable[str], at_once: int = _AT_ONCE
) -> dict[str, str]:
    """Build once, then run the modules side by side; what each failed task printed."""
    build = run(BUILD)
    if build.returncode:
        return {BUILD: build.stdout + build.stderr}
    with ThreadPoolExecutor(at_once) as pool:
        tasks = {module: pool.submit(run, module) for module in modules}
    results = {module: task.result() for module, task in tasks.items()}
    return {
        module: result.stdout + result.stderr
        for module, result in results.items()
        if result.returncode
    }


def _in_blender(task: str, directory: Path) -> None:
    """One task of a Blender process: build the assembly or run one test module."""
    import bpy

    from cad.board import worker
    from cad.board.board import Board
    from cad.board.tests.blender import stand_in_export
    from cad.harness.base.blender.testing import run_tests

    if task == BUILD:
        stand_in_export.write_stand_in(directory)
        worker.build_models(
            Board(source=directory / stand_in_export.MODEL_FILE), directory
        )
        return
    bpy.ops.wm.open_mainfile(filepath=str(directory / worker.ASSEMBLY_FILE))
    run_tests(TESTS, task)


def _from_command_line() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("blender", type=Path)
    parser.add_argument("names", nargs="*", help="parts of the test files to run")

    class Options(argparse.Namespace):
        blender: Path = Path("/opt/blender/blender")
        names: Sequence[str] = ()

    options = parser.parse_args(namespace=Options())
    modules = modules_named(options.names)
    with tempfile.TemporaryDirectory(prefix="chess-cad-") as directory:

        def run(task: str) -> subprocess.CompletedProcess[str]:
            command = blender_command(
                options.blender, Path(__file__).resolve(), task, directory
            )
            return subprocess.run(command, capture_output=True, text=True, check=False)

        failed = failures(run, modules)
    if failed:
        raise SystemExit(
            "\n".join(
                (*failed.values(), f"Native CAD tests failed: {', '.join(failed)}")
            )
        )


if __name__ == "__main__":
    if "--" in sys.argv:
        task, directory = sys.argv[sys.argv.index("--") + 1 :]
        _in_blender(task, Path(directory))
    else:
        _from_command_line()
