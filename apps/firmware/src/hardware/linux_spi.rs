//! An SPI device behind a Linux `spidev` character device.

use std::path::Path;

use embedded_hal::spi::{ErrorType, Operation, SpiDevice};
use linux_embedded_hal::{
    SPIError, SpidevDevice,
    spidev::{SpiModeFlags, SpidevOptions},
};

use super::spi::ClockedSpi;

/// An open device such as `/dev/spidev0.0`, in mode 0 and most significant bit
/// first, which is what every SPI chip on this board expects.
pub struct LinuxSpi(SpidevDevice);

impl std::fmt::Debug for LinuxSpi {
    fn fmt(&self, formatter: &mut std::fmt::Formatter<'_>) -> std::fmt::Result {
        formatter.debug_tuple("LinuxSpi").finish_non_exhaustive()
    }
}

impl LinuxSpi {
    /// Opens `path` with a clock of at most `hertz`.
    ///
    /// # Errors
    /// Returns the kernel's error when the device is missing or refuses the
    /// settings.
    pub fn open(path: impl AsRef<Path>, hertz: u32) -> Result<Self, SPIError> {
        let mut device = SpidevDevice::open(path)?;
        device.configure(
            &SpidevOptions::new()
                .bits_per_word(8)
                .max_speed_hz(hertz)
                .lsb_first(false)
                .mode(SpiModeFlags::SPI_MODE_0)
                .build(),
        )?;
        Ok(Self(device))
    }
}

impl ErrorType for LinuxSpi {
    type Error = SPIError;
}

impl SpiDevice for LinuxSpi {
    fn transaction(&mut self, operations: &mut [Operation<'_, u8>]) -> Result<(), Self::Error> {
        self.0.transaction(operations)
    }
}

impl ClockedSpi for LinuxSpi {
    fn set_clock(&mut self, hertz: u32) -> Result<(), Self::Error> {
        Ok(self
            .0
            .configure(&SpidevOptions::new().max_speed_hz(hertz).build())?)
    }
}

#[cfg(test)]
mod tests {
    use std::io::ErrorKind;

    use super::*;

    #[test]
    fn a_missing_device_fails_to_open() {
        let error = LinuxSpi::open("/dev/spidev-does-not-exist", 1).unwrap_err();
        assert_eq!(error.inner().kind(), ErrorKind::NotFound);
    }

    #[test]
    fn a_file_that_is_not_an_spi_device_is_refused() {
        assert!(LinuxSpi::open("/dev/null", 1).is_err());
    }
}
