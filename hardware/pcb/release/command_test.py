"""The command lists what is open, records only a met stage, and claims no more."""

import json
import unittest
from dataclasses import replace
from datetime import timedelta
from pathlib import Path
from typing import cast
from unittest.mock import patch

from pcb.harness.base.pcbnew.render.report import hash_outputs
from pcb.release.accepted_parts import Acceptance, acceptance_notes
from pcb.release.bench import BEFORE_ORDER, ON_PROTOTYPE
from pcb.release.command import release
from pcb.release.gate import Gate, Stage
from pcb.release.gates import ReleaseCase, gates
from pcb.release.record import RECORDS, write_record
from pcb.release.small_export_test import DIGEST, SmallExportCase, write_json
from shared.components import COMPONENTS

PROTOTYPE_GATES = [
    "Committed output",
    "KiCad rule check",
    "KiCad electrical check",
    "Board checks",
    "Declared work",
    "Sourcing",
    "Order files",
    "Printed parts",
]


def _tree(root: Path) -> dict[str, bytes]:
    return {
        str(path.relative_to(root)): path.read_bytes()
        for path in root.rglob("*")
        if path.is_file()
    }


class ReleaseCommandTest(SmallExportCase):
    def setUp(self) -> None:
        super().setUp()
        self.records = self.root / "records"

    def _open(self, stage: Stage, case: ReleaseCase) -> list[str]:
        return [gate.name for gate in gates(stage, case) if not gate.met]

    def _record_every_bench_check(self) -> None:
        self.case.evidence.mkdir()
        for check in (*BEFORE_ORDER, *ON_PROTOTYPE):
            write_json(
                self.case.evidence / f"{check.name}.json",
                {
                    "date": self.case.today.isoformat(),
                    "measured_by": "a person",
                    "instrument": "multimeter",
                    "specimen": "board 1",
                    "board_revision": "B",
                    "readings": [{"quantity": "a", "value": "1", "limit": "2"}],
                    "passed": True,
                },
            )

    def test_complete_export_meets_the_prototype_stage(self) -> None:
        answers = gates(Stage.PROTOTYPE, self.case)
        self.assertEqual([gate.name for gate in answers], PROTOTYPE_GATES)
        self.assertEqual(self._open(Stage.PROTOTYPE, self.case), [])

    def test_each_gate_is_asked_and_closes_the_stage(self) -> None:
        later = self.case.today + timedelta(days=31)
        for name, case in (
            ("Committed output", replace(self.case, source_digest="other")),
            ("Committed output", replace(self.case, uncommitted=("board.py",))),
            ("KiCad electrical check", replace(self.case, erc_allowances=None)),
            ("Order files", replace(self.case, circuit_findings=None)),
            ("Sourcing", replace(self.case, today=later)),
            ("Printed parts", replace(self.case, printed_parts=self.root / "no")),
        ):
            with self.subTest(name):
                self.assertEqual(self._open(Stage.PROTOTYPE, case), [name])
        for name, file, old, new in (
            ("KiCad rule check", "drc.json", '"violations": []', '"violations": [1]'),
            ("Board checks", "electrical-checks/results.json", "passed", "failed"),
            ("Declared work", "manifest.json", "[]", '["Fit the TVS."]'),
            ("Order files", "assembly-bom.csv", 'R3",3', 'R3",2'),
        ):
            self.edit(file, old, new)
            with self.subTest(name):
                self.assertEqual(
                    self._open(Stage.PROTOTYPE, self.case), ["Committed output", name]
                )
            self.edit(file, new, old)

    def test_order_gate_passes_on_what_the_comparison_with_the_circuit_says(
        self,
    ) -> None:
        seen: list[Path] = []

        def circuit_findings(folder: Path) -> tuple[str, ...]:
            seen.append(folder)
            return ("GND is in 2 pieces",)

        case = replace(self.case, circuit_findings=circuit_findings)
        (gate,) = (gate for gate in gates(Stage.PROTOTYPE, case) if not gate.met)
        self.assertEqual((gate.name, seen), ("Order files", [self.generated]))
        self.assertIn("GND is in 2 pieces", gate.detail)

    def test_sourcing_gate_asks_about_soldered_and_loose_parts(self) -> None:
        for key in ("CAP_470U", "THREADED_INSERT"):
            spec = COMPONENTS[key]
            old = replace(spec.sourcing, checked=self.case.today - timedelta(days=31))
            with (
                self.subTest(key),
                patch.dict(COMPONENTS, {key: replace(spec, sourcing=old)}),
            ):
                details = {
                    gate.name: gate.detail
                    for gate in gates(Stage.PROTOTYPE, self.case)
                    if not gate.met
                }
                self.assertIn(
                    f"{key}: its pages were read 31 days ago", details["Sourcing"]
                )
                self.assertIn("then run `just pcb` again", details["Sourcing"])

    def test_sourcing_gate_asks_what_replaces_soldered_and_loose_parts(self) -> None:
        for key in ("CAP_470U", "RUBBER_FOOT"):
            spec = COMPONENTS[key]
            alone = replace(
                spec,
                sourcing=replace(spec.sourcing, substitutes=("never a cheap one",)),
            )
            with self.subTest(key), patch.dict(COMPONENTS, {key: alone}):
                (sourcing,) = (
                    gate
                    for gate in gates(Stage.PROTOTYPE, self.case)
                    if gate.name == "Sourcing"
                )
                self.assertFalse(sourcing.met)
                self.assertIn(
                    f"{key}: it names no part of another maker", sourcing.detail
                )

    def test_part_that_no_page_calls_active_waits_for_the_owner(self) -> None:
        key, *others = self.case.accepted_parts
        accepted = {other: self.case.accepted_parts[other] for other in others}
        case = replace(self.case, accepted_parts=accepted)
        self.assertEqual(self._open(Stage.PROTOTYPE, case), ["Sourcing"])
        text = release(Stage.PROTOTYPE, case, self.records).text
        self.assertIn(f"{key}: no page says that the part is active", text)
        self.assertIn("Only the owner may accept a part", text)

    def test_accepted_part_is_shown_in_every_answer_and_in_the_record(self) -> None:
        later = replace(self.case, today=self.case.today + timedelta(days=31))
        verdicts = [
            release(Stage.PROTOTYPE, case, self.records) for case in (self.case, later)
        ]
        self.assertEqual([verdict.met for verdict in verdicts], [True, False])
        (record,) = self.records.iterdir()
        for note in acceptance_notes(self.case.accepted_parts):
            for text in (*(verdict.text for verdict in verdicts), record.read_text()):
                self.assertIn(note, text)

    def test_acceptance_that_no_part_needs_opens_the_sourcing_gate(self) -> None:
        useless = {"CAP_470U": Acceptance("It is cheap.", self.case.today)}
        case = replace(
            self.case, accepted_parts={**self.case.accepted_parts, **useless}
        )
        (gate,) = (
            gate for gate in gates(Stage.PROTOTYPE, case) if gate.name == "Sourcing"
        )
        self.assertIn("CAP_470U: remove its acceptance", gate.detail)

    def test_missing_export_opens_every_gate_that_reads_it(self) -> None:
        nowhere = self.root / "nowhere"
        empty = replace(self.case, generated=nowhere, printed_parts=nowhere)
        self.assertEqual(self._open(Stage.PROTOTYPE, empty), PROTOTYPE_GATES)

    def test_damaged_file_opens_its_gate_and_does_not_end_the_command(self) -> None:
        for name, file, damaged in (
            ("Order files", "assembly-bom.csv", "Item #,*Designator\ncut off\n"),
            ("Order files", "positions.csv", "Designator,Mid X\nR1\n"),
            (
                "Board checks",
                "electrical-checks/results.json",
                '{"complete": true, "cases": ["passed"]}',
            ),
        ):
            path = self.generated / file
            content = path.read_bytes()
            path.write_text(damaged)
            with self.subTest(file):
                self.assertEqual(
                    self._open(Stage.PROTOTYPE, self.case), ["Committed output", name]
                )
            path.write_bytes(content)

    def test_unreadable_file_does_not_hide_what_was_found_before(self) -> None:
        (self.generated / "bom.csv").unlink()
        (self.generated / "output-hashes.json").unlink()
        case = replace(
            self.case,
            source_digest="other",
            uncommitted=("board.py",),
            today=self.case.today + timedelta(days=31),
        )
        details = {gate.name: gate.detail for gate in gates(Stage.PROTOTYPE, case)}
        age = case.today - COMPONENTS["TOUCHSCREEN"].sourcing.checked
        for name, finding in (
            ("Committed output", "board.py: not committed"),
            ("Committed output", "the source is now other"),
            ("Committed output", "cannot be judged"),
            ("Sourcing", f"TOUCHSCREEN: its pages were read {age.days} days ago"),
            ("Sourcing", "cannot be judged"),
        ):
            with self.subTest(finding):
                self.assertIn(finding, details[name])

    def test_open_stage_says_what_would_meet_it_and_records_nothing(self) -> None:
        case = replace(self.case, uncommitted=("hardware/pcb/board/board.py",))
        verdict = release(Stage.PROTOTYPE, case, self.records)
        self.assertFalse(verdict.met)
        self.assertIn("OPEN  Committed output", verdict.text)
        self.assertIn("hardware/pcb/board/board.py: not committed", verdict.text)
        self.assertIn("To meet it: run `just pcb` and then `just cad`", verdict.text)
        self.assertIn("1 of 8 gates are open", verdict.text)
        self.assertFalse(self.records.exists())

    def test_met_stage_is_recorded_with_the_source_and_the_files(self) -> None:
        verdict = release(Stage.PROTOTYPE, self.case, self.records)
        self.assertTrue(verdict.met)
        (path,) = self.records.iterdir()
        self.assertIn(str(path), verdict.text)
        record = cast(dict[str, object], json.loads(path.read_text()))
        self.assertEqual(record["stage"], "prototype")
        self.assertEqual(record["source_digest"], DIGEST)
        self.assertEqual(record["date"], self.case.today.isoformat())
        self.assertEqual(record["outputs"], hash_outputs(self.generated))
        self.assertEqual(record["printed_parts"], hash_outputs(self.case.printed_parts))
        self.assertEqual(len(cast(list[object], record["gates"])), 8)
        self.assertIn("no proof that the board works", str(record["meaning"]))

    def test_prototype_stage_never_reads_as_proof(self) -> None:
        for case in (self.case, replace(self.case, source_digest="other")):
            text = release(Stage.PROTOTYPE, case, self.records).text
            with self.subTest(met=case is self.case):
                self.assertIn("This is no proof that the board works", text)
                self.assertIn("Nothing was ordered, uploaded or published.", text)
                for check in BEFORE_ORDER:
                    self.assertIn(check.question, text)

    def test_prototype_stage_names_the_assumed_dimensions(self) -> None:
        """They leave the stage met, so a person has to read them before the order."""
        heading = "nobody has confirmed"
        case = replace(self.case, assumptions={"PI_MODELS": "Measure the card."})
        verdict = release(Stage.PROTOTYPE, case, self.records)
        self.assertTrue(verdict.met)
        self.assertIn(heading, verdict.text)
        self.assertIn("- PI_MODELS: Measure the card.", verdict.text)
        confirmed = release(Stage.PROTOTYPE, self.case, self.records)
        self.assertNotIn(heading, confirmed.text)

    def test_proven_stage_needs_every_bench_record(self) -> None:
        checks = (*BEFORE_ORDER, *ON_PROTOTYPE)
        self.assertEqual(
            self._open(Stage.PROVEN, self.case),
            [f"Bench: {check.question}" for check in checks],
        )
        self._record_every_bench_check()
        self.assertEqual(self._open(Stage.PROVEN, self.case), [])
        for check in checks:
            path = self.case.evidence / f"{check.name}.json"
            record = path.read_text()
            path.unlink()
            with self.subTest(check.name):
                self.assertEqual(
                    self._open(Stage.PROVEN, self.case), [f"Bench: {check.question}"]
                )
            path.write_text(record)

    def test_proven_stage_says_where_a_record_goes_and_how_far_it_reaches(self) -> None:
        text = release(Stage.PROVEN, self.case, self.records).text
        self.assertIn("add heat.json to hardware/pcb/board/evidence", text)
        self.assertIn("listed at the top of hardware/pcb/release/bench.py", text)
        self.assertIn("What a met proven stage says", text)
        self.assertIn("They hold for the parts and boards that were measured", text)

    def test_prototype_results_count_only_for_their_revision(self) -> None:
        self._record_every_bench_check()
        for revision in ('"C"', "null"):
            self.edit("manifest.json", '"revision": "B"', f'"revision": {revision}')
            with self.subTest(revision):
                self.assertEqual(
                    self._open(Stage.PROVEN, self.case)[1:],
                    [f"Bench: {check.question}" for check in ON_PROTOTYPE],
                )
            self.edit("manifest.json", f'"revision": {revision}', '"revision": "B"')

    def test_unconfirmed_dimension_keeps_the_proven_stage_open(self) -> None:
        self._record_every_bench_check()
        case = replace(self.case, assumptions={"PI_MODELS": "Measure the card."})
        self.assertEqual(self._open(Stage.PROVEN, case), ["Assumed dimensions"])
        self.assertEqual(self._open(Stage.PROTOTYPE, case), [])

    def test_no_run_writes_a_bench_record(self) -> None:
        """Whatever the answers are, the evidence is as it was before the command."""
        for stage in Stage:
            release(stage, self.case, self.records)
            self.assertFalse(self.case.evidence.exists())
        self._record_every_bench_check()
        (self.case.evidence / f"{ON_PROTOTYPE[0].name}.json").unlink()
        before = _tree(self.case.evidence)
        self.assertFalse(release(Stage.PROVEN, self.case, self.records).met)
        self.assertEqual(_tree(self.case.evidence), before)

    def test_command_leaves_the_export_unchanged(self) -> None:
        before = _tree(self.generated)
        release(Stage.PROTOTYPE, self.case, self.records)
        self.assertEqual(_tree(self.generated), before)

    def test_open_gate_cannot_be_recorded(self) -> None:
        for answers in ((), (Gate("a", True, ""), Gate("b", False, ""))):
            with (
                self.subTest(answers),
                self.assertRaisesRegex(ValueError, "every gate"),
            ):
                write_record(self.records, Stage.PROTOTYPE, self.case, answers)
        self.assertFalse(self.records.exists())

    def test_records_stay_out_of_git(self) -> None:
        self.assertIn("*", (RECORDS / ".gitignore").read_text().splitlines())


if __name__ == "__main__":
    unittest.main()
