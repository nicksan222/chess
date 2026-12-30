"""Reads the figures in a Markdown page: those of one table, or all that have a unit."""

import re

# A row and a column, "LED switch limit | Value", with the figures of that cell.
type Cells = dict[str, list[str]]

# "0.547 / 0.607 / 0.676 A" and "5.527 to 5.706 V" are one figure each. In "3/31: 0.454 A" the
# brightness belongs to the figure.
_NUMBER = r"\d+(?:\.\d+)?"
_NUMBERS = rf"{_NUMBER}(?:(?: / | to ){_NUMBER})*"
_UNIT = r"(?:m?V|m?A|W|mΩ|µF|µs|mT|MHz|°C)\b"
_FIGURE = re.compile(rf"(?:(?:\d+/31|Full): )?{_NUMBERS}(?: {_UNIT})?")
_WITH_UNIT = re.compile(rf"({_NUMBERS}) ({_UNIT})")
# Digits that are no figure: R8, +5V, 3B, Zero 2 W, and a brightness on its own.
_NAME = re.compile(r"[A-Za-z_+]+\d\w*|\d[A-Z]\b|Zero 2 W|\d+/31\b(?!:)")


def figures(text: str) -> list[str]:
    """Every number, with its unit if it has one."""
    return _FIGURE.findall(_NAME.sub("", text))


def values(text: str) -> set[str]:
    """Every single number that has a unit: "4.20 to 4.51 V" is 4.20 V and 4.51 V."""
    return {
        f"{number} {match[2]}"
        for match in _WITH_UNIT.finditer(_NAME.sub("", text))
        for number in str(match[1]).replace(" to ", " / ").split(" / ")
    }


def table(page: str, heading: str) -> Cells:
    """The figures in the first table below a heading."""
    below = page.partition(f"\n{heading}\n")[2].partition("\n|")[2]
    lines = [line.strip("|") for line in below.partition("\n\n")[0].splitlines()]
    rows = [
        [cell.strip() for cell in line.replace("**", "").split("|")] for line in lines
    ]
    if len(rows) < 3:
        raise ValueError(f"no table below {heading!r}")
    columns, _, *body = rows
    cells = [
        (f"{row[0]} | {column}", figures(cell))
        for row in body
        for column, cell in zip(columns[1:], row[1:], strict=True)
    ]
    if len(dict(cells)) != len(cells):
        raise ValueError(f"two rows below {heading!r} have the same name")
    return dict(cells)
