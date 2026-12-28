"""An acceptance needs a reason and must still be the answer to an open question."""

import unittest
from dataclasses import replace
from datetime import date

from pcb.release.accepted_parts import (
    Acceptance,
    acceptance_findings,
    acceptance_notes,
)
from pcb.release.sourcing import Demand
from shared.components import HALL_SENSOR
from shared.sourcing import Lifecycle

ACCEPTED = {"HALL_SENSOR": Acceptance("Spares are bought.", date(2027, 1, 2))}


def _demand(lifecycle: Lifecycle) -> Demand:
    sourcing = replace(HALL_SENSOR.sourcing, lifecycle=lifecycle)
    return Demand(replace(HALL_SENSOR, sourcing=sourcing), 64, assembled=True)


class AcceptanceTest(unittest.TestCase):
    def test_reason_must_be_written(self) -> None:
        for reason in ("", " "):
            with self.subTest(reason), self.assertRaisesRegex(ValueError, "reason"):
                Acceptance(reason, date(2027, 1, 2))

    def test_entry_for_a_part_of_unknown_future_is_in_order(self) -> None:
        demands = (_demand(Lifecycle.NOT_STATED),)
        self.assertEqual(tuple(acceptance_findings(ACCEPTED, demands)), ())

    def test_entry_that_answers_no_open_question_has_to_go(self) -> None:
        for demands, reason in (
            ((), "no board takes the part"),
            ((_demand(Lifecycle.ACTIVE),), "the part is active"),
            ((_demand(Lifecycle.STANDARD),), "the part is standard hardware"),
        ):
            with self.subTest(reason):
                self.assertEqual(
                    tuple(acceptance_findings(ACCEPTED, demands)),
                    (f"HALL_SENSOR: remove its acceptance, because {reason}",),
                )

    def test_note_repeats_the_date_and_the_reason(self) -> None:
        self.assertEqual(
            acceptance_notes(ACCEPTED),
            ("HALL_SENSOR: accepted by the owner on 2027-01-02: Spares are bought.",),
        )


if __name__ == "__main__":
    unittest.main()
