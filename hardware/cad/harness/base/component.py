"""Concrete model instances, independent of the Blender runtime."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from shared import dimensions

if TYPE_CHECKING:
    import bpy


class Component:
    """One named physical instance; its concrete class builds its own geometry."""

    fit_check = False

    def __init__(self, reference: str) -> None:
        if not reference.strip():
            raise ValueError("component needs a reference")
        self.reference = reference

    @property
    def object_names(self) -> tuple[str, ...]:
        return (self.reference,)

    def build(
        self,
        collection: bpy.types.Collection,
        construction: bpy.types.Collection,
    ) -> tuple[bpy.types.Object, ...]:
        raise NotImplementedError("concrete components must define their geometry")


@dataclass(frozen=True, slots=True)
class ColourChange:
    """The one change of material while a part is printed lying on its underside.

    The two names also tell the print files of the lower and the upper part apart.
    """

    above_bed_mm: float
    below: str
    above: str


@dataclass(frozen=True, slots=True)
class Skin:
    """The least material that the contract leaves anywhere in a region, from below up."""

    region: dimensions.Rect
    thinnest_mm: float


class PrintableComponent(Component):
    """A component with one owning mesh, and what its print file must hold."""

    output_name: str = ""
    size_mm: tuple[float, float, float] = (0.0, 0.0, 0.0)
    colour_change: ColourChange | None = None
    skin: Skin | None = None
    build_volume_mm = dimensions.REFERENCE_SERVICE_BUILD_VOLUME_MM
