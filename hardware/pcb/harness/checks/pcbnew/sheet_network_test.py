"""Networks whose resistance is known on paper must come out right."""

import importlib.util
import unittest
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from .sheet_network import Array, Barrels, SheetNetwork


@unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy required")
class SheetNetworkTest(unittest.TestCase):
    @staticmethod
    def sheet(
        layers: int, rows: int, columns: int, barrels: "Barrels | None" = None
    ) -> "SheetNetwork":
        """Solid copper with one siemens between all neighbours."""
        import numpy as np

        from .sheet_network import SheetNetwork

        return SheetNetwork(
            np.ones((layers, rows, columns - 1)),
            np.ones((layers, rows - 1, columns)),
            barrels,
        )

    @staticmethod
    def currents(
        network: "SheetNetwork", into: tuple[int, ...], out: tuple[int, ...]
    ) -> "Array":
        import numpy as np

        currents = np.zeros(network.shape)
        currents[into] += 1
        currents[out] -= 1
        return currents

    @staticmethod
    def between(
        voltages: "Array", start: tuple[int, int, int], end: tuple[int, int, int]
    ) -> float:
        return voltages.item(start) - voltages.item(end)

    def test_a_strip_has_its_length_over_its_width(self) -> None:
        """Current that enters and leaves a full edge flows straight."""
        import numpy as np

        for rows, columns in ((1, 7), (3, 20), (33, 101)):
            network = self.sheet(1, rows, columns)
            currents = np.zeros(network.shape)
            currents[0, :, 0], currents[0, :, -1] = 1 / rows, -1 / rows
            voltages = network.voltages(currents)
            with self.subTest(rows=rows, columns=columns):
                drop = self.between(voltages, (0, 0, 0), (0, 0, -1))
                self.assertAlmostEqual(drop, (columns - 1) / rows, places=4)

    def test_neighbours_in_a_wide_sheet_are_half_an_ohm_apart(self) -> None:
        """The classic endless grid of one-ohm resistors."""
        network = self.sheet(1, 201, 201)
        voltages = network.voltages(
            self.currents(network, (0, 100, 100), (0, 100, 101))
        )
        drop = self.between(voltages, (0, 100, 100), (0, 100, 101))
        self.assertAlmostEqual(drop, 0.5, places=3)

    def test_barrels_are_in_series_with_their_sheets(self) -> None:
        """Ten ohms along the top, two through a pair of holes, ten back below."""
        import numpy as np

        from .sheet_network import Barrels

        two_holes = np.zeros(2, dtype=np.intp)
        barrels = Barrels(
            upper=two_holes,
            lower=two_holes + 1,
            row=two_holes,
            column=two_holes + 10,
            siemens=np.array([0.2, 0.3]),
        )
        network = self.sheet(2, 1, 11, barrels)
        voltages = network.voltages(self.currents(network, (0, 0, 0), (1, 0, 0)))
        drop = self.between(voltages, (0, 0, 0), (1, 0, 0))
        self.assertAlmostEqual(drop, 22, places=4)

    def test_the_result_obeys_kirchhoff_round_a_large_opening(self) -> None:
        import numpy as np

        from .sheet_network import SheetNetwork

        across, down = np.ones((1, 90, 120)), np.ones((1, 89, 121))
        across[:, 20:70, 30:90] = down[:, 20:70, 30:90] = 0
        network = SheetNetwork(across, down)
        currents = self.currents(network, (0, 45, 5), (0, 45, 115))
        flow = network.outflow(network.voltages(currents))
        np.testing.assert_allclose(flow, currents, atol=1e-4)

    def test_copper_in_two_parts_cannot_carry_a_current(self) -> None:
        import numpy as np

        from .sheet_network import SheetNetwork

        across, down = np.ones((1, 40, 39)), np.ones((1, 39, 40))
        across[:, :, 20] = 0
        network = SheetNetwork(across, down)
        with self.assertRaisesRegex(ArithmeticError, "did not settle"):
            network.voltages(self.currents(network, (0, 5, 5), (0, 5, 35)))


if __name__ == "__main__":
    unittest.main()
