"""A generated file that is cut off or of another shape is refused, never half read."""

import tempfile
import unittest
from pathlib import Path

from pcb.release.reading import as_object, read_object, read_rows


class ReadingTest(unittest.TestCase):
    def setUp(self) -> None:
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.path = Path(temporary.name) / "file"

    def test_table_becomes_one_dictionary_per_row(self) -> None:
        self.path.write_text('Part,Names\nRES_1K,"R1, R2"\n')
        self.assertEqual(read_rows(self.path), [{"Part": "RES_1K", "Names": "R1, R2"}])

    def test_row_with_too_few_or_too_many_cells_is_refused(self) -> None:
        for row in ("RES_1K", "RES_1K,R1,R2"):
            self.path.write_text(f"Part,Names\nRES_1K,R1\n{row}\n")
            with (
                self.subTest(row),
                self.assertRaisesRegex(ValueError, "file: row 2 does not fit"),
            ):
                read_rows(self.path)

    def test_only_a_json_object_is_read_as_one(self) -> None:
        self.path.write_text('{"complete": true}')
        self.assertEqual(read_object(self.path), {"complete": True})
        self.path.write_text("[1]")
        with self.assertRaisesRegex(ValueError, "file does not hold a JSON object"):
            read_object(self.path)
        with self.assertRaisesRegex(ValueError, "cases does not hold a JSON object"):
            as_object(["passed"], "cases")


if __name__ == "__main__":
    unittest.main()
