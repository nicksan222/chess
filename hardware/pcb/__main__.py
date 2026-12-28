"""Check, generate and release the board from the command line."""

import argparse
from datetime import datetime
from pathlib import Path

from pcb.board.board import Board
from pcb.board.generate import (
    ERC_ALLOWANCES,
    GENERATED,
    NAME,
    circuit_findings,
    generate,
)
from pcb.harness.base.pcbnew.model_export import source_digest
from pcb.harness.checks.run import check, quality
from pcb.release.accepted_parts import ACCEPTED_PARTS
from pcb.release.bench import EVIDENCE
from pcb.release.command import release
from pcb.release.gate import Stage
from pcb.release.gates import ReleaseCase
from pcb.release.outputs import uncommitted_files
from pcb.release.record import RECORDS
from shared.dimensions import UNVERIFIED_DIMENSIONS

PCB = Path(__file__).resolve().parent
# Everything that decides what is ordered or that a fingerprint of the generated files
# reads, and those files themselves.
RELEASED = (
    "hardware/pcb",
    "hardware/cad",
    "hardware/shared",
    "hardware/build_support.py",
    ".devcontainer",
    "pyproject.toml",
    "apps/firmware/tests/display/screenshots/main-menu.png",
)


class Options(argparse.Namespace):
    command: str = ""
    stage: Stage = Stage.PROTOTYPE


def _options() -> Options:
    parser = argparse.ArgumentParser(prog="pcb", description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    for name, text in (
        ("quality", "lint and type-check the sources"),
        ("check", "run every test, including the circuit simulations"),
        ("generate", "export the board and its order files"),
        ("review", "check the sources and then export"),
    ):
        commands.add_parser(name, help=text)
    command = commands.add_parser(
        "release", help="list what is open before an order; orders nothing"
    )
    command.add_argument("--stage", type=Stage, choices=tuple(Stage), required=True)
    return parser.parse_args(namespace=Options())


def _release_case() -> ReleaseCase:
    """The committed board, as it is today."""
    return ReleaseCase(
        name=NAME,
        generated=GENERATED,
        tests=PCB / "board/tests",
        printed_parts=PCB.parent / "cad/generated",
        evidence=EVIDENCE,
        today=datetime.now().astimezone().date(),
        source_digest=source_digest(),
        uncommitted=uncommitted_files(PCB.parents[1], RELEASED),
        erc_allowances=ERC_ALLOWANCES,
        accepted_parts=ACCEPTED_PARTS,
        assumptions=UNVERIFIED_DIMENSIONS,
        circuit_findings=circuit_findings,
    )


def main() -> None:
    options = _options()
    if options.command == "release":
        verdict = release(options.stage, _release_case(), RECORDS)
        print(verdict.text)
        if not verdict.met:
            raise SystemExit(1)
    if options.command in ("quality", "check", "review"):
        quality()
    if options.command in ("check", "review"):
        check(Board(), electrical=options.command == "check")
    if options.command in ("generate", "review"):
        print(generate())


if __name__ == "__main__":
    main()
