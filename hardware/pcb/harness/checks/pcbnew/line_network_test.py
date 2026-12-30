"""The network agrees with the textbook, with ngspice and with the model of two tracks."""

import importlib.util
import shutil
import unittest
from typing import TYPE_CHECKING

import numpy as np

from pcb.harness.base.spice.render.program import SpiceProgram, run_program

if TYPE_CHECKING:
    from .line_network import LineNetwork
    from .sheet_network import Array

OHMS, DELAY_NS, EDGE_NS, STEP_NS = 100.0, 5.0, 1.0, 0.02
FARADS, HENRIES = 1e-9 * DELAY_NS / OHMS, 1e-9 * DELAY_NS * OHMS


def one_line(output_ohms: float, end_ohms: float) -> "LineNetwork":
    from .line_network import GROUND, LineNetwork

    network = LineNetwork()
    network.output("near", output_ohms)
    network.lines(["near"], ["far"], np.array([[HENRIES]]), np.array([[FARADS]]), 80)
    network.resistor("far", GROUND, end_ohms)
    return network


def far_end(network: "LineNetwork") -> "Array":
    seen = network.edges(1e-9 * EDGE_NS, 40e-9, 1e-9 * STEP_NS, ("far",))
    return seen[:, 0, 0]


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class LineNetworkTest(unittest.TestCase):
    def assert_volts(self, seen: "Array", ns: float, volts: float) -> None:
        self.assertAlmostEqual(seen.item(round(ns / STEP_NS)), volts, delta=0.01)

    def test_a_matched_line_only_delays_an_edge(self) -> None:
        seen = far_end(one_line(OHMS, OHMS))
        self.assert_volts(seen, DELAY_NS - 0.6, 0.0)
        self.assert_volts(seen, DELAY_NS + EDGE_NS / 2, 0.25)
        self.assert_volts(seen, 30.0, 0.5)
        self.assertLess(float(seen.max()), 0.53)

    def test_an_open_line_shows_the_steps_of_the_bounce_diagram(self) -> None:
        """A quarter of the impedance in front sends 0.8 V, and turns -0.6 of it back."""
        seen = far_end(one_line(OHMS / 4, 1e9))
        for bounce, volts in enumerate((1.6, 0.64, 1.216)):
            self.assert_volts(seen, (2 * bounce + 1) * DELAY_NS + 6.0, volts)

    def test_a_line_has_all_of_its_capacitance_in_any_number_of_sections(self) -> None:
        """Behind a large resistance a line charges like one capacitor."""
        from .line_network import GROUND, LineNetwork

        def charged(network: LineNetwork) -> float:
            network.output("near", 100e3)
            seen = network.edges(1e-9, 100e3 * FARADS, 1e-9, ("near",))
            return seen.item(-1, 0, 0)

        one_capacitor = LineNetwork()
        one_capacitor.capacitor("near", GROUND, FARADS)
        expected = charged(one_capacitor)
        self.assertAlmostEqual(expected, 0.632, delta=1e-3)
        for sections in (1, 2, 5):
            line = LineNetwork()
            matrices = np.array([[HENRIES]]), np.array([[FARADS]])
            line.lines(["near"], ["far"], *matrices, sections)
            with self.subTest(sections=sections):
                self.assertAlmostEqual(charged(line), expected, delta=1e-3)

    def test_every_output_is_seen_alone(self) -> None:
        """Two outputs share a point, and the smaller resistance has the larger part."""
        from .line_network import GROUND, LineNetwork

        network = LineNetwork()
        network.output("point", 100.0)
        network.output("point", 300.0)
        network.capacitor("point", GROUND, 1e-12)
        seen = network.edges(1e-9, 10e-9, 2e-11, ("point",))
        self.assertAlmostEqual(seen.item(-1, 0, 0), 0.75, delta=1e-3)
        self.assertAlmostEqual(seen.item(-1, 0, 1), 0.25, delta=1e-3)

    def test_two_lines_disturb_each_other_as_in_the_model_of_two_tracks(self) -> None:
        from .coupled_lines import NoisyPair, noise
        from .coupled_tracks import CoupledTracks
        from .line_network import GROUND, LineNetwork

        tracks = CoupledTracks(
            ((0.080, -0.003), (-0.003, 0.080)), ((0.430, 0.040), (0.040, 0.430))
        )
        pair = NoisyPair(
            tracks,
            length_mm=130.0,
            held_ohms=175.0,
            driver_ohms=20.0,
            same_end=True,
            pin_pf=10.0,
        )
        expected = noise([pair], edge_ns=EDGE_NS, end_ns=20.0).volts

        network = LineNetwork()
        network.resistor("held", GROUND, pair.held_ohms)
        network.output("driven", pair.driver_ohms)
        network.lines(
            ("held", "driven"),
            ("far", "end"),
            np.array(tracks.nanohenries) * pair.length_mm * 1e-9,
            np.array(tracks.picofarads) * pair.length_mm * 1e-12,
            pair.sections,
        )
        for point in ("held", "driven", "far", "end"):
            network.capacitor(point, GROUND, 1e-12 * pair.pin_pf)
        seen = network.edges(1e-9 * EDGE_NS, 20e-9, 2e-11, ("held", "far"))
        for end in range(2):
            for extreme in (np.max, np.min):
                with self.subTest(end=end, extreme=extreme):
                    self.assertAlmostEqual(
                        float(extreme(seen[:, end, 0])),
                        float(extreme(expected[:, 0, end])),
                        delta=0.003,
                    )

    @unittest.skipUnless(shutil.which("ngspice"), "ngspice required")
    def test_ngspice_finds_the_same_ringing(self) -> None:
        """A strong output on a line whose end is only a capacitor."""
        from .line_network import GROUND

        network = one_line(20.0, 1e9)
        network.capacitor("far", GROUND, 10e-12)
        volts = far_end(network)
        dip_ns = (17.0, 26.0)
        dip = float(volts[slice(*(round(ns / STEP_NS) for ns in dip_ns))].min())
        highest = float(volts.max())
        program = SpiceProgram(
            "Ringing at the end of a line",
            rows=[
                f"Vsource source 0 PULSE(0 1 0 {EDGE_NS}n {EDGE_NS}n 1u 2u)",
                "Rsource source near 20",
                f"T1 near 0 far 0 Z0={OHMS} TD={DELAY_NS}n",
                "Cfar far 0 10p",
                ".tran 20p 40n 0 20p",
            ],
            controls=[
                "meas tran result_highest max v(far)",
                f"meas tran result_dip min v(far) from={dip_ns[0]}n to={dip_ns[1]}n",
            ],
        )
        run_program(
            program.expect("highest", highest - 0.03, highest + 0.03).expect(
                "dip", dip - 0.03, dip + 0.03
            )
        )


if __name__ == "__main__":
    unittest.main()
