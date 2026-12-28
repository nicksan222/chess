"""2 x 20 socket that a Raspberry Pi plugs into from below (ZHOURI 2.54-2*20).

Holes follow ZHOURI drawing 2.54-2*N, revision A/1, sheet 1. Megastar ZX-PM2.54-2-20PY
asks for the same ones. The Pi fixes where each pin lies, so the lands are drawn as seen
from the top of the board although the body hangs below: long side along Y, pins 1 and 2
at +Y, the odd pins towards -X.
"""

from pcb.harness import (
    BoardComponent,
    BoardRegistry,
    ComponentDefinition,
    Courtyard,
    LandPattern,
    Net,
    NoConnect,
    PackageMarkings,
    Pad,
    PadKind,
    PadShape,
    PinRole,
    Placement,
    Point,
    Product,
)
from shared.components import PI_SOCKET
from shared.dimensions.track_plan import PI_HEADER_PAD_DIAMETER_MM
from shared.electronics.raspberry_pi_header import RaspberryPiHeaderPin

LENGTH_MM, WIDTH_MM, HEIGHT_MM = PI_SOCKET.require_body_mm()
PITCH_MM = 2.54
HOLE_MM = 1.02
FIRST_PAIR_Y_MM = 19 * PITCH_MM / 2


def _socket_pad(pin: RaspberryPiHeaderPin) -> Pad[RaspberryPiHeaderPin]:
    """One of two rows of 20 plated holes; the square one is pin 1."""
    pair, is_even = divmod(int(pin) - 1, 2)
    return Pad(
        pin,
        Point((is_even - 0.5) * PITCH_MM, FIRST_PAIR_Y_MM - pair * PITCH_MM),
        PI_HEADER_PAD_DIAMETER_MM,
        PI_HEADER_PAD_DIAMETER_MM,
        PadKind.THROUGH_HOLE,
        PadShape.RECTANGLE
        if pin is RaspberryPiHeaderPin.THREE_VOLTS_THREE
        else PadShape.CIRCLE,
        HOLE_MM,
        solder_mask_margin_mm=0.05,
    )


PI_SOCKET_DEFINITION = ComponentDefinition(
    product=Product(
        key=PI_SOCKET.key,
        manufacturer=PI_SOCKET.manufacturer,
        part_number=PI_SOCKET.mpn,
        package=PI_SOCKET.package,
        body_mm=(WIDTH_MM, LENGTH_MM, HEIGHT_MM),
        datasheet=PI_SOCKET.datasheet,
        description=PI_SOCKET.description,
    ),
    pin_type=RaspberryPiHeaderPin,
    courtyard=Courtyard(5.5, 51.5),
    land_pattern=LandPattern(
        RaspberryPiHeaderPin,
        tuple(_socket_pad(pin) for pin in RaspberryPiHeaderPin),
        board_top_view=True,
    ),
    markings=PackageMarkings(
        pin_one=Point(-3.10, FIRST_PAIR_Y_MM),
        reference_at=Point(0.0, 26.60),
        body_outline=True,
    ),
    pin_roles=dict.fromkeys(RaspberryPiHeaderPin, PinRole.PASSIVE),
)


class HostGpioSocket40Pin(BoardComponent[RaspberryPiHeaderPin]):
    """Every pin of the Pi by its function on this board."""

    def __init__(
        self,
        registry: BoardRegistry,
        *,
        reference: str,
        placement: Placement,
        purpose: str,
        three_volts_three: Net | NoConnect,
        five_volts: Net | NoConnect,
        i2c_sda_gpio2: Net | NoConnect,
        five_volts_alt: Net | NoConnect,
        i2c_scl_gpio3: Net | NoConnect,
        ground_6: Net | NoConnect,
        touch_int_n_gpio4: Net | NoConnect,
        uart_tx_gpio14: Net | NoConnect,
        ground_9: Net | NoConnect,
        uart_rx_gpio15: Net | NoConnect,
        touch_rst_n_gpio17: Net | NoConnect,
        spi1_ce0_gpio18: Net | NoConnect,
        lcd_rst_n_gpio27: Net | NoConnect,
        ground_14: Net | NoConnect,
        spare_gpio22: Net | NoConnect,
        touch_sda_gpio23: Net | NoConnect,
        three_volts_three_alt: Net | NoConnect,
        touch_scl_gpio24: Net | NoConnect,
        lcd_mosi_gpio10: Net | NoConnect,
        ground_20: Net | NoConnect,
        lcd_miso_gpio9: Net | NoConnect,
        lcd_dc_gpio25: Net | NoConnect,
        lcd_sclk_gpio11: Net | NoConnect,
        lcd_cs_n_gpio8: Net | NoConnect,
        ground_25: Net | NoConnect,
        spare_gpio7: Net | NoConnect,
        id_eeprom_data_gpio0: Net | NoConnect,
        id_eeprom_clock_gpio1: Net | NoConnect,
        spare_gpio5: Net | NoConnect,
        ground_30: Net | NoConnect,
        spare_gpio6: Net | NoConnect,
        spare_gpio12: Net | NoConnect,
        lcd_bl_pwm_gpio13: Net | NoConnect,
        ground_34: Net | NoConnect,
        spi1_miso_gpio19: Net | NoConnect,
        led_fault_n_gpio16: Net | NoConnect,
        led_en_gpio26: Net | NoConnect,
        led_data_gpio20: Net | NoConnect,
        ground_39: Net | NoConnect,
        led_clk_gpio21: Net | NoConnect,
    ) -> None:
        super().__init__(
            registry=registry,
            reference=reference,
            definition=PI_SOCKET_DEFINITION,
            placement=placement,
            purpose=purpose,
            pins={
                RaspberryPiHeaderPin.THREE_VOLTS_THREE: three_volts_three,
                RaspberryPiHeaderPin.FIVE_VOLTS: five_volts,
                RaspberryPiHeaderPin.I2C_SDA_GPIO2: i2c_sda_gpio2,
                RaspberryPiHeaderPin.FIVE_VOLTS_ALT: five_volts_alt,
                RaspberryPiHeaderPin.I2C_SCL_GPIO3: i2c_scl_gpio3,
                RaspberryPiHeaderPin.GROUND_6: ground_6,
                RaspberryPiHeaderPin.TOUCH_INT_N_GPIO4: touch_int_n_gpio4,
                RaspberryPiHeaderPin.UART_TX_GPIO14: uart_tx_gpio14,
                RaspberryPiHeaderPin.GROUND_9: ground_9,
                RaspberryPiHeaderPin.UART_RX_GPIO15: uart_rx_gpio15,
                RaspberryPiHeaderPin.TOUCH_RST_N_GPIO17: touch_rst_n_gpio17,
                RaspberryPiHeaderPin.SPI1_CE0_GPIO18: spi1_ce0_gpio18,
                RaspberryPiHeaderPin.LCD_RST_N_GPIO27: lcd_rst_n_gpio27,
                RaspberryPiHeaderPin.GROUND_14: ground_14,
                RaspberryPiHeaderPin.SPARE_GPIO22: spare_gpio22,
                RaspberryPiHeaderPin.TOUCH_SDA_GPIO23: touch_sda_gpio23,
                RaspberryPiHeaderPin.THREE_VOLTS_THREE_ALT: three_volts_three_alt,
                RaspberryPiHeaderPin.TOUCH_SCL_GPIO24: touch_scl_gpio24,
                RaspberryPiHeaderPin.LCD_MOSI_GPIO10: lcd_mosi_gpio10,
                RaspberryPiHeaderPin.GROUND_20: ground_20,
                RaspberryPiHeaderPin.LCD_MISO_GPIO9: lcd_miso_gpio9,
                RaspberryPiHeaderPin.LCD_DC_GPIO25: lcd_dc_gpio25,
                RaspberryPiHeaderPin.LCD_SCLK_GPIO11: lcd_sclk_gpio11,
                RaspberryPiHeaderPin.LCD_CS_N_GPIO8: lcd_cs_n_gpio8,
                RaspberryPiHeaderPin.GROUND_25: ground_25,
                RaspberryPiHeaderPin.SPARE_GPIO7: spare_gpio7,
                RaspberryPiHeaderPin.ID_EEPROM_DATA_GPIO0: id_eeprom_data_gpio0,
                RaspberryPiHeaderPin.ID_EEPROM_CLOCK_GPIO1: id_eeprom_clock_gpio1,
                RaspberryPiHeaderPin.SPARE_GPIO5: spare_gpio5,
                RaspberryPiHeaderPin.GROUND_30: ground_30,
                RaspberryPiHeaderPin.SPARE_GPIO6: spare_gpio6,
                RaspberryPiHeaderPin.SPARE_GPIO12: spare_gpio12,
                RaspberryPiHeaderPin.LCD_BL_PWM_GPIO13: lcd_bl_pwm_gpio13,
                RaspberryPiHeaderPin.GROUND_34: ground_34,
                RaspberryPiHeaderPin.SPI1_MISO_GPIO19: spi1_miso_gpio19,
                RaspberryPiHeaderPin.LED_FAULT_N_GPIO16: led_fault_n_gpio16,
                RaspberryPiHeaderPin.LED_EN_GPIO26: led_en_gpio26,
                RaspberryPiHeaderPin.LED_DATA_GPIO20: led_data_gpio20,
                RaspberryPiHeaderPin.GROUND_39: ground_39,
                RaspberryPiHeaderPin.LED_CLK_GPIO21: led_clk_gpio21,
            },
        )
