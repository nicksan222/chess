"""Whether the generated files belong to this source and passed their checks.

Everything is judged from the files a person would send away, not from a new run. The
generator already refuses to publish a faulty board; these questions catch files that
were edited, merged or left behind since.
"""

import subprocess
from collections.abc import Iterator
from pathlib import Path
from typing import cast

from cad.harness.base.provenance import artifacts_current
from pcb.harness.base.pcbnew.render.report import (
    OUTPUT_HASHES,
    hash_outputs,
    hash_tests,
)
from pcb.harness.checks.pcbnew.reports import (
    ErcAllowance,
    check_erc,
    check_routed_copper,
    check_schematic_parity,
    erc_findings,
)

from .reading import as_object, read_object

# KiCad saves the state of its windows beside a project. Git ignores it.
_WINDOW_STATE = ".kicad_prl"


def freshness_findings(generated: Path, source_digest: str) -> Iterator[str]:
    """Compare the export with the source, and every file with the finished export."""
    recorded = str(read_object(generated / "3d-models.json")["source_digest"])
    if recorded != source_digest:
        yield (
            f"generated from source {recorded[:12]}, "
            f"but the source is now {source_digest[:12]}"
        )
    expected = read_object(generated / OUTPUT_HASHES)
    actual = hash_outputs(generated)
    for name in sorted(expected.keys() | actual.keys()):
        if expected.get(name) != actual.get(name) and not name.endswith(_WINDOW_STATE):
            yield f"{name}: added, changed or removed since the export"


def uncommitted_files(repository: Path, paths: tuple[str, ...]) -> tuple[str, ...]:
    """What Git does not have yet below ``paths``, so nobody could look it up later."""
    status = subprocess.run(
        # Stated here, because a person's Git settings may hide new files.
        ("git", "status", "--porcelain", "--untracked-files=all", "--", *paths),
        cwd=repository,
        check=True,
        capture_output=True,
        text=True,
        timeout=60,
    )
    return tuple(line[3:] for line in status.stdout.splitlines())


def rule_check_findings(generated: Path) -> Iterator[str]:
    """KiCad's design rules, open connections and schematic parity."""
    for check in (check_routed_copper, check_schematic_parity):
        try:
            check(generated / "drc.json")
        except ValueError as error:
            yield str(error)


def electrical_rule_findings(
    generated: Path, allowances: tuple[ErcAllowance, ...] | None
) -> Iterator[str]:
    """KiCad's electrical rules. Without a list of allowances nobody has judged them."""
    report = generated / "erc.json"
    if allowances is None:
        count = sum(1 for _ in erc_findings(report))
        yield f"nobody has judged the {count} findings of KiCad's electrical check"
        return
    if not read_object(report)["sheets"]:
        yield "KiCad's electrical report covers no sheet"
    try:
        check_erc(report, allowances)
    except ValueError as error:
        yield str(error)


def board_check_findings(generated: Path, tests: Path) -> Iterator[str]:
    """The recorded circuit tests: all passed, and none changed since they ran."""
    results = read_object(generated / "electrical-checks/results.json")
    cases = cast(dict[str, dict[str, str]], as_object(results["cases"], "cases"))
    if results["complete"] is not True or not cases:
        yield "the recorded run is incomplete"
    for name, case in cases.items():
        if case["status"] != "passed":
            yield f"{name}: {case['status']}"
    # A case is named after its module, with the test's own parameters in brackets.
    ran = {part for name in cases for part in name.partition("[")[0].split(".")}
    for path in sorted((*tests.rglob("*_test.py"), *tests.rglob("test_*.py"))):
        if path.stem not in ran:
            yield f"{path.name}: no recorded result"
    yield from _changed_test_findings(generated, tests)


def _changed_test_findings(generated: Path, tests: Path) -> Iterator[str]:
    """The digest of the source leaves tests out, so a stricter limit needs this look."""
    manifest = read_object(generated / "manifest.json")
    checks = as_object(manifest["electrical_checks"], "electrical_checks")
    if "tests" not in checks:
        yield "the export does not say which circuit tests it ran"
        return
    expected, actual = as_object(checks["tests"], "tests"), hash_tests(tests)
    for name in sorted(expected.keys() | actual.keys()):
        if expected.get(name) != actual.get(name):
            yield f"{name}: changed since the recorded run"


def declared_work_findings(generated: Path) -> Iterator[str]:
    """The work that the board itself still lists as open."""
    yield from cast(list[str], read_object(generated / "manifest.json")["remaining"])


def printed_part_findings(printed_parts: Path) -> Iterator[str]:
    """The case, its source, and the circuit board that it was built around."""
    if not artifacts_current(printed_parts):
        yield (
            "the print files are incomplete, were changed, or belong to another source "
            "or another circuit board"
        )
