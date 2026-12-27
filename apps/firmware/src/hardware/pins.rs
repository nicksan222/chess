//! The Pi header: which BCM line each net uses and in which direction.
//!
//! Hand-maintained mirror of the header map in `hardware/shared`. Every field is
//! written as a `Net` line followed by `name: Pin<BCM, Capability>`, so a test
//! there can compare this file with the board.
//!
//! These descriptors hold no Linux handles. `hardware::linux_gpio` opens the
//! lines this process drives itself; kernel drivers own the rest.

use core::marker::PhantomData;

/// A BCM-numbered line of the Pi's header.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
#[allow(
    clippy::upper_case_acronyms,
    reason = "GPIO is the board's name for the pin identity; renaming it would churn every adapter"
)]
pub struct GPIO(u8);

impl GPIO {
    pub const fn bcm_number(self) -> u8 {
        self.0
    }
}

/// The Pi reads this line.
#[derive(Clone, Copy, Debug)]
pub struct Input;
/// The Pi drives this line.
#[derive(Clone, Copy, Debug)]
pub struct Output;
/// Both ends drive this line, as on an I2C bus.
#[derive(Clone, Copy, Debug)]
pub struct InputOutput;

pub trait Readable {}
pub trait Writable {}

impl Readable for Input {}
impl Readable for InputOutput {}
impl Writable for Output {}
impl Writable for InputOutput {}

/// One header line. The capability decides at compile time whether an adapter
/// may read or drive it.
#[derive(Debug)]
pub struct Pin<const BCM: u8, Capability> {
    capability: PhantomData<Capability>,
}

impl<const BCM: u8, Capability> Pin<BCM, Capability> {
    const fn new() -> Self {
        Self {
            capability: PhantomData,
        }
    }

    pub const fn gpio(&self) -> GPIO {
        GPIO(BCM)
    }
}

/// The Hall expanders' own I2C bus.
#[derive(Debug)]
pub struct SensorBusPins {
    /// Net `I2C_SDA`.
    pub data: Pin<2, InputOutput>,
    /// Net `I2C_SCL`.
    pub clock: Pin<3, InputOutput>,
}

/// The touch controller. It has a bus of its own, so a stuck controller cannot
/// block the Hall expanders.
#[derive(Debug)]
pub struct TouchPins {
    /// Net `TOUCH_SDA`.
    pub data: Pin<23, InputOutput>,
    /// Net `TOUCH_SCL`.
    pub clock: Pin<24, InputOutput>,
    /// Net `TOUCH_INT_N`. Low while touched; relies on the Pi's pull-up.
    pub interrupt: Pin<4, Input>,
    /// Net `TOUCH_RST_N`. Active low; the module pulls it up.
    pub reset: Pin<17, Output>,
}

/// The screen on SPI0.
#[derive(Debug)]
pub struct DisplayPins {
    /// Net `LCD_MOSI`.
    pub data_out: Pin<10, Output>,
    /// Net `LCD_MISO`.
    pub data_in: Pin<9, Input>,
    /// Net `LCD_SCLK`.
    pub clock: Pin<11, Output>,
    /// Net `LCD_CS_N`.
    pub select: Pin<8, Output>,
    /// Net `LCD_DC`. Low for a command byte, high for its parameters and pixels.
    pub data_command: Pin<25, Output>,
    /// Net `LCD_RST_N`. Active low; the module pulls it up.
    pub reset: Pin<27, Output>,
    /// Net `LCD_BL_PWM`. The board pulls it down, so the backlight starts dark.
    pub backlight: Pin<13, Output>,
}

/// The LED chain on SPI1 and its power switch.
#[derive(Debug)]
pub struct LedPins {
    /// Net `LED_DATA`.
    pub data: Pin<20, Output>,
    /// Net `LED_CLK`.
    pub clock: Pin<21, Output>,
    /// Net `LED_EN`. Active high; the board pulls it down, so the LEDs have no
    /// power until firmware asks for it.
    pub enable: Pin<26, Output>,
    /// Net `LED_FAULT_N`. Low while the power switch limits or shuts down.
    pub fault: Pin<16, Input>,
}

/// The serial console on its three test pads.
#[derive(Debug)]
pub struct ConsolePins {
    /// Net `UART_TX`.
    pub transmit: Pin<14, Output>,
    /// Net `UART_RX`.
    pub receive: Pin<15, Input>,
}

/// Every header line the board connects, by role.
#[derive(Debug)]
pub struct BoardPins {
    pub sensors: SensorBusPins,
    pub touch: TouchPins,
    pub display: DisplayPins,
    pub leds: LedPins,
    pub console: ConsolePins,
}

impl BoardPins {
    pub const fn get() -> Self {
        Self {
            sensors: SensorBusPins {
                data: Pin::new(),
                clock: Pin::new(),
            },
            touch: TouchPins {
                data: Pin::new(),
                clock: Pin::new(),
                interrupt: Pin::new(),
                reset: Pin::new(),
            },
            display: DisplayPins {
                data_out: Pin::new(),
                data_in: Pin::new(),
                clock: Pin::new(),
                select: Pin::new(),
                data_command: Pin::new(),
                reset: Pin::new(),
                backlight: Pin::new(),
            },
            leds: LedPins {
                data: Pin::new(),
                clock: Pin::new(),
                enable: Pin::new(),
                fault: Pin::new(),
            },
            console: ConsolePins {
                transmit: Pin::new(),
                receive: Pin::new(),
            },
        }
    }
}

#[cfg(test)]
mod tests {
    use std::collections::HashSet;

    use super::*;

    fn wiring(pins: &BoardPins) -> [(&'static str, u8); 19] {
        [
            ("I2C_SDA", pins.sensors.data.gpio()),
            ("I2C_SCL", pins.sensors.clock.gpio()),
            ("TOUCH_SDA", pins.touch.data.gpio()),
            ("TOUCH_SCL", pins.touch.clock.gpio()),
            ("TOUCH_INT_N", pins.touch.interrupt.gpio()),
            ("TOUCH_RST_N", pins.touch.reset.gpio()),
            ("LCD_MOSI", pins.display.data_out.gpio()),
            ("LCD_MISO", pins.display.data_in.gpio()),
            ("LCD_SCLK", pins.display.clock.gpio()),
            ("LCD_CS_N", pins.display.select.gpio()),
            ("LCD_DC", pins.display.data_command.gpio()),
            ("LCD_RST_N", pins.display.reset.gpio()),
            ("LCD_BL_PWM", pins.display.backlight.gpio()),
            ("LED_DATA", pins.leds.data.gpio()),
            ("LED_CLK", pins.leds.clock.gpio()),
            ("LED_EN", pins.leds.enable.gpio()),
            ("LED_FAULT_N", pins.leds.fault.gpio()),
            ("UART_TX", pins.console.transmit.gpio()),
            ("UART_RX", pins.console.receive.gpio()),
        ]
        .map(|(net, gpio)| (net, gpio.bcm_number()))
    }

    #[test]
    fn every_net_uses_its_line_of_the_final_header_map() {
        assert_eq!(
            wiring(&BoardPins::get()),
            [
                ("I2C_SDA", 2),
                ("I2C_SCL", 3),
                ("TOUCH_SDA", 23),
                ("TOUCH_SCL", 24),
                ("TOUCH_INT_N", 4),
                ("TOUCH_RST_N", 17),
                ("LCD_MOSI", 10),
                ("LCD_MISO", 9),
                ("LCD_SCLK", 11),
                ("LCD_CS_N", 8),
                ("LCD_DC", 25),
                ("LCD_RST_N", 27),
                ("LCD_BL_PWM", 13),
                ("LED_DATA", 20),
                ("LED_CLK", 21),
                ("LED_EN", 26),
                ("LED_FAULT_N", 16),
                ("UART_TX", 14),
                ("UART_RX", 15),
            ]
        );
    }

    #[test]
    fn no_line_is_shared_or_one_the_board_must_leave_alone() {
        let used: HashSet<u8> = wiring(&BoardPins::get()).map(|(_, bcm)| bcm).into();
        assert_eq!(used.len(), 19, "every net has a line of its own");
        // GPIO0 and GPIO1 are never connected; SPI1 takes GPIO18 and GPIO19.
        for reserved in [0, 1, 18, 19] {
            assert!(!used.contains(&reserved), "GPIO{reserved}");
        }
    }

    #[test]
    fn capabilities_are_enforced_by_pin_types() {
        fn read<const BCM: u8, C: Readable>(_: &Pin<BCM, C>) {}
        fn write<const BCM: u8, C: Writable>(_: &Pin<BCM, C>) {}

        let pins = BoardPins::get();
        read(&pins.sensors.data);
        write(&pins.sensors.data);
        read(&pins.touch.interrupt);
        write(&pins.touch.reset);
        write(&pins.display.data_command);
        read(&pins.leds.fault);
        write(&pins.leds.enable);
    }
}
