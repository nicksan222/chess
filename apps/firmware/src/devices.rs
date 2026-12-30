//! Opens the devices of the board this firmware runs on.
//!
//! Each function is called until it succeeds once. The device it returns is then
//! set up again after a failure, never opened twice; dropping it releases its
//! lines and buses.

use embedded_hal::digital::PinState;
use linux_embedded_hal::Delay;

use crate::{
    board::{
        BACKLIGHT_PWM_CHANNEL, BACKLIGHT_PWM_LABEL, DEVICE_TREE, DISPLAY_SPI, GPIO_CHIP, LED_SPI,
        PWM_CLASS, TOUCH_BUS,
    },
    hardware::{
        backlight::PwmBacklight,
        display::{Display, DisplayError, Panel, WRITE_HERTZ},
        leds::{Chain, LedChain, LedError, SPI_HERTZ},
        linux_gpio::{InputLine, OutputLine},
        linux_i2c::LinuxI2c,
        linux_spi::LinuxSpi,
        pins::BoardPins,
        touch::{Ft6336, TouchError, TouchReader},
    },
};

/// The screen, not yet set up.
///
/// # Errors
///
/// Fails when the SPI device or a control line cannot be opened.
pub fn panel() -> Result<impl Panel + Send, DisplayError> {
    let pins = BoardPins::get().display;
    Ok(Display::new(
        LinuxSpi::open(DISPLAY_SPI, WRITE_HERTZ).map_err(DisplayError::bus)?,
        OutputLine::open(GPIO_CHIP, &pins.data_command, PinState::High)
            .map_err(DisplayError::line)?,
        OutputLine::open(GPIO_CHIP, &pins.reset, PinState::High).map_err(DisplayError::line)?,
        Delay,
    ))
}

/// The screen's light. It is looked up whenever it is set.
pub fn backlight() -> PwmBacklight {
    PwmBacklight::new(
        PWM_CLASS,
        DEVICE_TREE,
        BACKLIGHT_PWM_LABEL,
        BACKLIGHT_PWM_CHANNEL,
    )
}

/// The touch controller, not yet set up.
///
/// # Errors
///
/// Fails when its bus or a control line cannot be opened.
pub fn touch() -> Result<impl TouchReader + Send, TouchError> {
    let pins = BoardPins::get().touch;
    Ok(Ft6336::new(
        LinuxI2c::open(TOUCH_BUS).map_err(TouchError::bus)?,
        InputLine::open(GPIO_CHIP, &pins.interrupt).map_err(TouchError::line)?,
        OutputLine::open(GPIO_CHIP, &pins.reset, PinState::High).map_err(TouchError::line)?,
        Delay,
    ))
}

/// The LED chain, without power.
///
/// # Errors
///
/// Fails when the SPI device or a control line cannot be opened.
pub fn leds() -> Result<impl Chain + Send, LedError> {
    let pins = BoardPins::get().leds;
    // The enable line comes first: from then on the chain is known to be dark.
    let enable =
        OutputLine::open(GPIO_CHIP, &pins.enable, PinState::Low).map_err(LedError::line)?;
    let fault = InputLine::open(GPIO_CHIP, &pins.fault).map_err(LedError::line)?;
    let spi = LinuxSpi::open(LED_SPI, SPI_HERTZ).map_err(LedError::bus)?;
    Ok(LedChain::new(spi, enable, fault, Delay))
}
