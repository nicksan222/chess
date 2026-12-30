"""The questions of each stage, in the order in which a person would settle them."""

from collections.abc import Callable, Iterable, Iterator, Mapping
from dataclasses import dataclass
from datetime import date
from pathlib import Path
from typing import cast

from pcb.harness.checks.pcbnew.reports import ErcAllowance
from shared.swapping import swap_findings

from .accepted_parts import Acceptance, acceptance_findings, acceptance_notes
from .bench import (
    BEFORE_ORDER,
    ON_PROTOTYPE,
    BenchCheck,
    assumption_findings,
    bench_findings,
)
from .gate import Gate, Stage, judge
from .order_files import order_file_findings, placed_products
from .outputs import (
    board_check_findings,
    declared_work_findings,
    electrical_rule_findings,
    freshness_findings,
    printed_part_findings,
    rule_check_findings,
)
from .reading import read_object
from .sourcing import BOARDS, MAX_AGE, board_demands, kit_demands, sourcing_findings

_GENERATE = "correct the board, run `just pcb` and commit the output"


@dataclass(frozen=True)
class ReleaseCase:
    """Everything the gates look at. Tests hand them a small example instead."""

    name: str
    generated: Path
    tests: Path  # The circuit tests whose results the export must hold.
    printed_parts: Path
    evidence: Path
    today: date
    source_digest: str
    uncommitted: tuple[str, ...]
    erc_allowances: tuple[ErcAllowance, ...] | None  # None: nobody judged the report.
    accepted_parts: Mapping[str, Acceptance]
    assumptions: Mapping[str, str]
    # Reads the order files in a folder back and compares them with the circuit.
    circuit_findings: Callable[[Path], Iterable[str]] | None = None


def gates(stage: Stage, case: ReleaseCase) -> tuple[Gate, ...]:
    """Answer every question of the stage. The proven stage repeats the first one."""
    prototype = _prototype_gates(case)
    return prototype if stage is Stage.PROTOTYPE else prototype + _bench_gates(case)


def _prototype_gates(case: ReleaseCase) -> tuple[Gate, ...]:
    """What a computer can decide about the files."""
    generated = case.generated
    return (
        judge(
            "Committed output",
            lambda: _output_findings(case),
            met="made from this source, unchanged since, and committed",
            remedy="run `just pcb` and then `just cad`, and commit the source "
            "together with its output",
        ),
        judge(
            "KiCad rule check",
            lambda: rule_check_findings(generated),
            met="no violation, no open connection, board and schematic agree",
            remedy=_GENERATE,
        ),
        judge(
            "KiCad electrical check",
            lambda: electrical_rule_findings(generated, case.erc_allowances),
            met="no finding without a written reason",
            remedy="correct the circuit, or explain a finding in `ERC_ALLOWANCES` in "
            "hardware/pcb/board/generate.py, then generate again",
        ),
        judge(
            "Board checks",
            lambda: board_check_findings(generated, case.tests),
            met="every circuit test of the board passed and is on record",
            remedy=_GENERATE,
        ),
        judge(
            "Declared work",
            lambda: declared_work_findings(generated),
            met="the board lists no open work",
            remedy="finish it and remove it from `fabrication_pending` in "
            "hardware/pcb/board/board.py",
        ),
        judge(
            "Sourcing",
            lambda: _part_findings(case),
            met=f"every part can be bought for {BOARDS} boards, "
            f"by pages of the last {MAX_AGE.days} days, and says what replaces it; "
            "screws and other standard hardware were not looked up",
            remedy="read the shop's page again and update the part's file in "
            "hardware/shared/components, or choose another part; then run `just pcb` "
            "again, because the lists are made from these files. Only the owner may "
            "accept a part that no page calls active: in "
            "hardware/pcb/release/accepted_parts.py, with their reason and the date",
            notes=acceptance_notes(case.accepted_parts),
        ),
        judge(
            "Order files",
            lambda: _order_findings(case),
            met="complete, all of them describe the same board, and their copper joins "
            "exactly the pins that the circuit joins",
            remedy=_GENERATE,
        ),
        judge(
            "Printed parts",
            lambda: printed_part_findings(case.printed_parts),
            met="made from this source, around this circuit board, and unchanged since",
            remedy="run `just cad` and commit the output",
        ),
    )


def _output_findings(case: ReleaseCase) -> Iterator[str]:
    for path in case.uncommitted:
        yield f"{path}: not committed"
    yield from freshness_findings(case.generated, case.source_digest)


def _part_findings(case: ReleaseCase) -> Iterator[str]:
    """The loose parts first: their list needs no export that can be read."""
    loose = kit_demands()
    yield from sourcing_findings(loose, case.today, case.accepted_parts)
    yield from swap_findings(demand.spec for demand in loose)
    soldered = board_demands(placed_products(case.generated).values())
    yield from sourcing_findings(soldered, case.today, case.accepted_parts)
    yield from swap_findings(demand.spec for demand in soldered)
    yield from acceptance_findings(case.accepted_parts, loose + soldered)


def _order_findings(case: ReleaseCase) -> Iterator[str]:
    yield from order_file_findings(case.generated, case.name)
    if case.circuit_findings is None:
        yield "nobody compared the copper and the holes with the circuit"
    else:
        yield from case.circuit_findings(case.generated)


def _bench_gates(case: ReleaseCase) -> tuple[Gate, ...]:
    """What only measurements can show."""
    return (
        *(
            _bench_gate(
                check,
                lambda check=check: bench_findings(check, case.evidence, case.today),
            )
            for check in BEFORE_ORDER
        ),
        *(
            _bench_gate(
                check,
                lambda check=check: bench_findings(
                    check, case.evidence, case.today, _revision(case.generated)
                ),
            )
            for check in ON_PROTOTYPE
        ),
        judge(
            "Assumed dimensions",
            lambda: assumption_findings(case.assumptions),
            met="every dimension is confirmed",
            remedy="measure the part, correct the dimension if needed, and remove it "
            "from hardware/shared/dimensions/unverified.py",
        ),
    )


def _bench_gate(check: BenchCheck, findings: Callable[[], Iterable[str]]) -> Gate:
    return judge(
        f"Bench: {check.question}",
        findings,
        met=f"recorded in {check.name}.json",
        remedy=f"measure it as docs/bring-up.md describes and add {check.name}.json to "
        "hardware/pcb/board/evidence, with the fields that are listed at the top of "
        "hardware/pcb/release/bench.py",
    )


def _revision(generated: Path) -> str:
    """The revision printed on the board, which a record must name."""
    revision = cast(str | None, read_object(generated / "manifest.json")["revision"])
    if not revision:
        raise ValueError("the board declares no revision")
    return revision
