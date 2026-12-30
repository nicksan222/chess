//! The LED chain together with its power switch.

use core::fmt;
use std::time::Duration;

use embedded_hal::{
    delay::DelayNs,
    digital::{InputPin, OutputPin},
    spi::SpiDevice,
};
use tokio::time::Instant;

use super::encoding::encode_blank;

/// The chain's clock. A frame then takes about a millisecond, and every LED has
/// ample time to pass the signal on to the next.
pub const SPI_HERTZ: u32 = 2_000_000;

/// How long blank frames are streamed once the switch is on. It also feeds the
/// buffer in the chain's data lines, so a frame sent before the LED supply has
/// risen is lost. The board's checks hold that rise to this time, with either
/// switch that fits the board.
const BLANKING_MS: u32 = 25;
/// How long a fault is ignored after the switch was turned on: it first charges
/// the LED capacitors at its current limit and reports that as a fault.
// Not a `tuning!` value: the board's data sheet sets it.
// ast-grep-ignore: no-hardcoded-timing
const FAULT_BLANKING: Duration = Duration::from_millis(50);

/// Why the LEDs could not be driven.
#[derive(Clone, Debug, Eq, PartialEq)]
pub enum LedError {
    /// The SPI transfer failed.
    Bus(String),
    /// The enable or fault line could not be used.
    Line(String),
    /// The power switch limits the current or has shut down.
    Fault,
}

impl LedError {
    pub(crate) fn bus(cause: impl fmt::Debug) -> Self {
        Self::Bus(format!("{cause:?}"))
    }

    pub(crate) fn line(cause: impl fmt::Debug) -> Self {
        Self::Line(format!("{cause:?}"))
    }
}

impl fmt::Display for LedError {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Bus(cause) => write!(formatter, "LED SPI error: {cause}"),
            Self::Line(cause) => write!(formatter, "LED control line error: {cause}"),
            Self::Fault => formatter.write_str("the LED power switch reports a fault"),
        }
    }
}

impl std::error::Error for LedError {}

/// What the LED worker needs from the chain, whatever wires are behind it.
pub trait Chain {
    /// Switches the chain on if needed and sends one encoded frame.
    ///
    /// # Errors
    ///
    /// Returns [`LedError`] when the chain cannot be reached.
    fn show(&mut self, encoded: &[u8], now: Instant) -> Result<(), LedError>;

    /// Whether the chain has been on for long enough to judge, and is fine.
    ///
    /// # Errors
    ///
    /// Fails with [`LedError::Fault`] while the power switch reports one, except
    /// during the first moments after it was turned on.
    fn check(&mut self, now: Instant) -> Result<bool, LedError>;

    /// Blanks the chain and cuts its power. The power goes even when the blank
    /// frame cannot be sent.
    ///
    /// # Errors
    ///
    /// Returns [`LedError`] when either step fails.
    fn switch_off(&mut self) -> Result<(), LedError>;
}

/// The chain has power only while it shows something. Dropping this switches it
/// off. A firmware that crashes or is killed drops nothing: the kernel then
/// releases the enable line (`strict_gpiod` in the image), and the board pulls it
/// low.
pub struct LedChain<SPI, EN, FAULT, DELAY>
where
    SPI: SpiDevice,
    EN: OutputPin,
    FAULT: InputPin,
    DELAY: DelayNs,
{
    spi: SPI,
    enable: EN,
    fault: FAULT,
    delay: DELAY,
    powered_since: Option<Instant>,
}

impl<SPI, EN, FAULT, DELAY> fmt::Debug for LedChain<SPI, EN, FAULT, DELAY>
where
    SPI: SpiDevice,
    EN: OutputPin,
    FAULT: InputPin,
    DELAY: DelayNs,
{
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        formatter
            .debug_struct("LedChain")
            .field("powered_since", &self.powered_since)
            .finish_non_exhaustive()
    }
}

impl<SPI, EN, FAULT, DELAY> LedChain<SPI, EN, FAULT, DELAY>
where
    SPI: SpiDevice,
    EN: OutputPin,
    FAULT: InputPin,
    DELAY: DelayNs,
{
    /// Takes the chain with its active-high `enable` line already low. `fault`
    /// is low while the switch limits or has shut down.
    pub const fn new(spi: SPI, enable: EN, fault: FAULT, delay: DELAY) -> Self {
        Self {
            spi,
            enable,
            fault,
            delay,
            powered_since: None,
        }
    }

    fn power_on(&mut self, now: Instant) -> Result<(), LedError> {
        // Set first, so that a failure on the way is followed by a full switch-off.
        self.powered_since = Some(now);
        self.enable.set_high().map_err(LedError::line)?;
        let blank = encode_blank();
        for _ in 0..BLANKING_MS {
            self.spi.write(&blank).map_err(LedError::bus)?;
            self.delay.delay_ms(1);
        }
        self.spi.write(&blank).map_err(LedError::bus)
    }
}

impl<SPI, EN, FAULT, DELAY> Chain for LedChain<SPI, EN, FAULT, DELAY>
where
    SPI: SpiDevice,
    EN: OutputPin,
    FAULT: InputPin,
    DELAY: DelayNs,
{
    fn show(&mut self, encoded: &[u8], now: Instant) -> Result<(), LedError> {
        if self.powered_since.is_none() {
            self.power_on(now)?;
        }
        self.spi.write(encoded).map_err(LedError::bus)
    }

    fn check(&mut self, now: Instant) -> Result<bool, LedError> {
        let settled = self
            .powered_since
            .is_some_and(|since| now.saturating_duration_since(since) >= FAULT_BLANKING);
        if settled && self.fault.is_low().map_err(LedError::line)? {
            return Err(LedError::Fault);
        }
        Ok(settled)
    }

    fn switch_off(&mut self) -> Result<(), LedError> {
        if self.powered_since.is_none() {
            return Ok(());
        }
        let blanked = self.spi.write(&encode_blank()).map_err(LedError::bus);
        self.enable.set_low().map_err(LedError::line)?;
        self.powered_since = None;
        blanked
    }
}

impl<SPI, EN, FAULT, DELAY> Drop for LedChain<SPI, EN, FAULT, DELAY>
where
    SPI: SpiDevice,
    EN: OutputPin,
    FAULT: InputPin,
    DELAY: DelayNs,
{
    fn drop(&mut self) {
        if let Err(error) = self.switch_off() {
            logger::error!("switching the LEDs off: {error}");
        }
    }
}
