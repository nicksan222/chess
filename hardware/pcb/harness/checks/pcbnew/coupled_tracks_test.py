"""The field of parallel tracks must agree with published impedances of such pairs."""

import importlib.util
import math
import unittest

from pcb.harness.base.pcbnew.stackup import Dielectric

# Two equal strips, as far apart as they lie above the plane, on a board of permittivity
# 2.35: width over height, then the impedance in ohm of each with both driven alike (even)
# and against each other (odd). Wan, IEEE Trans. MTT 44 (1996), pages 75 to 79, as listed
# in Khalaj-Amirhosseini, PIER 50 (2005), page 275, table 2. A second method there differs
# from it by up to 2.7 %.
PAIR_IMPEDANCES = (
    (0.10, 228.8, 168.2),
    (0.25, 182.4, 130.0),
    (0.50, 145.3, 103.0),
    (0.75, 123.2, 88.1),
    (1.00, 107.6, 78.0),
    (1.25, 95.9, 70.4),
    (1.75, 79.0, 59.4),
    (2.25, 67.3, 52.0),
)
# The same at permittivity 10 and a gap of 0.2 heights: width over height, then pF/m of
# each strip with both driven alike. NASA document 19720014568, page 10, by the program
# of Bryant and Weiss, IEEE Trans. MTT 16 (1968).
EVEN_CAPACITANCES = (
    (0.1, 55.073),
    (0.2, 66.936),
    (0.3, 77.271),
    (0.4, 87.020),
    (0.5, 96.483),
)


@unittest.skipUnless(importlib.util.find_spec("numpy"), "NumPy required")
class CoupledTracksTest(unittest.TestCase):
    def test_pairs_have_their_published_impedances(self) -> None:
        from .coupled_tracks import coupled_tracks

        for ratio, even_ohms, odd_ohms in PAIR_IMPEDANCES:
            pair = coupled_tracks((0, ratio + 1), (ratio, ratio), Dielectric(1, 2.35))
            for neighbour, published in ((1, even_ohms), (-1, odd_ohms)):
                own, mutual = pair.picofarads[0]
                own_nh, mutual_nh = pair.nanohenries[0]
                picofarads = own + neighbour * mutual
                nanohenries = own_nh + neighbour * mutual_nh
                ohms = math.sqrt(1000 * nanohenries / picofarads)
                with self.subTest(ratio=ratio, neighbour=neighbour):
                    self.assertAlmostEqual(ohms / published, 1, delta=0.015)

    def test_close_pairs_have_their_published_capacitance(self) -> None:
        from .coupled_tracks import coupled_tracks

        for ratio, published in EVEN_CAPACITANCES:
            pair = coupled_tracks((0, ratio + 0.2), (ratio, ratio), Dielectric(1, 10))
            with self.subTest(ratio=ratio):
                femtofarads = 1000 * sum(pair.picofarads[0])
                self.assertAlmostEqual(femtofarads / published, 1, delta=0.01)

    def test_a_single_track_agrees_with_the_formula(self) -> None:
        from .bus_timing import outer_track_pf_per_mm
        from .coupled_tracks import coupled_tracks

        prepreg = Dielectric(0.2104, 4.4)
        for width_mm in (0.15, 0.2, 0.31):
            alone = coupled_tracks((0,), (width_mm,), prepreg).picofarads[0][0]
            formula = outer_track_pf_per_mm(width_mm, prepreg)
            with self.subTest(width_mm=width_mm):
                self.assertAlmostEqual(alone / formula, 1, delta=0.01)

    def test_neighbours_far_apart_do_not_feel_each_other(self) -> None:
        from .coupled_tracks import coupled_tracks

        pair = coupled_tracks((0, 20), (0.2, 0.2), Dielectric(0.2104, 4.4))
        for matrix in (pair.picofarads, pair.nanohenries):
            self.assertLess(abs(matrix[0][1]), 1e-3 * matrix[0][0])


if __name__ == "__main__":
    unittest.main()
