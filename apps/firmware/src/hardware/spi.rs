//! What the board's SPI drivers need beyond `embedded-hal`.

use embedded_hal::spi::SpiDevice;

/// An SPI device whose clock can change between transfers, for a chip that is
/// written faster than it can be read.
pub trait ClockedSpi: SpiDevice {
    /// Runs every following transfer at no more than `hertz`.
    ///
    /// # Errors
    /// Returns the bus error when the clock is not accepted.
    fn set_clock(&mut self, hertz: u32) -> Result<(), Self::Error>;
}
