"""A test case for tests that build solids of their own beside the assembly."""

from __future__ import annotations

import unittest
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    import bpy

    from shared.dimensions import Shape
    from shared.dimensions.shapes import Span


class ScratchSolidsTestCase(unittest.TestCase):
    """Keeps solids in a collection that is gone after the test."""

    def setUp(self) -> None:
        import bpy

        from cad.harness.base.blender import modeling

        self.collection = modeling.new_collection("Native_Scratch_Solids")
        self.addCleanup(bpy.data.collections.remove, self.collection)
        self.addCleanup(self._remove_objects)

    def _remove_objects(self) -> None:
        import bpy

        for obj in list(self.collection.objects):
            bpy.data.objects.remove(obj, do_unlink=True)

    def solid(
        self, name: str, shape: Shape, z_mm: Span, *, owner: str = ""
    ) -> bpy.types.Object:
        import bpy

        from cad.harness.base.blender import modeling

        part = modeling.upright_solid(
            name, modeling.Prism(shape, z_mm), self.collection
        )
        part["physical_reference"] = owner or name
        bpy.context.view_layer.update()
        return part
