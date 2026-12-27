"""Read the generated files as typed data, and fail clearly when one is something else."""

import csv
from pathlib import Path
from typing import cast

from shared.json_values import parse_json


def read_object(path: Path) -> dict[str, object]:
    """A JSON file that holds one object."""
    content = parse_json(path.read_bytes())
    if not isinstance(content, dict):
        raise ValueError(f"{path.name} does not hold a JSON object")
    return cast(dict[str, object], content)


def read_rows(path: Path) -> list[dict[str, str]]:
    """A table with a header line, one dictionary per row."""
    with path.open(newline="") as file:
        return list(csv.DictReader(file))
