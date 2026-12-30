//! The ST7796 panel controller on its four-wire serial interface.
//!
//! The maker of the screen module calls it ST7796S in the manual and ST7796U in
//! the drawing. No data sheet of the ST7796U is public (searched 2026-12-30), so
//! all limits here are those of the ST7796S (V1.0).
//!
//! `mipidsi` supplies the power-up sequence and the standard commands. This
//! module supplies the settings of the glass and the wire: a byte is a command
//! while D/C is low and a parameter or pixel while it is high.

use embedded_graphics::pixelcolor::{Rgb565, raw::ToBytes};
use embedded_hal::{
    delay::DelayNs,
    digital::OutputPin,
    spi::{Operation, SpiDevice},
};
use mipidsi::{
    Builder, InitError,
    dcs::{InterfaceExt, SetAddressMode, SetColumnAddress, SetPageAddress, WriteMemoryStart},
    interface::{Interface, InterfaceKind},
    models::ST7796,
    options::{
        ColorInversion, ColorOrder, HorizontalRefreshOrder, Orientation as Rotated, RefreshOrder,
        Rotation, VerticalRefreshOrder,
    },
};

use super::{DisplayError, HEIGHT, WIDTH};
use crate::hardware::{orientation::Orientation, spi::ClockedSpi};

/// The clock for commands and pixels. The controller's shortest write cycle is
/// 66 ns, which is 15.15 MHz. The ribbon, its resistors and the buffer on the
/// module take a share of it, because they shorten the pulses of the clock.
pub const WRITE_HERTZ: u32 = 9_000_000;
/// The clock for reading status back. The shortest read cycle is 150 ns, which
/// is 6.67 MHz. The answer comes back through a kilohm, which limits what a
/// wrongly plugged ribbon sends into the Pi, and makes slow edges.
const READ_HERTZ: u32 = 2_000_000;

/// The kernel's `spidev` accepts 4096 bytes in one message by default.
const MESSAGE_BYTES: usize = 4096;

// The module's own colour wiring, as its maker's example program sets it: 0x48
// for the address mode, which also holds the mirroring below, and 0x21.
const COLOUR_ORDER: ColorOrder = ColorOrder::Bgr;
const COLOUR_INVERSION: ColorInversion = ColorInversion::Inverted;

/// What the same program sets for this glass: commands with their parameters.
/// Without them the controller keeps defaults that know nothing of the glass.
const GLASS_SETTINGS: [(u8, &[u8]); 13] = [
    // Opens the second set of commands, in two parts.
    (0xF0, &[0xC3]),
    (0xF0, &[0x96]),
    // The polarity changes after every second dot, against flicker.
    (0xB4, &[0x02]),
    // How 16 bits of colour are stretched to 18.
    (0xB7, &[0xC6]),
    // The voltages of the glass, how strongly it is driven, and its common voltage.
    (0xC0, &[0xC0, 0x00]),
    (0xC1, &[0x13]),
    (0xC2, &[0xA7]),
    (0xC5, &[0x21]),
    // When the drivers of the rows and columns switch.
    (0xE8, &[0x40, 0x8A, 0x1B, 0x1B, 0x23, 0x0A, 0xAC, 0x33]),
    // The curves from colour value to brightness, for each polarity.
    (
        0xE0,
        &[
            0xD2, 0x05, 0x08, 0x06, 0x05, 0x02, 0x2A, 0x44, 0x46, 0x39, 0x15, 0x15, 0x2D, 0x32,
        ],
    ),
    (
        0xE1,
        &[
            0x96, 0x08, 0x0C, 0x09, 0x09, 0x25, 0x2E, 0x43, 0x42, 0x35, 0x11, 0x11, 0x28, 0x2E,
        ],
    ),
    // Closes it again.
    (0xF0, &[0x3C]),
    (0xF0, &[0x69]),
];

/// "Read display power mode": booster on, awake, normal mode, display on.
const POWER_MODE: u8 = 0x0A;
const POWER_MODE_RUNNING: u8 = 0x9C;
/// "Read display MADCTL": the value last written with `SetAddressMode`.
const ADDRESS_MODE: u8 = 0x0B;
/// "Read display pixel format": the low bits are the format of written pixels.
const PIXEL_FORMAT: u8 = 0x0C;
const PIXEL_FORMAT_MASK: u8 = 0b111;
const PIXEL_FORMAT_16_BIT: u8 = 0b101;

/// The controller behind its SPI device, D/C line and reset line.
pub(super) struct Controller<SPI, DC, RST, DELAY> {
    wire: Wire<SPI, DC>,
    reset: RST,
    delay: DELAY,
}

impl<SPI, DC, RST, DELAY> Controller<SPI, DC, RST, DELAY>
where
    SPI: ClockedSpi,
    DC: OutputPin,
    RST: OutputPin,
    DELAY: DelayNs,
{
    pub(super) const fn new(spi: SPI, data_command: DC, reset: RST, delay: DELAY) -> Self {
        Self {
            wire: Wire { spi, data_command },
            reset,
            delay,
        }
    }

    /// Resets the controller, runs its power-up sequence, which takes about
    /// 300 ms, and sets it up for its glass. Its memory holds noise afterwards.
    pub(super) fn start(&mut self, orientation: Orientation) -> Result<(), DisplayError> {
        // A status read that failed half-way may have left the slow clock on.
        self.wire.set_clock(WRITE_HERTZ)?;
        Builder::new(ST7796, &mut self.wire)
            .display_size(WIDTH, HEIGHT)
            .color_order(COLOUR_ORDER)
            .invert_colors(COLOUR_INVERSION)
            .orientation(rotated(orientation))
            .reset_pin(&mut self.reset)
            .init(&mut self.delay)
            .map(drop)
            .map_err(|error| match error {
                InitError::Interface(cause) => cause,
                InitError::ResetPin(cause) => DisplayError::line(cause),
                InitError::InvalidConfiguration(cause) => {
                    DisplayError::Settings(format!("{cause:?}"))
                }
            })?;
        for (command, parameters) in GLASS_SETTINGS {
            self.wire.send_command(command, parameters)?;
        }
        Ok(())
    }

    pub(super) fn turn(&mut self, orientation: Orientation) -> Result<(), DisplayError> {
        self.wire.write_command(address_mode(orientation))
    }

    /// Writes full rows starting at `first_row`; `pixels` ends with a full row.
    pub(super) fn write_rows(
        &mut self,
        first_row: u16,
        pixels: &[Rgb565],
    ) -> Result<(), DisplayError> {
        let rows = pixels.len() / usize::from(WIDTH);
        let Some(last_row) = u16::try_from(rows)
            .ok()
            .and_then(|rows| (first_row + rows).checked_sub(1))
        else {
            return Ok(());
        };
        self.wire
            .write_command(SetColumnAddress::new(0, WIDTH - 1))?;
        self.wire
            .write_command(SetPageAddress::new(first_row, last_row))?;
        self.wire.write_command(WriteMemoryStart)?;
        self.wire
            .send_pixels(pixels.iter().map(|pixel| pixel.to_be_bytes()))
    }

    /// Whether the controller still runs with the settings `start` gave it. A
    /// controller that was reset answers with its power-on values, and one that
    /// is not there answers all zeros or all ones.
    pub(super) fn is_running(&mut self, orientation: Orientation) -> Result<bool, DisplayError> {
        self.wire.set_clock(READ_HERTZ)?;
        let status = self.wire.read_status();
        self.wire.set_clock(WRITE_HERTZ)?;
        let [power, address, format] = status?;
        Ok(power == POWER_MODE_RUNNING
            && [address] == parameters(address_mode(orientation))
            && format & PIXEL_FORMAT_MASK == PIXEL_FORMAT_16_BIT)
    }
}

/// The glass counts its columns from the right, so the picture is mirrored.
const fn rotated(orientation: Orientation) -> Rotated {
    Rotated::new()
        .rotate(match orientation {
            Orientation::FacingWhite => Rotation::Deg0,
            Orientation::FacingBlack => Rotation::Deg180,
        })
        .flip_horizontal()
}

const fn address_mode(orientation: Orientation) -> SetAddressMode {
    let refresh = RefreshOrder::new(
        VerticalRefreshOrder::TopToBottom,
        HorizontalRefreshOrder::LeftToRight,
    );
    SetAddressMode::new(COLOUR_ORDER, rotated(orientation), refresh)
}

/// The parameter byte the controller reports back for `mode`.
fn parameters(mode: SetAddressMode) -> [u8; 1] {
    use mipidsi::dcs::DcsCommand;
    let mut bytes = [0];
    mode.fill_params_buf(&mut bytes);
    bytes
}

struct Wire<SPI, DC> {
    spi: SPI,
    data_command: DC,
}

impl<SPI: ClockedSpi, DC: OutputPin> Wire<SPI, DC> {
    fn set_clock(&mut self, hertz: u32) -> Result<(), DisplayError> {
        self.spi.set_clock(hertz).map_err(DisplayError::bus)
    }

    fn read_status(&mut self) -> Result<[u8; 3], DisplayError> {
        self.data_command.set_low().map_err(DisplayError::line)?;
        let mut status = [0; 3];
        for (command, value) in [POWER_MODE, ADDRESS_MODE, PIXEL_FORMAT]
            .into_iter()
            .zip(&mut status)
        {
            // One transaction, because the answer follows the command while the
            // chip stays selected. D/C only matters for bytes the chip receives,
            // so it can stay low.
            self.spi
                .transaction(&mut [
                    Operation::Write(&[command]),
                    Operation::Read(core::slice::from_mut(value)),
                ])
                .map_err(DisplayError::bus)?;
        }
        Ok(status)
    }
}

impl<SPI: SpiDevice, DC: OutputPin> Interface for Wire<SPI, DC> {
    type Word = u8;
    type Error = DisplayError;

    const KIND: InterfaceKind = InterfaceKind::Serial4Line;

    fn send_command(&mut self, command: u8, args: &[u8]) -> Result<(), Self::Error> {
        self.data_command.set_low().map_err(DisplayError::line)?;
        self.spi.write(&[command]).map_err(DisplayError::bus)?;
        self.data_command.set_high().map_err(DisplayError::line)?;
        if args.is_empty() {
            return Ok(());
        }
        self.spi.write(args).map_err(DisplayError::bus)
    }

    fn send_pixels<const N: usize>(
        &mut self,
        pixels: impl IntoIterator<Item = [Self::Word; N]>,
    ) -> Result<(), Self::Error> {
        let mut message = Vec::with_capacity(MESSAGE_BYTES);
        for pixel in pixels {
            if message.len() + N > MESSAGE_BYTES {
                self.spi.write(&message).map_err(DisplayError::bus)?;
                message.clear();
            }
            message.extend_from_slice(&pixel);
        }
        if message.is_empty() {
            return Ok(());
        }
        self.spi.write(&message).map_err(DisplayError::bus)
    }

    fn send_repeated_pixel<const N: usize>(
        &mut self,
        pixel: [Self::Word; N],
        count: u32,
    ) -> Result<(), Self::Error> {
        self.send_pixels((0..count).map(|_| pixel))
    }
}
