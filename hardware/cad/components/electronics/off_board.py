"""Every bought part that does not sit on the circuit board."""

from cad.harness.base.component import Component
from shared import dimensions as d

from .display_cable import DisplayCable
from .display_module import DisplayModule
from .display_mounting import DisplayMounting
from .fasteners import BoardFasteners, HatchFasteners, PlateFasteners
from .host_board import HostBoard
from .panel_power_switch import PanelPowerSwitch
from .pi_mounting import PiMounting
from .power_plug import PowerPlug
from .stick_on_parts import LedDiffusers, RubberFeet


def off_board_parts(
    model: d.PiModel = d.PI_REFERENCE_MODEL,
) -> tuple[Component, ...]:
    """The parts of one board, with the Pi of the kit or another supported one."""
    return (
        HostBoard(model),
        PiMounting(model),
        DisplayModule(),
        DisplayMounting(),
        DisplayCable(),
        PanelPowerSwitch(),
        PowerPlug(),
        BoardFasteners(),
        PlateFasteners(),
        HatchFasteners(),
        RubberFeet(),
        LedDiffusers(),
    )
