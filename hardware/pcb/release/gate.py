"""One question that must be answered before the board may be ordered.

A gate reads files and records that already exist. It never repairs, creates or orders
anything, and a question that could not be answered leaves it open.
"""

from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path
from zipfile import BadZipFile


class Stage(StrEnum):
    """What the owner is about to rely on."""

    PROTOTYPE = "prototype"  # The files are in order. Says nothing about the board.
    PROVEN = "proven"  # Real parts were measured and the results are on record.


@dataclass(frozen=True)
class Gate:
    """The answer to one question. ``detail`` holds the reason, or what is missing.

    ``notes`` are decisions of a person that the answer rests on.
    """

    name: str
    met: bool
    detail: str
    notes: tuple[str, ...] = ()


# What a missing, foreign or damaged file raises while it is read.
_UNREADABLE = (OSError, ValueError, KeyError, TypeError, BadZipFile)


def judge(
    name: str,
    findings: Callable[[], Iterable[str]],
    *,
    met: str,
    remedy: str,
    notes: tuple[str, ...] = (),
) -> Gate:
    """Answer one question from its findings; without findings the gate is met."""
    missing = tuple(_answered(findings))
    if missing:
        return Gate(name, False, "\n".join((*missing, f"To meet it: {remedy}")), notes)
    return Gate(name, True, met, notes)


def _answered(findings: Callable[[], Iterable[str]]) -> Iterator[str]:
    """Keep the findings made before a file turned out to be unreadable."""
    try:
        yield from findings()
    except _UNREADABLE as error:
        yield f"cannot be judged: {_reason(error)}"


def _reason(error: Exception) -> str:
    """Say in plain words what an export that was never finished usually lacks."""
    match error:
        case FileNotFoundError(filename=str(path)):
            return f"{Path(path).name} is missing"
        case KeyError():
            return f"a file has no entry named {error}"
        case _:
            return f"{type(error).__name__}: {error}"
