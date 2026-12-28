"""The power rocker: a small current through its contact switches the eFuse.

    VBUS --- series --- contact ---+--- top ---+--- EN of the eFuse
                                   |           |
                                  load       bottom, with the filter capacitor beside it
                                   |           |
                                  GND         GND

The simulation holds the USB supply constant and shows only the network, the contact and
the two thresholds of the enable pin. The eFuse's own turn-on delay comes on top.
"""

from __future__ import annotations

from dataclasses import dataclass

from pcb.harness.base.spice.render.program import SpiceProgram
from shared.electronics.references import ComponentReference

from .contract import capacitance, resistance
from .efuse import (
    FALLING_THRESHOLD_VOLTS,
    RISING_THRESHOLD_VOLTS,
    SupplyThresholds,
    supply_thresholds,
)
from .spread import Spread, worst_case

SIMULATED_SECONDS = 0.06


@dataclass(frozen=True)
class RockerNetwork:
    """The parts between the USB supply and the enable pin, in ohm and farad."""

    series: Spread
    load: Spread
    top: Spread
    bottom: Spread
    filter_capacitor: Spread

    @classmethod
    def approved(cls) -> RockerNetwork:
        """The network that the shared contract places."""
        return cls(
            series=resistance(ComponentReference.ROCKER_SERIES),
            load=resistance(ComponentReference.ROCKER_LOAD),
            top=resistance(ComponentReference.EFUSE_ENABLE_TOP),
            bottom=resistance(ComponentReference.EFUSE_ENABLE_BOTTOM),
            filter_capacitor=capacitance(ComponentReference.EFUSE_ENABLE_FILTER),
        )


def rocker_thresholds(network: RockerNetwork) -> SupplyThresholds:
    """The USB voltages at which a closed rocker turns the board on and off."""

    def supply_volts(pin: float, leakage: float, *parts: float) -> float:
        series, load, top, bottom = parts
        divider_amps = pin / bottom + leakage
        contact_volts = pin + top * divider_amps
        return contact_volts + series * (contact_volts / load + divider_amps)

    return supply_thresholds(
        supply_volts, network.series, network.load, network.top, network.bottom
    )


def _contact_volts(supply_volts: float, *parts: float) -> float:
    """The steady voltage behind a closed rocker."""
    series, load, top, bottom = parts
    behind_contact = load * (top + bottom) / (load + top + bottom)
    return supply_volts * behind_contact / (behind_contact + series)


def enable_pin_volts(network: RockerNetwork, supply_volts: float) -> Spread:
    """The steady voltage of the enable pin behind a closed rocker."""

    def pin_volts(*parts: float) -> float:
        _, _, top, bottom = parts
        return _contact_volts(supply_volts, *parts) * bottom / (top + bottom)

    return worst_case(
        pin_volts, network.series, network.load, network.top, network.bottom
    )


def series_watts(network: RockerNetwork, supply_volts: float) -> Spread:
    """The heat in the series resistor while the rocker is closed."""

    def watts(*parts: float) -> float:
        series = parts[0]
        return (supply_volts - _contact_volts(supply_volts, *parts)) ** 2 / series

    return worst_case(watts, network.series, network.load, network.top, network.bottom)


def load_watts(network: RockerNetwork, supply_volts: float) -> Spread:
    """The heat in the load resistor while the rocker is closed."""

    def watts(*parts: float) -> float:
        load = parts[1]
        return _contact_volts(supply_volts, *parts) ** 2 / load

    return worst_case(watts, network.series, network.load, network.top, network.bottom)


def contact_program(
    network: RockerNetwork, moves: tuple[float, ...], supply_volts: float
) -> SpiceProgram:
    """Simulate typical parts while the open contact changes state at each of ``moves``.

    Results: ``on`` is the time at which the eFuse is first enabled, and ``restarts`` the
    time from there to the last enabling, which is zero if the board started only once.
    """
    on, off = RISING_THRESHOLD_VOLTS.typical, FALLING_THRESHOLD_VOLTS.typical
    contact = "0 0" + "".join(
        f" {at} {index % 2} {at + 1e-7} {(index + 1) % 2}"
        for index, at in enumerate(moves)
    )
    return SpiceProgram(
        "Rocker contact, enable network and enable thresholds",
        rows=[
            f"Vbus vbus 0 {supply_volts}",
            f"Rseries vbus fixed {network.series.typical}",
            f"Vcontact closed 0 PWL({contact})",
            "Scontact fixed moving closed 0 contact",
            f"Rload moving 0 {network.load.typical}",
            f"Rtop moving en {network.top.typical}",
            f"Rbottom en 0 {network.bottom.typical}",
            f"Cfilter en 0 {network.filter_capacitor.typical}",
            # The eFuse shows as a node that is 1 V while it is enabled.
            "Vone one 0 1",
            "Sefuse one enabled en 0 threshold",
            "Renabled enabled 0 1k",
            ".model contact sw(vt=0.5 vh=0 ron=0.05 roff=1g)",
            f".model threshold sw(vt={(on + off) / 2} vh={(on - off) / 2} ron=1 roff=1g)",
            ".options method=gear",
            f".tran 5u {SIMULATED_SECONDS} 0 5u",
        ],
        controls=[
            "meas tran first_on when v(enabled)=0.5 rise=1",
            "meas tran last_on when v(enabled)=0.5 rise=last",
            "let result_on = first_on",
            "let result_restarts = last_on - first_on",
        ],
    )
