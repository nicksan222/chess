//! Single GPIO lines requested from a Linux GPIO character device.
//!
//! The kernel holds a line for as long as its value here lives. Whether a
//! released output falls back to an input is a boot setting of the image
//! (`dtparam=strict_gpiod`), not something this process can promise.

use std::{fmt, path::Path};

use embedded_hal::digital::{self, ErrorKind, ErrorType, InputPin, OutputPin, PinState};
use gpiocdev::{
    Request,
    line::{Bias, Value},
    request::Builder,
};

use super::pins::{Pin, Readable, Writable};
use crate::board::GPIO_CONSUMER;

/// A line this process reads. Every one of them idles high.
#[derive(Debug)]
pub struct InputLine(Request);

impl InputLine {
    /// The request before it is sent, so that a test can read it.
    fn builder<const BCM: u8, C: Readable>(chip: &Path, pin: &Pin<BCM, C>) -> Builder {
        let mut builder = Request::builder();
        builder
            .on_chip(chip)
            .with_consumer(GPIO_CONSUMER)
            .with_line(u32::from(pin.gpio().bcm_number()))
            .as_input()
            .with_bias(Bias::PullUp);
        builder
    }

    /// Requests `pin` from the GPIO `chip` as an input with the Pi's own pull-up.
    ///
    /// The Pi starts most pins with a pull-down, which would work against a pull-up
    /// resistor on the board.
    ///
    /// # Errors
    /// Returns the kernel's error when the chip is missing or the line is taken.
    pub fn open<const BCM: u8, C: Readable>(
        chip: impl AsRef<Path>,
        pin: &Pin<BCM, C>,
    ) -> Result<Self, LinuxGpioError> {
        Self::builder(chip.as_ref(), pin)
            .request()
            .map(Self)
            .map_err(LinuxGpioError)
    }
}

impl ErrorType for InputLine {
    type Error = LinuxGpioError;
}

impl InputPin for InputLine {
    fn is_high(&mut self) -> Result<bool, Self::Error> {
        Ok(self.0.lone_value().map_err(LinuxGpioError)? == Value::Active)
    }

    fn is_low(&mut self) -> Result<bool, Self::Error> {
        self.is_high().map(|high| !high)
    }
}

/// A line this process drives.
#[derive(Debug)]
pub struct OutputLine(Request);

impl OutputLine {
    /// The request before it is sent, so that a test can read it.
    fn builder<const BCM: u8, C: Writable>(
        chip: &Path,
        pin: &Pin<BCM, C>,
        initial: PinState,
    ) -> Builder {
        let mut builder = Request::builder();
        builder
            .on_chip(chip)
            .with_consumer(GPIO_CONSUMER)
            .with_line(u32::from(pin.gpio().bcm_number()))
            .as_output(value(initial));
        builder
    }

    /// Requests `pin` from the GPIO `chip` as an output that starts at
    /// `initial`, so the line never shows another level in between.
    ///
    /// # Errors
    /// Returns the kernel's error when the chip is missing or the line is taken.
    pub fn open<const BCM: u8, C: Writable>(
        chip: impl AsRef<Path>,
        pin: &Pin<BCM, C>,
        initial: PinState,
    ) -> Result<Self, LinuxGpioError> {
        Self::builder(chip.as_ref(), pin, initial)
            .request()
            .map(Self)
            .map_err(LinuxGpioError)
    }

    fn drive(&mut self, state: PinState) -> Result<(), LinuxGpioError> {
        self.0
            .set_lone_value(value(state))
            .map(drop)
            .map_err(LinuxGpioError)
    }
}

impl ErrorType for OutputLine {
    type Error = LinuxGpioError;
}

impl OutputPin for OutputLine {
    fn set_low(&mut self) -> Result<(), Self::Error> {
        self.drive(PinState::Low)
    }

    fn set_high(&mut self) -> Result<(), Self::Error> {
        self.drive(PinState::High)
    }
}

/// Lines are requested active high, so the electrical level is the value.
const fn value(state: PinState) -> Value {
    match state {
        PinState::Low => Value::Inactive,
        PinState::High => Value::Active,
    }
}

/// A Linux GPIO failure, retaining its operating-system cause.
#[derive(Debug)]
pub struct LinuxGpioError(gpiocdev::Error);

impl digital::Error for LinuxGpioError {
    fn kind(&self) -> ErrorKind {
        ErrorKind::Other
    }
}

impl fmt::Display for LinuxGpioError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        self.0.fmt(formatter)
    }
}

impl std::error::Error for LinuxGpioError {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        Some(&self.0)
    }
}

#[cfg(test)]
mod tests {
    use gpiocdev::line::{Config, Direction};

    use super::*;
    use crate::hardware::pins::{BoardPins, GPIO};

    const NO_CHIP: &str = "/dev/gpiochip-does-not-exist";

    #[test]
    fn a_line_level_is_its_electrical_level() {
        assert_eq!(value(PinState::Low), Value::Inactive);
        assert_eq!(value(PinState::High), Value::Active);
    }

    /// The one line that a request takes, and every setting of it.
    #[track_caller]
    fn assert_asks_for(request: &Builder, pin: GPIO, settings: &Config) {
        let line = u32::from(pin.bcm_number());
        let request = request.config();
        assert_eq!(request.lines(), &[line]);
        assert_eq!(request.line_config(line), Some(settings));
    }

    /// The board counts on the pull-up: `signals/levels/raspberry_pi.py` in `hardware/pcb`.
    #[test]
    fn an_input_is_its_own_pin_active_high_and_pulled_up() {
        let fault = BoardPins::get().leds.fault;
        let settings = Config {
            direction: Some(Direction::Input),
            bias: Some(Bias::PullUp),
            ..Config::default()
        };
        let request = InputLine::builder(Path::new(NO_CHIP), &fault);
        assert_asks_for(&request, fault.gpio(), &settings);
    }

    /// Without a drive setting the kernel drives a line both ways. An open drain could not
    /// switch the LEDs on: the board only pulls `LED_EN` down.
    #[test]
    fn an_output_is_its_own_pin_active_high_and_starts_as_asked() {
        let enable = BoardPins::get().leds.enable;
        for (initial, value) in [
            (PinState::Low, Value::Inactive),
            (PinState::High, Value::Active),
        ] {
            let settings = Config {
                direction: Some(Direction::Output),
                value: Some(value),
                ..Config::default()
            };
            let request = OutputLine::builder(Path::new(NO_CHIP), &enable, initial);
            assert_asks_for(&request, enable.gpio(), &settings);
        }
    }

    #[test]
    fn a_missing_chip_fails_to_open_and_names_the_cause() {
        let pins = BoardPins::get();
        let input = InputLine::open(NO_CHIP, &pins.leds.fault);
        assert!(!input.unwrap_err().to_string().is_empty());
        let output = OutputLine::open(NO_CHIP, &pins.leds.enable, PinState::Low);
        assert!(!output.unwrap_err().to_string().is_empty());
    }
}
