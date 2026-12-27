//! Driver for the 3.5 inch screen installed in the board.

mod st7796;

mod error;
mod frame;

use core::{convert::Infallible, ops::Range};

use embedded_graphics::{
    Pixel,
    draw_target::DrawTarget,
    geometry::{OriginDimensions, Size},
    pixelcolor::Rgb565,
};
use embedded_hal::{delay::DelayNs, digital::OutputPin};

use super::{orientation::Orientation, spi::ClockedSpi};
use frame::Frame;
use st7796::Controller;

pub use error::DisplayError;
pub use st7796::WRITE_HERTZ;

/// Width of the installed screen in pixels, held upright.
pub const WIDTH: u16 = 320;
/// Height of the installed screen in pixels, held upright.
pub const HEIGHT: u16 = 480;

/// A screen that shows what was drawn on it. [`Display`] is the installed one;
/// tests replace it to script failures.
///
/// Drawing changes the picture in memory only; [`Self::flush`] sends it.
pub trait Panel: DrawTarget<Color = Rgb565, Error = Infallible> {
    /// Resets the panel and sets it up. Its memory then holds noise until the
    /// next [`Self::flush`] sends the whole picture. Blocks for about 300 ms.
    ///
    /// # Errors
    ///
    /// Returns [`DisplayError`] when the panel cannot be reached.
    fn initialize(&mut self) -> Result<(), DisplayError>;

    /// Turns the picture. The panel applies this to rows as they are written,
    /// so the next [`Self::flush`] sends the whole picture.
    ///
    /// # Errors
    ///
    /// Returns [`DisplayError`] when the panel cannot be reached; the new
    /// orientation then applies from the next [`Self::initialize`].
    fn set_orientation(&mut self, orientation: Orientation) -> Result<(), DisplayError>;

    /// Sends the rows that differ from what the panel shows.
    ///
    /// # Errors
    ///
    /// Returns [`DisplayError`] when the panel cannot be reached; the next
    /// flush then sends the whole picture.
    fn flush(&mut self) -> Result<(), DisplayError>;

    /// Reads the panel's status back and compares it with the settings
    /// [`Self::initialize`] gave it.
    ///
    /// # Errors
    ///
    /// Returns [`DisplayError`] when the read itself fails.
    fn is_healthy(&mut self) -> Result<bool, DisplayError>;

    /// Sends the next tenth of the picture again. A disturbed transfer leaves
    /// wrong pixels that no status tells of; ten calls replace all of them.
    ///
    /// # Errors
    ///
    /// Returns [`DisplayError`] when the panel cannot be reached; the next
    /// flush then sends the whole picture.
    fn refresh(&mut self) -> Result<(), DisplayError>;
}

/// Buffered driver for the screen installed in the board.
///
/// Construction performs no I/O. Everything else is in [`Panel`].
pub struct Display<SPI, DC, RST, DELAY> {
    controller: Controller<SPI, DC, RST, DELAY>,
    frame: Frame,
    orientation: Orientation,
}

impl<SPI, DC, RST, DELAY> core::fmt::Debug for Display<SPI, DC, RST, DELAY> {
    fn fmt(&self, formatter: &mut core::fmt::Formatter<'_>) -> core::fmt::Result {
        formatter
            .debug_struct("Display")
            .field("orientation", &self.orientation)
            .finish_non_exhaustive()
    }
}

impl<SPI, DC, RST, DELAY> Display<SPI, DC, RST, DELAY>
where
    SPI: ClockedSpi,
    DC: OutputPin,
    RST: OutputPin,
    DELAY: DelayNs,
{
    /// Creates the display around its SPI device, data/command line and
    /// active-low reset line.
    pub fn new(spi: SPI, data_command: DC, reset: RST, delay: DELAY) -> Self {
        Self {
            controller: Controller::new(spi, data_command, reset, delay),
            frame: Frame::new(),
            orientation: Orientation::default(),
        }
    }

    /// Sends rows of the picture in memory. After a failure the panel's
    /// contents are unknown.
    fn send(&mut self, rows: Range<usize>) -> Result<(), DisplayError> {
        let sent = u16::try_from(rows.start)
            .map_err(|cause| DisplayError::Settings(cause.to_string()))
            .and_then(|first| self.controller.write_rows(first, self.frame.pixels(rows)));
        if sent.is_err() {
            self.frame.forget_shown();
        }
        sent
    }
}

impl<SPI, DC, RST, DELAY> Panel for Display<SPI, DC, RST, DELAY>
where
    SPI: ClockedSpi,
    DC: OutputPin,
    RST: OutputPin,
    DELAY: DelayNs,
{
    fn initialize(&mut self) -> Result<(), DisplayError> {
        self.frame.forget_shown();
        self.controller.start(self.orientation)
    }

    fn set_orientation(&mut self, orientation: Orientation) -> Result<(), DisplayError> {
        if self.orientation == orientation {
            return Ok(());
        }
        self.orientation = orientation;
        self.frame.forget_shown();
        self.controller.turn(orientation)
    }

    fn flush(&mut self) -> Result<(), DisplayError> {
        for rows in self.frame.stale_rows() {
            self.send(rows)?;
        }
        self.frame.mark_shown();
        Ok(())
    }

    fn is_healthy(&mut self) -> Result<bool, DisplayError> {
        self.controller.is_running(self.orientation)
    }

    fn refresh(&mut self) -> Result<(), DisplayError> {
        let rows = self.frame.next_refresh();
        self.send(rows)
    }
}

impl<SPI, DC, RST, DELAY> OriginDimensions for Display<SPI, DC, RST, DELAY> {
    fn size(&self) -> Size {
        self.frame.size()
    }
}

impl<SPI, DC, RST, DELAY> DrawTarget for Display<SPI, DC, RST, DELAY> {
    type Color = Rgb565;
    type Error = Infallible;

    fn draw_iter<I>(&mut self, pixels: I) -> Result<(), Self::Error>
    where
        I: IntoIterator<Item = Pixel<Self::Color>>,
    {
        self.frame.draw_iter(pixels)
    }

    fn clear(&mut self, colour: Self::Color) -> Result<(), Self::Error> {
        self.frame.clear(colour)
    }
}
