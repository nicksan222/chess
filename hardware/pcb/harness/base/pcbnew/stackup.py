"""What the fabricator is told about a board: its layers, finish and revision.

The stack is declared in the order it is pressed, top to bottom. It carries the
numbers an impedance or copper-loss calculation needs, so those numbers and the
ordered board cannot drift apart.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import date as calendar_date
from enum import StrEnum

# Fabricators sell a "1.6 mm" board whose layers add up to a little less. This
# allows for that rounding and still catches one wrong core or prepreg.
_NOMINAL_THICKNESS_TOLERANCE_MM = 0.1


class StackKind(StrEnum):
    """What one layer of the stack is made of."""

    COPPER = "copper"
    CORE = "core"
    PREPREG = "prepreg"
    SOLDER_MASK = "solder_mask"


_INSULATION = (StackKind.CORE, StackKind.PREPREG)


@dataclass(frozen=True)
class StackLayer:
    """One pressed layer. Copper uses KiCad's layer names, such as ``In1.Cu``.

    Insulation needs its material and permittivity, a solder mask has both or
    neither. KiCad stores neither for copper.
    """

    name: str
    kind: StackKind
    thickness_mm: float
    material: str = ""
    epsilon_r: float | None = None

    def __post_init__(self) -> None:
        """Require the facts that calculations and the fabricator depend on."""
        if not math.isfinite(self.thickness_mm) or self.thickness_mm <= 0:
            raise ValueError(f"{self.name}: layer thickness must be positive")
        described = bool(self.material.strip()) or self.epsilon_r is not None
        if self.kind is StackKind.COPPER:
            if described:
                raise ValueError(f"{self.name}: copper has no material or permittivity")
        elif (described or self.kind in _INSULATION) and (
            not self.material.strip()
            or self.epsilon_r is None
            or not 1 <= self.epsilon_r < math.inf
        ):
            raise ValueError(f"{self.name}: declare its material and permittivity")


@dataclass(frozen=True)
class Dielectric:
    """The insulation between a track and its reference plane."""

    height_mm: float
    epsilon_r: float

    def __post_init__(self) -> None:
        if not (0 < self.height_mm < math.inf and 1 <= self.epsilon_r < math.inf):
            raise ValueError("dielectric needs a positive height and a real material")


@dataclass(frozen=True)
class Stackup:
    """Every layer from the top solder mask to the bottom one, and the finish.

    ``mask_color`` belongs here because the shop makes thinner strips of some colours.
    """

    layers: tuple[StackLayer, ...]
    finish: str
    mask_color: str = ""

    def __post_init__(self) -> None:
        """Reject a stack that could not be pressed or read back unambiguously."""
        if not self.finish.strip():
            raise ValueError("stackup needs a named surface finish")
        pressed = self._pressed()
        if len(pressed) % 2 != 1 or any(
            (layer.kind is StackKind.COPPER) != (index % 2 == 0)
            or (index % 2 == 1 and layer.kind not in _INSULATION)
            for index, layer in enumerate(pressed)
        ):
            raise ValueError("copper must alternate with insulation, copper outermost")
        names = tuple(layer.name for layer in pressed[::2])
        expected = _copper_names(len(names))
        if names != expected:
            raise ValueError(f"copper layers must be named {', '.join(expected)}")

    def _pressed(self) -> tuple[StackLayer, ...]:
        """The stack without the solder mask printed on its two faces."""
        layers = self.layers
        if layers and layers[0].kind is StackKind.SOLDER_MASK:
            layers = layers[1:]
        if layers and layers[-1].kind is StackKind.SOLDER_MASK:
            layers = layers[:-1]
        return layers

    def copper_count(self) -> int:
        """How many copper layers the stack has."""
        return sum(layer.kind is StackKind.COPPER for layer in self.layers)

    def thickness_mm(self) -> float:
        """The sum of all declared layers."""
        return sum(layer.thickness_mm for layer in self.layers)

    def require(self, *, copper_layers: int, thickness_mm: float) -> None:
        """Reject a stack that describes a different board than the layout does."""
        if self.copper_count() != copper_layers:
            raise ValueError(
                f"stackup has {self.copper_count()} copper layers, "
                f"the layout declares {copper_layers}"
            )
        if abs(self.thickness_mm() - thickness_mm) > _NOMINAL_THICKNESS_TOLERANCE_MM:
            raise ValueError(
                f"stackup adds up to {self.thickness_mm():.3f} mm, "
                f"the layout declares {thickness_mm:.3f} mm"
            )


def _copper_names(count: int) -> tuple[str, ...]:
    """KiCad's copper layer names from top to bottom."""
    return ("F.Cu", *(f"In{index}.Cu" for index in range(1, count - 1)), "B.Cu")


@dataclass(frozen=True)
class BoardIdentity:
    """The name, revision and date printed on the board and in its files.

    The date is declared rather than read from the clock, so the same source
    always produces the same files.
    """

    name: str
    revision: str
    date: str

    def __post_init__(self) -> None:
        """Reject an identity that would not tell two board revisions apart."""
        if not self.name.strip() or not self.revision.strip():
            raise ValueError("board identity needs a name and revision")
        try:
            valid = calendar_date.fromisoformat(self.date).isoformat() == self.date
        except ValueError:
            valid = False
        if not valid:
            raise ValueError("board identity date must be YYYY-MM-DD")

    def legend(self) -> str:
        """The one line of text that identifies the board on its silkscreen."""
        return f"{self.name} REV {self.revision} {self.date}"
