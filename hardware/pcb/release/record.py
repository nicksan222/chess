"""The local note that a stage was met, tied to the exact source and files.

It stays on this machine: Git ignores the folder, and nothing is sent anywhere.
"""

import json
from dataclasses import asdict
from pathlib import Path

from pcb.harness.base.pcbnew.render.report import hash_outputs

from .gate import Gate, Stage
from .gates import ReleaseCase

RECORDS = Path(__file__).resolve().parent / "records"

MEANING = {
    Stage.PROTOTYPE: (
        "The files for a small prototype order are complete and agree with each other. "
        "This is no proof that the board works: nothing was measured."
    ),
    Stage.PROVEN: (
        "Every bench check of the design is on record as passed, on loose parts or on a "
        "board of this revision. They hold for the parts and boards that were measured, "
        "not for every one that follows."
    ),
}


def write_record(
    directory: Path, stage: Stage, case: ReleaseCase, passed: tuple[Gate, ...]
) -> Path:
    """Save what was judged. A stage with an open gate has nothing to record."""
    if not passed or not all(gate.met for gate in passed):
        raise ValueError("a release record needs every gate to be met")
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{stage}-{case.source_digest[:12]}.json"
    content = {
        "stage": stage,
        "meaning": MEANING[stage],
        "date": case.today.isoformat(),
        "source_digest": case.source_digest,
        "gates": [asdict(gate) for gate in passed],
        "outputs": hash_outputs(case.generated),
        "printed_parts": hash_outputs(case.printed_parts),
    }
    path.write_text(json.dumps(content, indent=2) + "\n")
    return path
