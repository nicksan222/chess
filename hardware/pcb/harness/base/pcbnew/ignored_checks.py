"""The checks of KiCad that stay switched off, each with its reason.

KiCad leaves some checks out of every new project, and an unasked question looks like a
clean board. So a project may leave out only what is explained here.
"""

import json
from collections.abc import Mapping
from pathlib import Path
from typing import cast

_OFF = "ignore"

IGNORED_CHECKS: Mapping[str, str] = {
    "missing_courtyard": "Screw holes and the marks for the placement machine have none. "
    "A part cannot be declared without one.",
    "footprint_type_mismatch": "KiCad knows parts with legs and parts with surface "
    "contacts, and the USB socket has both.",
}


def switch_on_checks(settings: dict[str, object]) -> None:
    """Let every check of the project count, except the explained ones."""
    severities = cast(dict[str, str], settings["rule_severities"])
    for check, severity in severities.items():
        if severity == _OFF and check not in IGNORED_CHECKS:
            severities[check] = "error"


def require_explained_checks(project: Path) -> None:
    """Reject a saved project that leaves out another check, or no longer an explained one."""
    content = cast(dict[str, dict[str, object]], json.loads(project.read_text()))
    settings = cast(dict[str, object], content["board"]["design_settings"])
    severities = cast(dict[str, str], settings["rule_severities"])
    ignored = {check for check, severity in severities.items() if severity == _OFF}
    for check in sorted(ignored - IGNORED_CHECKS.keys()):
        raise ValueError(f"{project.name} switches off {check} without a reason")
    for check in sorted(IGNORED_CHECKS.keys() - ignored):
        raise ValueError(f"{project.name} no longer switches off {check}")
