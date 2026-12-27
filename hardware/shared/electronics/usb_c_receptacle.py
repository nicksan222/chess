"""Shared pin semantics of the 16-contact USB-C power socket.

Contact names are the ones of the USB Type-C specification. The socket's two rows meet in
shared pads: A1 with B12, A4 with B9, A9 with B4 and A12 with B1.
"""

from enum import StrEnum

from shared.components import USB_C_RECEPTACLE
from shared.electronics.base import ElectronicComponent


class UsbCReceptaclePin(StrEnum):
    """Contacts by USB name. The data and side-band contacts stay open."""

    GROUND_A1 = "A1"
    VBUS_A4 = "A4"
    CC1 = "A5"
    DATA_POSITIVE_A6 = "A6"
    DATA_NEGATIVE_A7 = "A7"
    SIDE_BAND_1 = "A8"
    VBUS_A9 = "A9"
    GROUND_A12 = "A12"
    GROUND_B1 = "B1"
    VBUS_B4 = "B4"
    CC2 = "B5"
    DATA_POSITIVE_B6 = "B6"
    DATA_NEGATIVE_B7 = "B7"
    SIDE_BAND_2 = "B8"
    VBUS_B9 = "B9"
    GROUND_B12 = "B12"
    SHELL = "SH"  # To ground.


class UsbCReceptacleComponent(ElectronicComponent[UsbCReceptaclePin]):
    """Typed model of the board's power input."""

    pin_type = UsbCReceptaclePin
    specs = (USB_C_RECEPTACLE,)

    @staticmethod
    def supply_pins() -> tuple[UsbCReceptaclePin, ...]:
        """Every VBUS contact; all four carry the supply current together."""
        return (
            UsbCReceptaclePin.VBUS_A4,
            UsbCReceptaclePin.VBUS_A9,
            UsbCReceptaclePin.VBUS_B4,
            UsbCReceptaclePin.VBUS_B9,
        )

    @staticmethod
    def ground_pins() -> tuple[UsbCReceptaclePin, ...]:
        """Every ground contact and the shell."""
        return (
            UsbCReceptaclePin.GROUND_A1,
            UsbCReceptaclePin.GROUND_A12,
            UsbCReceptaclePin.GROUND_B1,
            UsbCReceptaclePin.GROUND_B12,
            UsbCReceptaclePin.SHELL,
        )
