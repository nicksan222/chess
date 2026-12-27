"""One page of the schematic, chosen by the author of a board."""

from dataclasses import dataclass


@dataclass(frozen=True)
class SchematicSheet:
    """The parts of one subject under its title, in the order in which they are drawn.

    A repairer looks for a function, not for a number, so the author of the board groups
    the parts. The converter checks that each part of the circuit has exactly one page.
    """

    title: str
    references: tuple[str, ...]

    def __post_init__(self) -> None:
        """Reject a page that nobody could find, or that shows nothing."""
        if not self.title.strip():
            raise ValueError("a schematic page needs a title")
        if not self.references:
            raise ValueError(f"{self.title}: a schematic page needs parts")
