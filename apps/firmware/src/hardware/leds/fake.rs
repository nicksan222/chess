//! A scripted LED chain for tests: one shared state behind all four wires.

use std::sync::{Arc, Mutex, MutexGuard};

use embedded_hal::{
    delay::DelayNs,
    digital::{self, InputPin, OutputPin},
    spi::{self, Operation, SpiDevice},
};

use super::{LedError, chain::LedChain};

#[derive(Clone, Debug, Eq, PartialEq)]
pub(super) enum Step {
    Enable(bool),
    Sent(Vec<u8>),
    WaitMs(u32),
}

#[derive(Default)]
pub(super) struct State {
    pub(super) steps: Vec<Step>,
    pub(super) absent: bool,
    pub(super) faulty: bool,
    pub(super) bus_down: bool,
}

/// The production driver on fake wires.
pub(super) type Opened = LedChain<FakeChain, FakeChain, FakeChain, FakeChain>;

#[derive(Clone, Default)]
pub(super) struct FakeChain(Arc<Mutex<State>>);

impl FakeChain {
    pub(super) fn state(&self) -> MutexGuard<'_, State> {
        self.0.lock().unwrap()
    }

    pub(super) fn open(&self) -> Result<Opened, LedError> {
        if self.state().absent {
            return Err(LedError::Bus("no such device".to_owned()));
        }
        Ok(LedChain::new(
            self.clone(),
            self.clone(),
            self.clone(),
            self.clone(),
        ))
    }

    pub(super) fn take_steps(&self) -> Vec<Step> {
        std::mem::take(&mut self.state().steps)
    }
}

#[derive(Debug)]
pub(super) struct Down;

impl spi::Error for Down {
    fn kind(&self) -> spi::ErrorKind {
        spi::ErrorKind::Other
    }
}

impl digital::Error for Down {
    fn kind(&self) -> digital::ErrorKind {
        digital::ErrorKind::Other
    }
}

impl spi::ErrorType for FakeChain {
    type Error = Down;
}

impl SpiDevice for FakeChain {
    fn transaction(&mut self, operations: &mut [Operation<'_, u8>]) -> Result<(), Down> {
        let mut state = self.state();
        if state.bus_down {
            return Err(Down);
        }
        match operations {
            [Operation::Write(bytes)] => state.steps.push(Step::Sent(bytes.to_vec())),
            other => panic!("unexpected transaction {other:?}"),
        }
        Ok(())
    }
}

impl digital::ErrorType for FakeChain {
    type Error = Down;
}

impl OutputPin for FakeChain {
    fn set_low(&mut self) -> Result<(), Down> {
        self.state().steps.push(Step::Enable(false));
        Ok(())
    }

    fn set_high(&mut self) -> Result<(), Down> {
        self.state().steps.push(Step::Enable(true));
        Ok(())
    }
}

impl InputPin for FakeChain {
    fn is_high(&mut self) -> Result<bool, Down> {
        Ok(!self.state().faulty)
    }

    fn is_low(&mut self) -> Result<bool, Down> {
        Ok(self.state().faulty)
    }
}

impl DelayNs for FakeChain {
    fn delay_ns(&mut self, ns: u32) {
        self.state().steps.push(Step::WaitMs(ns / 1_000_000));
    }

    fn delay_ms(&mut self, ms: u32) {
        self.state().steps.push(Step::WaitMs(ms));
    }
}
