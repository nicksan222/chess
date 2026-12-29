"""Answer `python3 -m pcb release`: what is open, and what a met stage means.

The command judges and, at most, writes one local record. It never uploads, orders or
publishes anything.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from .bench import BEFORE_ORDER, assumption_findings
from .gate import Stage
from .gates import ReleaseCase, gates
from .record import MEANING, write_record

_NOTHING_SENT = "Nothing was ordered, uploaded or published."


@dataclass(frozen=True)
class Verdict:
    """What to tell the person, and whether the stage is met."""

    met: bool
    text: str


def release(stage: Stage, case: ReleaseCase, records: Path) -> Verdict:
    """Judge one stage, and record it when every gate is met."""
    answers = gates(stage, case)
    unmet = tuple(gate for gate in answers if not gate.met)
    lines = [f"Release check, {stage} stage, {case.today}", ""]
    for gate in answers:
        if gate.met:
            lines += [f"met   {gate.name}: {gate.detail}", *_indented(gate.notes)]
    for gate in unmet:
        details = (*gate.notes, *gate.detail.splitlines())
        lines += ["", f"OPEN  {gate.name}", *_indented(details)]
    lines.append("")
    if unmet:
        lines.append(f"{len(unmet)} of {len(answers)} gates are open. {_NOTHING_SENT}")
    else:
        record = write_record(records, stage, case, answers)
        lines.append(f"All {len(answers)} gates are met. Record: {record}")
        lines.append(_NOTHING_SENT)
    lines += ["", *_limits(stage, case.assumptions)]
    return Verdict(not unmet, "\n".join(lines))


def _indented(lines: tuple[str, ...]) -> tuple[str, ...]:
    return tuple(f"      {line}" for line in lines)


def _limits(stage: Stage, assumptions: Mapping[str, str]) -> tuple[str, ...]:
    """What the stage says once it is met, and what it leaves to the owner."""
    if stage is Stage.PROVEN:
        return (f"What a met proven stage says: {MEANING[stage]}",)
    return (
        f"What a met prototype stage says: {MEANING[stage]}",
        "The design asks for these bench checks before boards are ordered:",
        *(f"- {check.question}" for check in BEFORE_ORDER),
        *_assumed_dimensions(assumptions),
        (
            "Approve the total price before you pay. Ask for photos of the first board before "
            "the others are soldered."
        ),
    )


def _assumed_dimensions(assumptions: Mapping[str, str]) -> tuple[str, ...]:
    if not assumptions:
        return ()
    return (
        "The files rest on these dimensions, which nobody has confirmed on a real part:",
        *(f"- {line}" for line in assumption_findings(assumptions)),
    )
