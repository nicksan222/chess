"""Judge KiCad's ERC and DRC reports without suppressing a finding."""

import json
import re
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import TypedDict, cast

from pcb.harness.base.connections import Endpoint


def check_schematic_parity(path: Path) -> None:
    """Reject missing parity results and any mismatch between saved outputs."""
    report = cast(dict[str, object], json.loads(path.read_text()))
    parity = cast(list[object], report["schematic_parity"])
    if parity:
        raise ValueError(f"KiCad reports {len(parity)} schematic/PCB parity findings")


def check_routed_copper(path: Path) -> None:
    """Require the saved board to pass DRC and have no remaining airwires."""
    report = cast(dict[str, object], json.loads(path.read_text()))
    for key in ("violations", "unconnected_items"):
        findings = cast(list[object], report[key])
        if findings:
            raise ValueError(
                f"KiCad reports {len(findings)} {key}: {json.dumps(findings[:3])}"
            )


class _ErcItem(TypedDict):
    description: str


class _ErcViolation(TypedDict):
    type: str
    description: str
    items: list[_ErcItem]


class _ErcSheet(TypedDict):
    path: str
    violations: list[_ErcViolation]


class _ErcReport(TypedDict):
    sheets: list[_ErcSheet]


_PIN = re.compile(r"^Symbol (\S+) Pin (\S+) \[")
_NET_LABEL = "Global Label "


@dataclass(frozen=True)
class ErcAllowance:
    """One electrical-rule finding that is accepted, and why.

    ``rule`` is KiCad's own name for the check, such as ``pin_to_pin``. A finding
    about pins is accepted only by an allowance that names exactly those pins, and
    one about a net without pins is never accepted. So an allowance cannot wave
    through a whole class of wiring faults, or a new fault on a pin it names.
    """

    rule: str
    reason: str
    pins: tuple[Endpoint, ...] = ()

    def __post_init__(self) -> None:
        if not self.rule.strip() or not self.reason.strip():
            raise ValueError("an ERC allowance needs a rule and a reason")

    def accepts(self, finding: "ErcFinding") -> bool:
        return (
            finding.rule == self.rule
            and finding.pins == frozenset(self.pins)
            and (bool(self.pins) or not finding.on_net)
        )


@dataclass(frozen=True)
class ErcFinding:
    """One line of KiCad's electrical-rule report."""

    rule: str
    sheet: str
    text: str
    pins: frozenset[Endpoint]
    on_net: bool

    def __str__(self) -> str:
        return f"{self.sheet} {self.rule}: {self.text}"


GENERATED_FOOTPRINTS = ErcAllowance(
    "footprint_link_issues",
    "Footprints are generated into the board, so no library holds them. "
    "The schematic parity check compares every symbol with its footprint.",
)


def erc_findings(report: Path) -> Iterator[ErcFinding]:
    """Read every finding of every sheet, whatever its severity."""
    content = cast(_ErcReport, json.loads(report.read_text()))
    for sheet in content["sheets"]:
        for violation in sheet["violations"]:
            items = tuple(item["description"] for item in violation["items"])
            yield ErcFinding(
                violation["type"],
                sheet["path"],
                " / ".join((violation["description"], *items)),
                frozenset(
                    Endpoint(match[1], match[2])
                    for match in map(_PIN.match, items)
                    if match is not None
                ),
                any(item.startswith(_NET_LABEL) for item in items),
            )


def check_erc(report: Path, allowed: tuple[ErcAllowance, ...] = ()) -> None:
    """Require a clean electrical-rule report, apart from explained findings.

    An allowance that matches nothing is an error too: the circuit has moved on
    and the exception would otherwise wait for an unrelated fault.
    """
    findings = tuple(erc_findings(report))
    open_findings = [
        finding
        for finding in findings
        if not any(allowance.accepts(finding) for allowance in allowed)
    ]
    if open_findings:
        shown = "\n".join(f"  {finding}" for finding in open_findings[:10])
        raise ValueError(
            f"KiCad reports {len(open_findings)} electrical-rule findings:\n{shown}"
        )
    for allowance in allowed:
        if not any(allowance.accepts(finding) for finding in findings):
            raise ValueError(f"unused ERC allowance: {allowance}")
