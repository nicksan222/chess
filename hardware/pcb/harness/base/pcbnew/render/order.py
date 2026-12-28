"""Put KiCad board items in a stable order for reviewable output.

KiCad may enumerate footprints in a different order on successive runs, and it
sorts tracks, vias and zones of the same net and layer by identifiers that were
random when the file was written. The order in a board file has no electrical
meaning, but a changed order creates a large diff. This module moves only whole,
top-level blocks after KiCad has rendered the board. It leaves their contents,
all other board objects, and the whitespace between blocks unchanged.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from itertools import groupby

_REFERENCE = re.compile(r'\(property\s+"Reference"\s+"([^"]+)"')
_BLOCK = re.compile(r"\((footprint|segment|via|zone)\s")
_LAYERS = re.compile(r"\(layers?\s[^()]*\)")
_NET = re.compile(r"\(net\s[^()]*\)")
_UUID = re.compile(r'\(uuid\s+"([^"]+)"\)')


@dataclass(frozen=True, slots=True)
class _Block:
    """One top-level item and where its text lies in the file."""

    kind: str
    start: int
    text: str

    def kicad_group(self) -> tuple[str, ...]:
        """What KiCad sorts by before it falls back to the identifier."""
        groups = (_LAYERS,) if self.kind == "zone" else (_LAYERS, _NET)
        found = (pattern.search(self.text) for pattern in groups)
        return (self.kind, *(match.group() if match else "" for match in found))


def _blocks(source: str) -> list[_Block]:
    """Return the top-level footprint, track, via and zone blocks."""
    blocks: list[_Block] = []
    depth = 0
    quoted = False
    escaped = False
    opened: re.Match[str] | None = None
    for index, char in enumerate(source):
        if quoted:
            if escaped:
                escaped = False
            elif char == "\\":
                escaped = True
            elif char == '"':
                quoted = False
            continue
        if char == '"':
            quoted = True
        elif char == "(":
            if depth == 1:
                opened = _BLOCK.match(source, index)
            depth += 1
        elif char == ")":
            depth -= 1
            if depth < 0:
                raise ValueError("unbalanced KiCad board text")
            if depth == 1 and opened is not None:
                start = opened.start()
                blocks.append(_Block(opened[1], start, source[start : index + 1]))
                opened = None
    if depth != 0 or quoted:
        raise ValueError("unbalanced KiCad board text")
    return blocks


def order_board_items(source: str) -> str:
    """Sort footprints by reference, and tracks, vias and zones by identifier.

    The identifiers must already be the stable ones. KiCad's own sorting by net
    and layer stays: only neighbours that it could not tell apart change places.
    Parentheses within quoted text are ignored while finding block boundaries.
    Missing or repeated footprint references are errors because neither can
    provide an unambiguous component identity. Other board content keeps its
    exact bytes.
    """
    blocks = _blocks(source)
    footprints = [block for block in blocks if block.kind == "footprint"]
    references: list[str] = []
    for block in footprints:
        match = _REFERENCE.search(block.text)
        if match is None:
            raise ValueError("footprint is missing Reference property")
        references.append(match.group(1))
    if len(references) != len(set(references)):
        raise ValueError("duplicate footprint reference")
    ordered = [
        block
        for _, block in sorted(
            zip(references, footprints, strict=True), key=lambda pair: pair[0]
        )
    ]
    copper = [block for block in blocks if block.kind != "footprint"]
    for _, group in groupby(copper, _Block.kicad_group):
        ordered.extend(sorted(group, key=_identifier))
    replacement = {
        old.start: new.text
        for old, new in zip((*footprints, *copper), ordered, strict=True)
    }
    result: list[str] = []
    end = 0
    for block in blocks:
        result.extend((source[end : block.start], replacement[block.start]))
        end = block.start + len(block.text)
    return "".join((*result, source[end:]))


def _identifier(block: _Block) -> str:
    match = _UUID.search(block.text)
    return match.group(1) if match else ""
