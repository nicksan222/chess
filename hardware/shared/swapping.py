"""The rule that every approved part is easy to replace.

Its package is one that several makers build alike, and its substitutes offer a part of another
maker that fits, some only after the test named there. `Sourcing.substitutes` has the rule for
fitting them. Where one of the two is missing, `ComponentSpec.hard_to_swap` says why, and what to
do then. A part without an answer fails the shared tests and keeps the release command from
passing.

This check reads only the words. Whether a substitute exists and fits, a person has to read in its
data sheet.
"""

import re
from collections.abc import Iterable, Iterator

from shared.components import ComponentSpec

# How the package label begins. Add a line only for a shape that two makers have in stock.
STANDARD_PACKAGES = (
    # Chip resistors, ceramic capacitors and small fuses, by their size in inches.
    r"0603|0805|1206",
    # Outlines of JEDEC.
    r"SOT-23|SOD-123|SMB|SO-8|SOIC-\d+|TSSOP-\d+",
    r"PLCC-6 5050",
    r"radial 8 x 11\.5 mm P3\.5",
    # Connectors, and the cables and cards that go into them.
    r"\d+x\d+ P2\.54|JST XH|USB-C 16P|microSD",
    # Screws and washers carry the number of their standard.
    r".*\b(?:ISO|DIN) \d+",
    # Sizes in which several makers sell the loose parts.
    r"M3 x 5\.7 for 4\.0 mm hole|hex spacer M2\.5|panel rocker 19\.4 x 12\.9 mm",
    r"bumper 11(?:\.\d+)? x 5\.0 mm|disc 6 x 1 mm|film 6 x 6 mm",
)
_STANDARD_PACKAGE = re.compile(rf"(?:{'|'.join(STANDARD_PACKAGES)})(?![A-Za-z0-9])")

# The data sheet leaves something open that the board needs, so the part is a hope, not an answer.
UNPROVEN = "only after a sample"
# No maker has such a name. A substitute that begins like this says that there is none.
_NO_MAKER = frozenset(
    ("a", "an", "another", "same", "the")
    + ("no", "nobody", "none", "not", "never", "only", "todo", "unknown")
)
# A number that stands where the name of its maker belongs.
_TYPE_NUMBER = re.compile(r"(?=.*\d)[A-Z\d./+-]{3,}")


def swap_findings(parts: Iterable[ComponentSpec]) -> Iterator[str]:
    """Name every part that leaves open what replaces it."""
    for spec in parts:
        gaps = tuple(_gaps(spec))
        if gaps and spec.hard_to_swap is None:
            yield f"{spec.key}: {' and '.join(gaps)}, and `hard_to_swap` does not say why"
        elif not gaps and spec.hard_to_swap is not None:
            yield f"{spec.key}: remove `hard_to_swap`, because its substitutes answer it"


def _gaps(spec: ComponentSpec) -> Iterator[str]:
    if not _STANDARD_PACKAGE.match(spec.package):
        yield f"{spec.package!r} is not among the standard packages"
    if not _is_generic(spec) and not any(_other_makers(spec)):
        yield "it names no part of another maker"


def _is_generic(spec: ComponentSpec) -> bool:
    """Bought by its description or its standard, so the part of every maker will do."""
    return spec.manufacturer.startswith("any maker")


def _other_makers(spec: ComponentSpec) -> Iterator[str]:
    """The substitutes from elsewhere: a maker and a number, or "any" part of a description.

    A digit has to follow, because every type number and every size has one, and an excuse has
    none. The part's own maker does not count, neither by the first word of its name nor by its
    initials: TI is Texas Instruments.
    """
    own = spec.manufacturer.casefold()
    nobody_else = _NO_MAKER | {own.split()[0], "".join(re.findall(r"\b\w", own))}
    for text in spec.sourcing.substitutes:
        maker, _, number = re.split(r" \(|, |: ", text)[0].partition(" ")
        if maker.casefold() in nobody_else or _TYPE_NUMBER.fullmatch(maker):
            continue
        if re.search(r"\d", number) and UNPROVEN not in text:
            yield text
