"""The contract runs in Blender's and KiCad's own Python, which have no other packages."""

import ast
import sys
import unittest
from pathlib import Path

PACKAGE = Path(__file__).resolve().parents[1]


def foreign_imports(source: str) -> set[str]:
    """Top-level packages a file imports beside the standard library and `shared`."""
    imported: set[str] = set()
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Import):
            imported.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            imported.add(node.module)
    packages = {name.partition(".")[0] for name in imported}
    return packages - sys.stdlib_module_names - {"shared"}


class PortableTest(unittest.TestCase):
    def test_shared_code_needs_only_the_standard_library(self) -> None:
        files = sorted(PACKAGE.rglob("*.py"))
        self.assertGreater(len(files), 50)
        for path in files:
            with self.subTest(path=path.relative_to(PACKAGE).as_posix()):
                self.assertEqual(foreign_imports(path.read_text("utf-8")), set())

    def test_another_package_is_noticed(self) -> None:
        source = "import numpy as np\nfrom bpy.types import Object\nimport json\n"
        self.assertEqual(foreign_imports(source), {"numpy", "bpy"})


if __name__ == "__main__":
    unittest.main()
