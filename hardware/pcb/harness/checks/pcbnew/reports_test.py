"""The report gates must reject findings, and must not trust stale exceptions."""

import json
import tempfile
import unittest
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import replace
from pathlib import Path

from pcb.harness.base.connections import Endpoint

from .reports import ErcAllowance, check_erc, check_routed_copper


class CopperReportTest(unittest.TestCase):
    def test_rejects_clearance_errors_and_airwires(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "drc.json"
            for failure in ("violations", "unconnected_items"):
                with self.subTest(failure=failure):
                    report: dict[str, list[str]] = {
                        "violations": [],
                        "unconnected_items": [],
                    }
                    report[failure] = ["finding"]
                    path.write_text(json.dumps(report))
                    with self.assertRaisesRegex(ValueError, failure):
                        check_routed_copper(path)
            path.write_text(json.dumps({"violations": [], "unconnected_items": []}))
            check_routed_copper(path)


def pin(reference: str, number: str) -> str:
    """How KiCad 9 names a pin in its electrical-rule report."""
    return f"Symbol {reference} Pin {number} [OUT, Output, Line]"


@contextmanager
def erc_report(*violations: tuple[str, tuple[str, ...]]) -> Generator[Path]:
    """Write an electrical-rule report with one sheet of (rule, items) findings."""
    with tempfile.TemporaryDirectory() as directory:
        path = Path(directory) / "erc.json"
        path.write_text(
            json.dumps(
                {
                    "sheets": [
                        {"path": "/", "violations": []},
                        {
                            "path": "/components-01/",
                            "violations": [
                                {
                                    "type": rule,
                                    "severity": "warning",
                                    "description": "pins disagree",
                                    "items": [{"description": item} for item in items],
                                }
                                for rule, items in violations
                            ],
                        },
                    ]
                }
            )
        )
        yield path


class ElectricalReportTest(unittest.TestCase):
    CONFLICT = ("pin_to_pin", (pin("U1", "5"), pin("U2", "6")))
    EXPLAINED = ErcAllowance(
        "pin_to_pin",
        "both drivers are never enabled together",
        (Endpoint("U1", "5"), Endpoint("U2", "6")),
    )

    def test_a_clean_report_passes(self) -> None:
        with erc_report() as report:
            check_erc(report)

    def test_any_finding_fails_and_is_named_with_its_sheet(self) -> None:
        """Warnings count: a severity is a display choice, not an explanation."""
        with (
            erc_report(self.CONFLICT) as report,
            self.assertRaisesRegex(
                ValueError, r"1 electrical-rule .*\n.*/components-01/ pin_to_pin.*U1"
            ),
        ):
            check_erc(report)

    def test_an_explained_finding_is_accepted(self) -> None:
        with erc_report(self.CONFLICT) as report:
            check_erc(report, (self.EXPLAINED,))

    def test_an_allowance_covers_only_its_own_pins_and_rule(self) -> None:
        for finding in (
            ("pin_to_pin", (pin("U1", "50"), pin("U2", "6"))),
            ("power_pin_not_driven", (pin("U1", "5"),)),
        ):
            with (
                self.subTest(finding=finding),
                erc_report(self.CONFLICT, finding) as report,
                self.assertRaisesRegex(ValueError, "1 electrical-rule findings"),
            ):
                check_erc(report, (self.EXPLAINED,))

    def test_an_allowance_names_every_pin_of_its_finding(self) -> None:
        """Naming one pin would also excuse whatever else is joined to it later."""
        half = replace(self.EXPLAINED, pins=(Endpoint("U1", "5"),))
        with (
            erc_report(self.CONFLICT) as report,
            self.assertRaisesRegex(ValueError, "1 electrical-rule findings"),
        ):
            check_erc(report, (half,))

    def test_a_rule_wide_allowance_cannot_hide_a_pin_fault(self) -> None:
        wide = ErcAllowance("pin_to_pin", "too broad to be true")
        with (
            erc_report(self.CONFLICT) as report,
            self.assertRaisesRegex(ValueError, "1 electrical-rule findings"),
        ):
            check_erc(report, (wide,))

    def test_a_finding_without_pins_can_be_explained_once_for_all_parts(self) -> None:
        links = tuple(
            ("footprint_link_issues", (f"Symbol {reference} [CAP_100N]",))
            for reference in ("C1", "C2")
        )
        explained = ErcAllowance("footprint_link_issues", "footprints are generated")
        with erc_report(*links) as report:
            check_erc(report, (explained,))

    def test_a_net_that_goes_nowhere_cannot_be_explained(self) -> None:
        """Its one pin should be a no-connect; KiCad names only the net's label."""
        dangling = ("global_label_dangling", ("Global Label 'SPARE'",))
        explained = ErcAllowance("global_label_dangling", "nothing to join yet")
        with (
            erc_report(dangling) as report,
            self.assertRaisesRegex(ValueError, "global_label_dangling.*SPARE"),
        ):
            check_erc(report, (explained,))

    def test_an_allowance_for_a_vanished_finding_is_an_error(self) -> None:
        with (
            erc_report() as report,
            self.assertRaisesRegex(ValueError, "unused ERC allowance.*U1"),
        ):
            check_erc(report, (self.EXPLAINED,))

    def test_an_allowance_needs_a_reason(self) -> None:
        with self.assertRaisesRegex(ValueError, "reason"):
            ErcAllowance("pin_to_pin", " ")
