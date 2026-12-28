"""The noise between two lines agrees with the textbook and with ngspice."""

import importlib.util
import math
import shutil
import unittest
from collections.abc import Iterator
from dataclasses import replace
from typing import TYPE_CHECKING

from pcb.harness.base.spice.render.program import SpiceProgram, run_program

if TYPE_CHECKING:
    from .coupled_lines import Noise, NoisyPair

# Per millimetre, close to two tracks of 0.2 mm that are 0.6 mm apart: the capacitance and
# inductance of one track, and what it shares with the other.
OWN_PF, SHARED_PF = 0.080, 0.003
OWN_NH, SHARED_NH = 0.430, 0.040
OHMS = math.sqrt(1000 * OWN_NH / OWN_PF)
EDGE_NS = 1.0


def pair(shared_pf: float = SHARED_PF, shared_nh: float = SHARED_NH) -> "NoisyPair":
    """Two lines of 1 m that reflect nothing at the end where their resistors are."""
    from .coupled_lines import NoisyPair
    from .coupled_tracks import CoupledTracks

    return NoisyPair(
        CoupledTracks(
            ((OWN_PF, -shared_pf), (-shared_pf, OWN_PF)),
            ((OWN_NH, shared_nh), (shared_nh, OWN_NH)),
        ),
        length_mm=1000.0,
        held_ohms=OHMS,
        driver_ohms=OHMS,
        same_end=True,
        pin_pf=0.001,
    )


@unittest.skipUnless(importlib.util.find_spec("pcbnew"), "KiCad Python module required")
class CoupledLinesTest(unittest.TestCase):
    @staticmethod
    def noise(pair: "NoisyPair", end_ns: float = 20.0) -> "Noise":
        from .coupled_lines import noise

        return noise([pair], edge_ns=EDGE_NS, end_ns=end_ns)

    def test_long_lines_show_the_noise_of_the_textbook(self) -> None:
        """Paul, Analysis of Multiconductor Transmission Lines, weakly coupled lines.

        The held end sees a step of a quarter of (Cm / C + Lm / L), and the far end a pulse
        of half of (Cm x Z - Lm / Z) x length / edge. Half a volt runs along the neighbour,
        and the far end is open, which doubles what arrives there.
        """
        seen = self.noise(pair())
        middle = round(6.0 / seen.step_ns)
        step = (SHARED_PF / OWN_PF + SHARED_NH / OWN_NH) / 4
        self.assertAlmostEqual(
            seen.volts.item(middle, 0, 0), 0.5 * step, delta=0.03 * step
        )
        pulse = 1000 * (SHARED_PF * OHMS / 1000 - SHARED_NH / OHMS) / 2 / EDGE_NS
        self.assertAlmostEqual(
            float(seen.volts[:, 0, 1].min()), 0.5 * 2 * pulse, delta=0.05 * abs(pulse)
        )

    def test_lines_that_share_nothing_stay_quiet(self) -> None:
        self.assertFalse(self.noise(pair(0.0, 0.0)).volts.any())

    @unittest.skipUnless(shutil.which("ngspice"), "ngspice required")
    def test_ngspice_finds_the_same_noise(self) -> None:
        """With every reflection that resistors and pins like those of the board cause."""
        short = replace(pair(), length_mm=130.0, pin_pf=10.0)
        for name, case in {
            "weak driver": replace(short, held_ohms=175.0),
            "neighbour from the other end": replace(short, same_end=False),
            "pull-up": replace(short, held_ohms=10_000.0, driver_ohms=20.0),
        }.items():
            with self.subTest(name):
                seen = self.noise(case).volts
                program = _program(case)
                for end, node in enumerate(("held", "far")):
                    for bound, value in (
                        ("max", float(seen[:, 0, end].max())),
                        ("min", float(seen[:, 0, end].min())),
                    ):
                        program.expect(f"{node}_{bound}", value - 0.005, value + 0.005)
                run_program(program)


def _program(pair: "NoisyPair", sections: int = 26) -> SpiceProgram:
    """The same two lines as a chain of coils and capacitors."""
    driven = 0 if pair.same_end else sections
    rows = [
        f"Vneighbour source 0 PULSE(0 1 0 {EDGE_NS}n {EDGE_NS}n 1u 2u)",
        f"Rneighbour source n{driven} {pair.driver_ohms}",
        f"Rheld q0 0 {pair.held_ohms}",
        *(f"Cpin_{node} {node} 0 {pair.pin_pf}p" for node in ("q0", "n0")),
        *(f"Cpin_{line} {line}{sections} 0 {pair.pin_pf}p" for line in "qn"),
        *_chain(pair.length_mm / sections, sections),
        ".tran 0.1n 20n 0 0.1n",
    ]
    ends = {"held": "q0", "far": f"q{sections}"}
    return SpiceProgram(
        "Noise between two lines",
        rows=rows,
        controls=[
            f"meas tran result_{name}_{bound} {bound} v({node})"
            for name, node in ends.items()
            for bound in ("max", "min")
        ],
    )


def _chain(section_mm: float, sections: int) -> Iterator[str]:
    for left in range(sections):
        right = left + 1
        for line in "qn":
            yield f"L{line}{left} {line}{left} {line}{right} {OWN_NH * section_mm}n"
        yield f"K{left} Lq{left} Ln{left} {SHARED_NH / OWN_NH}"
        # Half of the capacitance of a section at each of its ends.
        for side, joint in (("a", left), ("b", right)):
            half = section_mm / 2
            yield f"Cshared{left}{side} q{joint} n{joint} {SHARED_PF * half}p"
            for line in "qn":
                alone_pf = (OWN_PF - SHARED_PF) * half
                yield f"C{line}{left}{side} {line}{joint} 0 {alone_pf}p"


if __name__ == "__main__":
    unittest.main()
