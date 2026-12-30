//! A fake ST7796 panel that decodes the wire like the real one: it keeps the
//! registers and picture memory the driver wrote, and answers status reads.

use std::sync::{Arc, Mutex, MutexGuard};

use embedded_graphics::{pixelcolor::Rgb565, prelude::*};
use embedded_graphics_simulator::SimulatorDisplay;
use embedded_hal::{
    delay::DelayNs,
    digital::{self, OutputPin},
    spi::{self, Operation, SpiDevice},
};
use firmware::hardware::{
    display::{Display, HEIGHT, WIDTH},
    orientation::Orientation,
    spi::ClockedSpi,
};

/// Fastest write and read clocks of the ST7796S data sheet: 66 and 150 ns.
const FASTEST_WRITE_HERTZ: u32 = 15_151_515;
const FASTEST_READ_HERTZ: u32 = 6_666_666;
/// What the panel's memory holds after a reset, unlike any drawn colour.
const NOISE: u16 = 0x5A5A;

/// Bits of the power mode the panel reports.
const NORMAL_MODE: u8 = 0x08;
const DISPLAY_ON: u8 = 0x04;
const AWAKE: u8 = 0x90;

const MIRROR_ROWS: u8 = 0x80;
const MIRROR_COLUMNS: u8 = 0x40;

/// The board's display driver wired to a [`FakePanel`].
pub(crate) type FakeDisplay = Display<Spi, DataCommand, Reset, Clock>;

#[derive(Clone, Debug, Eq, PartialEq)]
pub(crate) enum Step {
    /// The reset line was pulsed low for this long.
    Reset {
        low_ns: u64,
    },
    Wait {
        ns: u64,
    },
    Command {
        code: u8,
        parameters: Vec<u8>,
    },
    /// Pixel bytes, joined across messages.
    Pixels {
        bytes: usize,
    },
    StatusRead {
        code: u8,
    },
}

pub(crate) struct State {
    steps: Vec<Step>,
    memory: Vec<u16>,
    columns: (u16, u16),
    rows: (u16, u16),
    written: usize,
    half_pixel: Option<u8>,
    pub(crate) address_mode: u8,
    pub(crate) pixel_format: u8,
    inverted: bool,
    power_mode: u8,
    data: bool,
    held_in_reset: Option<u64>,
    now_ns: u64,
    hertz: u32,
    /// Messages still accepted before the bus fails, if it is dying.
    accepts: Option<usize>,
    /// The same for changes of the clock.
    accepts_clocks: Option<usize>,
    /// Status bytes given instead of the real ones, such as a floating MISO.
    stuck_status: Option<u8>,
}

impl State {
    pub(crate) const fn hertz(&self) -> u32 {
        self.hertz
    }

    fn power_on(&mut self) {
        self.memory.fill(NOISE);
        self.address_mode = 0x00;
        self.pixel_format = 0x06;
        self.inverted = false;
        self.power_mode = NORMAL_MODE;
    }

    fn command(&mut self, code: u8) {
        assert!(self.half_pixel.is_none(), "a pixel was cut in half");
        self.steps.push(Step::Command {
            code,
            parameters: Vec::new(),
        });
        match code {
            0x11 => self.power_mode |= AWAKE,
            0x20 => self.inverted = false,
            0x21 => self.inverted = true,
            0x28 => self.power_mode &= !DISPLAY_ON,
            0x29 => self.power_mode |= DISPLAY_ON,
            0x2C => self.written = 0,
            _ => {}
        }
    }

    fn data(&mut self, bytes: &[u8]) {
        let code = match self.steps.last_mut() {
            Some(Step::Command {
                code: 0x2C,
                parameters,
            }) => {
                assert!(parameters.is_empty());
                self.steps.push(Step::Pixels { bytes: 0 });
                None
            }
            Some(Step::Command { code, parameters }) => {
                parameters.extend_from_slice(bytes);
                Some((*code, parameters.clone()))
            }
            _ => None,
        };
        match code {
            Some((code, parameters)) => self.apply(code, &parameters),
            None => self.pixels(bytes),
        }
    }

    fn apply(&mut self, code: u8, parameters: &[u8]) {
        match (code, parameters) {
            (0x2A, &[a, b, c, d]) => self.columns = (pair(a, b), pair(c, d)),
            (0x2B, &[a, b, c, d]) => self.rows = (pair(a, b), pair(c, d)),
            (0x36, &[mode]) => self.address_mode = mode,
            (0x3A, &[format]) => self.pixel_format = format,
            _ => {}
        }
    }

    fn pixels(&mut self, bytes: &[u8]) {
        let Some(Step::Pixels { bytes: total }) = self.steps.last_mut() else {
            panic!("data without a command before it");
        };
        *total += bytes.len();
        for &byte in bytes {
            match self.half_pixel.take() {
                None => self.half_pixel = Some(byte),
                Some(high) => self.store(pair(high, byte)),
            }
        }
    }

    fn store(&mut self, pixel: u16) {
        let width = usize::from(self.columns.1 - self.columns.0) + 1;
        let column = usize::from(self.columns.0) + self.written % width;
        let row = usize::from(self.rows.0) + self.written / width;
        assert!(row <= usize::from(self.rows.1), "pixels beyond the window");
        self.written += 1;
        let (width, height) = (usize::from(WIDTH), usize::from(HEIGHT));
        let column = if self.address_mode & MIRROR_COLUMNS == 0 {
            column
        } else {
            width - 1 - column
        };
        let row = if self.address_mode & MIRROR_ROWS == 0 {
            row
        } else {
            height - 1 - row
        };
        self.memory[row * width + column] = pixel;
    }

    fn status(&mut self, code: u8) -> u8 {
        self.steps.push(Step::StatusRead { code });
        let real = match code {
            0x0A => self.power_mode,
            0x0B => self.address_mode,
            0x0C => self.pixel_format,
            _ => panic!("no answer for status {code:#04x}"),
        };
        self.stuck_status.unwrap_or(real)
    }
}

/// Takes one off what is still accepted; `None` accepts everything.
fn accept(left: &mut Option<usize>) -> Result<(), Broken> {
    match left {
        Some(0) => Err(Broken),
        Some(left) => {
            *left -= 1;
            Ok(())
        }
        None => Ok(()),
    }
}

fn pair(high: u8, low: u8) -> u16 {
    u16::from_be_bytes([high, low])
}

/// The panel's side of the wires. Clones share one panel.
#[derive(Clone)]
pub(crate) struct FakePanel(Arc<Mutex<State>>);

impl FakePanel {
    pub(crate) fn new() -> Self {
        let mut state = State {
            steps: Vec::new(),
            memory: vec![NOISE; usize::from(WIDTH) * usize::from(HEIGHT)],
            columns: (0, WIDTH - 1),
            rows: (0, HEIGHT - 1),
            written: 0,
            half_pixel: None,
            address_mode: 0,
            pixel_format: 0,
            inverted: false,
            power_mode: 0,
            data: false,
            held_in_reset: None,
            now_ns: 0,
            hertz: FASTEST_WRITE_HERTZ,
            accepts: None,
            accepts_clocks: None,
            stuck_status: None,
        };
        state.power_on();
        Self(Arc::new(Mutex::new(state)))
    }

    pub(crate) fn state(&self) -> MutexGuard<'_, State> {
        self.0.lock().unwrap()
    }

    pub(crate) fn display(&self) -> FakeDisplay {
        Display::new(
            Spi(self.clone()),
            DataCommand(self.clone()),
            Reset(self.clone()),
            Clock(self.clone()),
        )
    }

    /// Everything that crossed the wires since the last call.
    pub(crate) fn take_steps(&self) -> Vec<Step> {
        std::mem::take(&mut self.state().steps)
    }

    /// The first and last picture row of every window written since the last
    /// call, checking that each window was filled exactly.
    pub(crate) fn take_windows(&self) -> Vec<(u16, u16)> {
        let steps = self.take_steps();
        let mut windows = Vec::new();
        for step in &steps {
            match step {
                Step::Command {
                    code: 0x2B,
                    parameters,
                } => {
                    let bounds = (
                        pair(parameters[0], parameters[1]),
                        pair(parameters[2], parameters[3]),
                    );
                    windows.push(bounds);
                }
                Step::Pixels { bytes } => {
                    let (first, last) = windows.last().unwrap();
                    let rows = usize::from(last - first) + 1;
                    assert_eq!(*bytes, rows * usize::from(WIDTH) * 2);
                }
                _ => {}
            }
        }
        windows
    }

    /// The picture as the player it faces sees it. This glass shows the first
    /// column of the memory at its right-hand edge.
    pub(crate) fn picture(&self, orientation: Orientation) -> SimulatorDisplay<Rgb565> {
        let state = self.state();
        assert!(state.inverted, "this glass shows a negative by default");
        let mut picture = SimulatorDisplay::new(Size::new(WIDTH.into(), HEIGHT.into()));
        let (width, last) = (usize::from(WIDTH), state.memory.len() - 1);
        let pixels = picture
            .bounding_box()
            .points()
            .enumerate()
            .map(|(index, point)| {
                let index = match orientation {
                    Orientation::FacingWhite => index,
                    Orientation::FacingBlack => last - index,
                };
                let mirrored = index - index % width + (width - 1 - index % width);
                let raw = embedded_graphics::pixelcolor::raw::RawU16::new(state.memory[mirrored]);
                Pixel(point, Rgb565::from(raw))
            })
            .collect::<Vec<_>>();
        picture.draw_iter(pixels).unwrap();
        picture
    }

    /// Lets the bus carry `messages` more messages, then fails it.
    pub(crate) fn fail_after(&self, messages: usize) {
        self.state().accepts = Some(messages);
    }

    /// Lets the clock change `changes` more times, then keeps it as it is.
    pub(crate) fn fail_clock_after(&self, changes: usize) {
        self.state().accepts_clocks = Some(changes);
    }

    pub(crate) fn repair(&self) {
        let mut state = self.state();
        state.accepts = None;
        state.accepts_clocks = None;
    }

    /// Resets the panel behind the driver's back, as a brown-out would.
    pub(crate) fn brown_out(&self) {
        self.state().power_on();
    }

    /// Spoils the picture and leaves the settings alone, as a disturbed transfer
    /// would.
    pub(crate) fn spoil_picture(&self) {
        self.state().memory.fill(NOISE);
    }

    /// Answers every status read with `value`, or with the truth for `None`.
    pub(crate) fn stick_status(&self, value: Option<u8>) {
        self.state().stuck_status = value;
    }
}

#[derive(Debug)]
pub(crate) struct Broken;

impl spi::Error for Broken {
    fn kind(&self) -> spi::ErrorKind {
        spi::ErrorKind::Other
    }
}

impl digital::Error for Broken {
    fn kind(&self) -> digital::ErrorKind {
        digital::ErrorKind::Other
    }
}

pub(crate) struct Spi(FakePanel);

impl spi::ErrorType for Spi {
    type Error = Broken;
}

impl SpiDevice for Spi {
    fn transaction(&mut self, operations: &mut [Operation<'_, u8>]) -> Result<(), Broken> {
        let mut state = self.0.state();
        accept(&mut state.accepts)?;
        match operations {
            [Operation::Write(bytes)] => {
                assert!(state.hertz <= FASTEST_WRITE_HERTZ, "written too fast");
                assert!(bytes.len() <= 4096, "longer than one spidev message");
                if state.data {
                    state.data(bytes);
                } else {
                    for &code in *bytes {
                        state.command(code);
                    }
                }
            }
            [Operation::Write([code]), Operation::Read(answer)] => {
                assert!(state.hertz <= FASTEST_READ_HERTZ, "read too fast");
                assert!(!state.data, "a status read starts with a command");
                let status = state.status(*code);
                answer.fill(status);
            }
            other => panic!("unexpected transaction {other:?}"),
        }
        Ok(())
    }
}

impl ClockedSpi for Spi {
    fn set_clock(&mut self, hertz: u32) -> Result<(), Broken> {
        let mut state = self.0.state();
        accept(&mut state.accepts_clocks)?;
        state.hertz = hertz;
        Ok(())
    }
}

pub(crate) struct DataCommand(FakePanel);

impl digital::ErrorType for DataCommand {
    type Error = Broken;
}

impl OutputPin for DataCommand {
    fn set_low(&mut self) -> Result<(), Broken> {
        self.0.state().data = false;
        Ok(())
    }

    fn set_high(&mut self) -> Result<(), Broken> {
        self.0.state().data = true;
        Ok(())
    }
}

pub(crate) struct Reset(FakePanel);

impl digital::ErrorType for Reset {
    type Error = Broken;
}

impl OutputPin for Reset {
    fn set_low(&mut self) -> Result<(), Broken> {
        let mut state = self.0.state();
        state.held_in_reset = Some(state.now_ns);
        Ok(())
    }

    fn set_high(&mut self) -> Result<(), Broken> {
        let mut state = self.0.state();
        if let Some(since) = state.held_in_reset.take() {
            let low_ns = state.now_ns - since;
            // A pulse cut short by a failed start may leave half a pixel behind.
            state.half_pixel = None;
            state.power_on();
            state.steps.push(Step::Reset { low_ns });
        }
        Ok(())
    }
}

/// Time as the driver spends it; nothing really sleeps.
pub(crate) struct Clock(FakePanel);

impl DelayNs for Clock {
    fn delay_ns(&mut self, ns: u32) {
        let ns = u64::from(ns);
        let mut state = self.0.state();
        state.now_ns += ns;
        if state.held_in_reset.is_some() {
            return;
        }
        if let Some(Step::Wait { ns: waited }) = state.steps.last_mut() {
            *waited += ns;
        } else {
            state.steps.push(Step::Wait { ns });
        }
    }
}
