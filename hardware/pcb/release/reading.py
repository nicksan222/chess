"""Read the generated files as typed data, and fail clearly when one is something else."""

import csv
from pathlib import Path
from typing import cast

from shared.json_values import parse_json


def read_object(path: Path) -> dict[str, object]:
    """A JSON file that holds one object."""
    return as_object(parse_json(path.read_bytes()), path.name)


def as_object(content: object, name: str) -> dict[str, object]:
    """One JSON object, taken from the file or entry called ``name``."""
    if not isinstance(content, dict):
        raise ValueError(f"{name} does not hold a JSON object")
    return cast(dict[str, object], content)


def read_rows(path: Path) -> list[dict[str, str]]:
    """A table with a header line, one dictionary per row."""
    with path.open(newline="") as file:
        rows = list(csv.reader(file))
    columns = rows[0] if rows else []
    for number, row in enumerate(rows[1:], start=1):
        if len(row) != len(columns):
            raise ValueError(f"{path.name}: row {number} does not fit the header")
    return [dict(zip(columns, row, strict=True)) for row in rows[1:]]
