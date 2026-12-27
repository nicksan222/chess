"""Pin roles and power flags must change what KiCad's own rule check finds."""

import shutil
import subprocess
import tempfile
import unittest
from collections.abc import Generator
from contextlib import contextmanager
from dataclasses import replace
from enum import StrEnum
from pathlib import Path

from pcb.harness import (
    BoardComponent,
    BoardOutline,
    Circuit,
    ComponentDefinition,
    Courtyard,
    LandPattern,
    Net,
    NoConnect,
    Pad,
    PinRole,
    Placement,
    Point,
    Product,
)

from .reports import GENERATED_FOOTPRINTS, ErcAllowance, check_erc


class Rail(Net):
    GROUND = "GND"
    SUPPLY = "+5V"
    REGULATED = "+3V3"


class Pin(StrEnum):
    GROUND = "1"
    IN = "2"
    OUT = "3"


def part(key: str, roles: dict[Pin, PinRole]) -> ComponentDefinition[Pin]:
    """A three-pin package whose output has a second land, like a power tab."""
    return ComponentDefinition(
        Product(key, "Maker", key, "SOT-223", (2, 2, 1), "drawing"),
        Pin,
        Courtyard(6, 4),
        land_pattern=LandPattern(
            Pin,
            (
                Pad(Pin.GROUND, Point(-2, 0), 1, 1),
                Pad(Pin.IN, Point(0, 0), 1, 1),
                Pad(Pin.OUT, Point(2, 0), 1, 1),
                Pad(Pin.OUT, Point(2, 1.4), 1, 1, number="tab"),
            ),
        ),
        pin_roles=roles,
    )


REGULATOR = part(
    "REGULATOR",
    {
        Pin.GROUND: PinRole.POWER_INPUT,
        Pin.IN: PinRole.POWER_INPUT,
        Pin.OUT: PinRole.POWER_OUTPUT,
    },
)
CONNECTOR = part("CONNECTOR", dict.fromkeys(Pin, PinRole.PASSIVE))


def supply(second: ComponentDefinition[Pin] = CONNECTOR) -> Circuit[Rail]:
    """A connector feeds a regulator; the regulator feeds the connector back."""
    circuit = Circuit(Rail, outline=BoardOutline(40, 20))
    pins = {Pin.GROUND: Rail.GROUND, Pin.IN: Rail.SUPPLY, Pin.OUT: Rail.REGULATED}
    for reference, definition, x in (("U1", REGULATOR, -8), ("J1", second, 8)):
        circuit.place(
            BoardComponent,
            reference=reference,
            definition=definition,
            placement=Placement(x, 0),
            purpose="electrical rule fixture",
            pins=pins,
        )
    circuit.power_flags = (Rail.GROUND, Rail.SUPPLY)
    return circuit


@unittest.skipUnless(shutil.which("kicad-cli"), "KiCad CLI required")
class ElectricalRulesTest(unittest.TestCase):
    @contextmanager
    def exported(
        self, circuit: Circuit[Rail], output: str, *command: str
    ) -> Generator[Path]:
        """Write the linked project and run one schematic command of KiCad on it."""
        from pcb.harness.base.pcbnew.render.project import write_schematic_project

        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            write_schematic_project(circuit, root, "fixture")
            result = root / output
            subprocess.run(
                (
                    "kicad-cli",
                    "sch",
                    *command,
                    "-o",
                    str(result),
                    str(root / "fixture.kicad_sch"),
                ),
                capture_output=True,
                check=True,
                timeout=60,
            )
            yield result

    def judge(self, circuit: Circuit[Rail], *allowed: ErcAllowance) -> None:
        with self.exported(
            circuit, "erc.json", "erc", "--format", "json", "--severity-all"
        ) as report:
            check_erc(report, (GENERATED_FOOTPRINTS, *allowed))

    def test_declared_roles_and_flags_pass(self) -> None:
        self.judge(supply())

    def test_a_rail_without_a_source_is_found(self) -> None:
        circuit = supply()
        circuit.power_flags = (Rail.GROUND,)
        with self.assertRaisesRegex(ValueError, "power_pin_not_driven.*U1 Pin 2"):
            self.judge(circuit)

    def test_two_outputs_on_one_rail_are_found(self) -> None:
        second = replace(
            REGULATOR, product=replace(REGULATOR.product, key="SECOND", part_number="2")
        )
        with self.assertRaisesRegex(ValueError, "pin_to_pin.*Power output"):
            self.judge(supply(second))

    def test_a_net_with_one_pin_is_found(self) -> None:
        """KiCad names no pin here, and no allowance may cover for the net."""
        circuit = Circuit(Rail, outline=BoardOutline(40, 20))
        circuit.place(
            BoardComponent,
            reference="J1",
            definition=CONNECTOR,
            placement=Placement(0, 0),
            purpose="electrical rule fixture",
            pins={
                Pin.GROUND: Rail.GROUND,
                Pin.IN: NoConnect("spare contact"),
                Pin.OUT: NoConnect("spare contact"),
            },
        )
        with self.assertRaisesRegex(
            ValueError, "1 electrical-rule .*\\n.*global_label_dangling.*GND"
        ):
            self.judge(
                circuit, ErcAllowance("global_label_dangling", "nothing to join yet")
            )

    def test_an_undeclared_part_cannot_pass_unnoticed(self) -> None:
        with self.assertRaisesRegex(ValueError, "Unspecified"):
            self.judge(supply(replace(CONNECTOR, pin_roles={})))

    def test_power_flags_never_reach_the_netlist(self) -> None:
        """The flag speaks to the rule check only; the board has no such part."""
        from .netlist import apply_netlist

        with self.exported(
            supply(), "netlist.xml", "export", "netlist", "--format", "kicadxml"
        ) as netlist:
            self.assertNotIn("FLG", netlist.read_text())
            apply_netlist(
                supply(),
                netlist,
                netlist.with_name("fixture.kicad_pcb"),
                netlist.with_name("netlist.json"),
            )
