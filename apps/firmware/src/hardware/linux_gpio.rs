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
};

use super::pins::{Pin, Readable, Writable};
use crate::board::GPIO_CONSUMER;

/// What holds an input at its idle level.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Pull {
    /// The Pi's own pull-up resistor.
    Up,
    /// A resistor on the board.
    Board,
}

/// A line this process reads.
#[derive(Debug)]
pub struct InputLine(Request);

impl InputLine {
    /// Requests `pin` from the GPIO `chip` as an input.
    ///
    /// # Errors
    /// Returns the kernel's error when the chip is missing or the line is taken.
    pub fn open<const BCM: u8, C: Readable>(
        chip: impl AsRef<Path>,
        pin: &Pin<BCM, C>,
        pull: Pull,
    ) -> Result<Self, LinuxGpioError> {
        let mut request = Request::builder();
        request
            .on_chip(chip.as_ref())
            .with_consumer(GPIO_CONSUMER)
            .with_line(u32::from(pin.gpio().bcm_number()))
            .as_input();
        if pull == Pull::Up {
            request.with_bias(Bias::PullUp);
        }
        request.request().map(Self).map_err(LinuxGpioError)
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
        Request::builder()
            .on_chip(chip.as_ref())
            .with_consumer(GPIO_CONSUMER)
            .with_line(u32::from(pin.gpio().bcm_number()))
            .as_output(value(initial))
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
    use super::*;
    use crate::hardware::pins::BoardPins;

    const NO_CHIP: &str = "/dev/gpiochip-does-not-exist";

    #[test]
    fn a_line_level_is_its_electrical_level() {
        assert_eq!(value(PinState::Low), Value::Inactive);
        assert_eq!(value(PinState::High), Value::Active);
    }

    #[test]
    fn a_missing_chip_fails_to_open_and_names_the_cause() {
        let pins = BoardPins::get();
        for pull in [Pull::Up, Pull::Board] {
            let input = InputLine::open(NO_CHIP, &pins.leds.fault, pull);
            assert!(!input.unwrap_err().to_string().is_empty());
        }
        let output = OutputLine::open(NO_CHIP, &pins.leds.enable, PinState::Low);
        assert!(!output.unwrap_err().to_string().is_empty());
    }
}
