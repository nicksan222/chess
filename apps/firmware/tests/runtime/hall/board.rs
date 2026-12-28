//! The eight expanders as one scripted board, shared with the test so it can
//! move pieces while the production poller owns the bus.

use std::sync::{Arc, Mutex};

use chess::Square;

use embedded_hal::i2c::{ErrorKind, ErrorType, I2c, NoAcknowledgeSource, Operation};
use firmware::hardware::hall::{FIRST_ADDRESS, HallBank};

struct Expanders {
    /// The levels of each input port.
    inputs: [u8; HallBank::COUNT],
    answering: [bool; HallBank::COUNT],
}

#[derive(Clone)]
pub(super) struct Board(Arc<Mutex<Expanders>>);

impl Board {
    pub(super) fn empty() -> Self {
        Self(Arc::new(Mutex::new(Expanders {
            inputs: [0xFF; HallBank::COUNT],
            answering: [true; HallBank::COUNT],
        })))
    }

    /// Lets the expander of this bank answer, or stop answering.
    pub(super) fn set_answering(&self, bank: usize, answering: bool) {
        self.0.lock().unwrap().answering[bank] = answering;
    }

    pub(super) fn place(&self, name: &str) {
        self.update(name, |input, bit| input & !bit);
    }

    pub(super) fn remove(&self, name: &str) {
        self.update(name, |input, bit| input | bit);
    }

    /// Applies `change` to the input port and channel bit that read `name`.
    fn update(&self, name: &str, change: impl Fn(u8, u8) -> u8) {
        let square = square(name);
        let mut expanders = self.0.lock().unwrap();
        for (bank, input) in HallBank::all().into_iter().zip(&mut expanders.inputs) {
            if let Some(channel) = bank.squares().iter().position(|&s| s == square) {
                *input = change(*input, 1 << channel);
            }
        }
    }
}

impl ErrorType for Board {
    type Error = ErrorKind;
}

/// Answers every register read with what configuration expects, and the input
/// port with the current levels.
impl I2c for Board {
    fn transaction(
        &mut self,
        address: u8,
        operations: &mut [Operation<'_>],
    ) -> Result<(), Self::Error> {
        let expanders = self.0.lock().unwrap();
        let bank = usize::from(address - FIRST_ADDRESS);
        if !expanders.answering[bank] {
            return Err(ErrorKind::NoAcknowledge(NoAcknowledgeSource::Address));
        }
        let mut register = 0;
        for operation in operations {
            match operation {
                Operation::Write(bytes) => register = bytes[0],
                Operation::Read(bytes) => {
                    bytes[0] = match register {
                        0x00 => expanders.inputs[bank],
                        0x02 => 0x00,
                        _ => 0xFF,
                    }
                }
            }
        }
        Ok(())
    }
}

pub(super) fn square(name: &str) -> Square {
    name.parse().unwrap()
}
