//! The FT6336U touch controller on the screen module.

use embedded_graphics::geometry::Point;
use embedded_hal::{
    delay::DelayNs,
    digital::{InputPin, OutputPin},
    i2c::I2c,
};

use super::{Touch, TouchError, TouchReader};
use crate::hardware::display::{HEIGHT, WIDTH};

const ADDRESS: u8 = 0x38;

/// The number of fingers, followed by the first finger's position.
const TOUCH_STATUS: u8 = 0x02;
const CHIP: u8 = 0xA3;
const CHIP_FT6336U: u8 = 0x64;
/// How the interrupt line behaves. After a reset it only pulses, once for every
/// new reading; in polling mode it stays low for as long as the screen is touched.
const INTERRUPT_MODE: u8 = 0xA4;
const INTERRUPT_MODE_POLLING: u8 = 0x00;

const LOW_NIBBLE: u8 = 0x0F;
/// The controller follows at most two fingers.
const MOST_FINGERS: u8 = 2;
/// The two highest position bits say what the finger did; this is "lifted".
const EVENT_MASK: u8 = 0xC0;
const EVENT_LIFTED: u8 = 0x40;

// Reset timing of the controller's data sheet.
const RESET_LOW_MS: u32 = 5;
const RESET_TO_READY_MS: u32 = 300;

/// The controller behind its own I2C bus, interrupt line and reset line.
pub struct Ft6336<I2C, INT, RST, DELAY> {
    i2c: I2C,
    interrupt: INT,
    reset: RST,
    delay: DELAY,
}

impl<I2C, INT, RST, DELAY> core::fmt::Debug for Ft6336<I2C, INT, RST, DELAY> {
    fn fmt(&self, formatter: &mut core::fmt::Formatter<'_>) -> core::fmt::Result {
        formatter.debug_struct("Ft6336").finish_non_exhaustive()
    }
}

impl<I2C, INT, RST, DELAY> Ft6336<I2C, INT, RST, DELAY>
where
    I2C: I2c,
    INT: InputPin,
    RST: OutputPin,
    DELAY: DelayNs,
{
    /// Creates the driver without any I/O. `interrupt` is low while touched and
    /// `reset` is active low.
    pub const fn new(i2c: I2C, interrupt: INT, reset: RST, delay: DELAY) -> Self {
        Self {
            i2c,
            interrupt,
            reset,
            delay,
        }
    }

    fn expect(&mut self, register: u8, expected: u8) -> Result<(), TouchError> {
        let [found] = self.registers(register)?;
        if found == expected {
            Ok(())
        } else {
            Err(TouchError::Register {
                register,
                expected,
                found,
            })
        }
    }

    fn registers<const N: usize>(&mut self, first: u8) -> Result<[u8; N], TouchError> {
        let mut values = [0; N];
        self.i2c
            .write_read(ADDRESS, &[first], &mut values)
            .map_err(TouchError::bus)?;
        Ok(values)
    }
}

impl<I2C, INT, RST, DELAY> TouchReader for Ft6336<I2C, INT, RST, DELAY>
where
    I2C: I2c,
    INT: InputPin,
    RST: OutputPin,
    DELAY: DelayNs,
{
    fn restart(&mut self) -> Result<(), TouchError> {
        self.reset.set_low().map_err(TouchError::line)?;
        self.delay.delay_ms(RESET_LOW_MS);
        self.reset.set_high().map_err(TouchError::line)?;
        self.delay.delay_ms(RESET_TO_READY_MS);
        self.expect(CHIP, CHIP_FT6336U)?;
        self.i2c
            .write(ADDRESS, &[INTERRUPT_MODE, INTERRUPT_MODE_POLLING])
            .map_err(TouchError::bus)?;
        self.expect(INTERRUPT_MODE, INTERRUPT_MODE_POLLING)
    }

    fn read(&mut self) -> Result<Option<Touch>, TouchError> {
        // The line saves a slow bus transfer whenever nobody touches the screen.
        if self.interrupt.is_high().map_err(TouchError::line)? {
            return Ok(None);
        }
        let [status, x_high, x_low, y_high, y_low] = self.registers(TOUCH_STATUS)?;
        match status & LOW_NIBBLE {
            0 => Ok(None),
            1 if x_high & EVENT_MASK == EVENT_LIFTED => Ok(None),
            1 => Ok(Some(finger([x_high, x_low], [y_high, y_low]))),
            MOST_FINGERS => Ok(Some(Touch::Unclear)),
            count => Err(TouchError::FingerCount(count)),
        }
    }

    fn check(&mut self) -> Result<(), TouchError> {
        self.expect(CHIP, CHIP_FT6336U)?;
        // A controller that reset itself is back in its power-on mode.
        self.expect(INTERRUPT_MODE, INTERRUPT_MODE_POLLING)
    }
}

/// The controller counts columns from the right-hand edge of the picture.
fn finger(x: [u8; 2], y: [u8; 2]) -> Touch {
    let [x, y] = [x, y].map(|[high, low]| u16::from_be_bytes([high & LOW_NIBBLE, low]));
    if x >= WIDTH || y >= HEIGHT {
        return Touch::Unclear;
    }
    Touch::Finger(Point::new(i32::from(WIDTH - 1 - x), i32::from(y)))
}

#[cfg(test)]
mod tests {
    use std::{cell::RefCell, rc::Rc};

    use embedded_hal::{
        digital,
        i2c::{self, Operation},
    };

    use super::*;

    #[derive(Debug, Eq, PartialEq)]
    enum Step {
        Reset(bool),
        WaitMs(u32),
        Write(Vec<u8>),
        Read(u8, usize),
    }

    /// The controller's registers and lines, shared by every fake wire.
    #[derive(Clone)]
    struct Chip(Rc<RefCell<ChipState>>);

    struct ChipState {
        registers: [u8; 256],
        steps: Vec<Step>,
        answers: bool,
    }

    #[derive(Debug)]
    struct NoAnswer;

    impl i2c::Error for NoAnswer {
        fn kind(&self) -> i2c::ErrorKind {
            i2c::ErrorKind::Other
        }
    }

    impl digital::Error for NoAnswer {
        fn kind(&self) -> digital::ErrorKind {
            digital::ErrorKind::Other
        }
    }

    impl Chip {
        fn new() -> Self {
            let mut registers = [0; 256];
            registers[usize::from(CHIP)] = 0x64;
            registers[usize::from(INTERRUPT_MODE)] = 0x01;
            Self(Rc::new(RefCell::new(ChipState {
                registers,
                steps: Vec::new(),
                answers: true,
            })))
        }

        fn driver(&self) -> Ft6336<Self, Self, Self, Self> {
            Ft6336::new(self.clone(), self.clone(), self.clone(), self.clone())
        }

        fn set(&self, first: u8, values: &[u8]) {
            let first = usize::from(first);
            self.0.borrow_mut().registers[first..first + values.len()].copy_from_slice(values);
        }

        fn take_steps(&self) -> Vec<Step> {
            std::mem::take(&mut self.0.borrow_mut().steps)
        }
    }

    impl i2c::ErrorType for Chip {
        type Error = NoAnswer;
    }

    impl I2c for Chip {
        fn transaction(
            &mut self,
            address: u8,
            operations: &mut [Operation<'_>],
        ) -> Result<(), NoAnswer> {
            let mut chip = self.0.borrow_mut();
            if address != 0x38 || !chip.answers {
                return Err(NoAnswer);
            }
            match operations {
                [Operation::Write([register, value])] => {
                    chip.steps.push(Step::Write(vec![*register, *value]));
                    chip.registers[usize::from(*register)] = *value;
                }
                [Operation::Write([register]), Operation::Read(answer)] => {
                    chip.steps.push(Step::Read(*register, answer.len()));
                    let first = usize::from(*register);
                    answer.copy_from_slice(&chip.registers[first..first + answer.len()]);
                }
                other => panic!("unexpected transfer {other:?}"),
            }
            Ok(())
        }
    }

    impl digital::ErrorType for Chip {
        type Error = NoAnswer;
    }

    /// The interrupt line: low while the status register counts a finger.
    impl InputPin for Chip {
        fn is_high(&mut self) -> Result<bool, NoAnswer> {
            Ok(self.0.borrow().registers[usize::from(TOUCH_STATUS)] == 0)
        }

        fn is_low(&mut self) -> Result<bool, NoAnswer> {
            self.is_high().map(|high| !high)
        }
    }

    impl OutputPin for Chip {
        fn set_low(&mut self) -> Result<(), NoAnswer> {
            self.0.borrow_mut().steps.push(Step::Reset(false));
            Ok(())
        }

        fn set_high(&mut self) -> Result<(), NoAnswer> {
            self.0.borrow_mut().steps.push(Step::Reset(true));
            Ok(())
        }
    }

    impl DelayNs for Chip {
        fn delay_ns(&mut self, ns: u32) {
            self.0.borrow_mut().steps.push(Step::WaitMs(ns / 1_000_000));
        }

        fn delay_ms(&mut self, ms: u32) {
            self.0.borrow_mut().steps.push(Step::WaitMs(ms));
        }
    }

    #[test]
    fn a_restart_resets_identifies_and_configures_the_controller() {
        let chip = Chip::new();
        chip.driver().restart().unwrap();
        assert_eq!(
            chip.take_steps(),
            [
                Step::Reset(false),
                Step::WaitMs(5),
                Step::Reset(true),
                Step::WaitMs(300),
                Step::Read(0xA3, 1),
                Step::Write(vec![0xA4, 0x00]),
                Step::Read(0xA4, 1),
            ]
        );
    }

    #[test]
    fn another_chip_or_a_silent_bus_fails_the_restart() {
        let chip = Chip::new();
        chip.set(CHIP, &[0x11]);
        let error = chip.driver().restart().unwrap_err();
        assert_eq!(
            error.to_string(),
            "touch register 0xa3 reads 0x11, expected 0x64"
        );

        chip.0.borrow_mut().answers = false;
        assert_eq!(
            chip.driver().restart(),
            Err(TouchError::Bus("NoAnswer".to_owned()))
        );
    }

    #[test]
    fn nothing_is_read_from_the_bus_while_the_screen_is_untouched() {
        let chip = Chip::new();
        assert_eq!(chip.driver().read(), Ok(None));
        assert_eq!(chip.take_steps(), []);
    }

    #[test]
    fn one_finger_is_reported_where_the_picture_shows_it() {
        let chip = Chip::new();
        let mut driver = chip.driver();
        for (registers, expected) in [
            // Pressed at column 0x013F of the controller, the picture's left edge.
            ([0x01, 0x01, 0x3F, 0x00, 0x00], Point::new(0, 0)),
            // In contact, with the event bits and the finger's number set.
            ([0x01, 0x80, 0x00, 0x11, 0xDF], Point::new(319, 479)),
            ([0x01, 0x80, 0x64, 0x00, 0xC8], Point::new(219, 200)),
        ] {
            chip.set(TOUCH_STATUS, &registers);
            assert_eq!(driver.read(), Ok(Some(Touch::Finger(expected))));
        }
        assert_eq!(chip.take_steps()[0], Step::Read(0x02, 5));
    }

    #[test]
    fn a_lifted_finger_is_no_touch() {
        let chip = Chip::new();
        chip.set(TOUCH_STATUS, &[0x01, 0x40, 0x64, 0x00, 0xC8]);
        assert_eq!(chip.driver().read(), Ok(None));
    }

    #[test]
    fn two_fingers_or_a_position_off_the_screen_are_unclear() {
        let chip = Chip::new();
        let mut driver = chip.driver();
        for registers in [
            [0x02, 0x80, 0x64, 0x00, 0xC8],
            [0x01, 0x81, 0x40, 0x00, 0x00],
            [0x01, 0x80, 0x00, 0x01, 0xE0],
        ] {
            chip.set(TOUCH_STATUS, &registers);
            assert_eq!(driver.read(), Ok(Some(Touch::Unclear)), "{registers:02x?}");
        }
    }

    #[test]
    fn an_impossible_finger_count_is_an_error() {
        let chip = Chip::new();
        chip.set(TOUCH_STATUS, &[0xFF; 5]);
        assert_eq!(chip.driver().read(), Err(TouchError::FingerCount(15)));
    }

    #[test]
    fn a_data_line_stuck_low_fails_the_check() {
        let chip = Chip::new();
        let mut driver = chip.driver();
        driver.restart().unwrap();
        // Zero is also the interrupt mode the controller should be in.
        chip.set(CHIP, &[0x00]);
        assert_eq!(
            driver.check(),
            Err(TouchError::Register {
                register: 0xA3,
                expected: 0x64,
                found: 0x00
            })
        );
    }

    #[test]
    fn a_controller_that_reset_itself_fails_its_check() {
        let chip = Chip::new();
        let mut driver = chip.driver();
        driver.restart().unwrap();
        assert_eq!(driver.check(), Ok(()));
        chip.set(INTERRUPT_MODE, &[0x01]);
        assert_eq!(
            driver.check(),
            Err(TouchError::Register {
                register: 0xA4,
                expected: 0x00,
                found: 0x01
            })
        );
    }
}
