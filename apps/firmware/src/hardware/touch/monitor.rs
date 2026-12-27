//! Turns readings into touch changes and brings a failed controller back.

use tokio::time::Instant;

use super::{Touch, TouchError, TouchReader};
use crate::{
    hardware::{HardwareEvent, backoff::Backoff},
    tuning::RecoveryTuning,
};

/// What a touched screen reports while the controller cannot be read: nothing
/// that may count as a tap, or as the end of one.
const UNREADABLE: Option<Touch> = Some(Touch::Unclear);

/// Watches one controller. Each [`Self::poll`] blocks for as long as the reader
/// does, which is about 300 ms when it restarts the controller.
pub(super) struct Monitor<R, O> {
    open: O,
    reader: Option<R>,
    tuning: RecoveryTuning,
    backoff: Backoff,
    state: State,
    published: Option<Touch>,
}

enum State {
    /// Not answering, or not started yet.
    Down {
        retry_at: Instant,
    },
    Running {
        check_at: Instant,
    },
}

impl<R, O> Monitor<R, O>
where
    R: TouchReader,
    O: FnMut() -> Result<R, TouchError>,
{
    pub(super) const fn new(open: O, tuning: RecoveryTuning, now: Instant) -> Self {
        Self {
            open,
            reader: None,
            tuning,
            backoff: Backoff::new(tuning.retry_delay, tuning.longest_retry_delay),
            state: State::Down { retry_at: now },
            published: None,
        }
    }

    /// Reads the controller, or tries to bring it back when its time has come.
    /// Returns the touch as an event when it differs from the one returned last.
    pub(super) fn poll(&mut self, now: Instant) -> Option<HardwareEvent> {
        let touch = match self.state {
            State::Down { retry_at } if now < retry_at => return None,
            State::Down { .. } => self.restart(now),
            State::Running { check_at } => self.read(now, check_at),
        };
        let touch = touch.unwrap_or_else(|error| {
            self.fail(&error, now);
            UNREADABLE
        });
        if touch == self.published {
            return None;
        }
        self.published = touch;
        Some(HardwareEvent::Touch(touch))
    }

    fn restart(&mut self, now: Instant) -> Result<Option<Touch>, TouchError> {
        let reader = match &mut self.reader {
            Some(reader) => reader,
            missing => missing.insert((self.open)()?),
        };
        reader.restart()?;
        let touch = reader.read()?;
        logger::info!("touch controller ready");
        self.state = State::Running {
            check_at: now + self.tuning.check_interval,
        };
        Ok(touch)
    }

    fn read(&mut self, now: Instant, check_at: Instant) -> Result<Option<Touch>, TouchError> {
        let Some(reader) = &mut self.reader else {
            return Ok(None);
        };
        if now >= check_at {
            reader.check()?;
            // Only a controller that stayed up for a whole interval counts as
            // recovered, so one that keeps failing is retried less often.
            self.backoff.reset();
            self.state = State::Running {
                check_at: now + self.tuning.check_interval,
            };
        }
        reader.read()
    }

    fn fail(&mut self, error: &TouchError, now: Instant) {
        // One line for each outage; the retries after it would repeat it.
        if self.backoff.is_fresh() {
            logger::warn!("{error}; resetting the touch controller until it answers");
        }
        self.state = State::Down {
            retry_at: now + self.backoff.after_failure(),
        };
    }
}

#[cfg(test)]
mod tests {
    use std::{cell::RefCell, rc::Rc, time::Duration};

    use embedded_graphics::geometry::Point;

    use super::*;

    const FINGER: Option<Touch> = Some(Touch::Finger(Point::new(10, 100)));
    const TUNING: RecoveryTuning = RecoveryTuning {
        check_interval: Duration::from_secs(2),
        retry_delay: Duration::from_secs(1),
        longest_retry_delay: Duration::from_secs(4),
    };

    #[derive(Default)]
    struct Script {
        absent: bool,
        broken: bool,
        silently_reset: bool,
        touch: Option<Touch>,
        restarts: usize,
        checks: usize,
    }

    #[derive(Clone, Default)]
    struct FakeReader(Rc<RefCell<Script>>);

    impl FakeReader {
        fn answer<T>(&self, value: T) -> Result<T, TouchError> {
            if self.0.borrow().broken {
                Err(TouchError::Bus("down".to_owned()))
            } else {
                Ok(value)
            }
        }
    }

    impl TouchReader for FakeReader {
        fn restart(&mut self) -> Result<(), TouchError> {
            let mut script = self.0.borrow_mut();
            script.restarts += 1;
            script.silently_reset = false;
            drop(script);
            self.answer(())
        }

        fn read(&mut self) -> Result<Option<Touch>, TouchError> {
            let touch = self.0.borrow().touch;
            self.answer(touch)
        }

        fn check(&mut self) -> Result<(), TouchError> {
            self.0.borrow_mut().checks += 1;
            if self.0.borrow().silently_reset {
                return Err(TouchError::Register {
                    register: 0xA4,
                    expected: 0,
                    found: 1,
                });
            }
            self.answer(())
        }
    }

    type Open = Box<dyn FnMut() -> Result<FakeReader, TouchError>>;

    struct Bench {
        reader: FakeReader,
        monitor: Monitor<FakeReader, Open>,
        start: Instant,
    }

    impl Bench {
        fn new() -> Self {
            let reader = FakeReader::default();
            let start = Instant::now();
            let opened = reader.clone();
            let open: Open = Box::new(move || {
                if opened.0.borrow().absent {
                    return Err(TouchError::Bus("no such bus".to_owned()));
                }
                Ok(opened.clone())
            });
            Self {
                monitor: Monitor::new(open, TUNING, start),
                reader,
                start,
            }
        }

        fn poll_at(&mut self, millis: u64) -> Option<HardwareEvent> {
            self.monitor
                .poll(self.start + Duration::from_millis(millis))
        }

        fn restarts(&self) -> usize {
            self.reader.0.borrow().restarts
        }
    }

    #[tokio::test]
    async fn only_changes_are_reported() {
        let mut bench = Bench::new();
        assert_eq!(bench.poll_at(0), None, "untouched is the starting point");
        bench.reader.0.borrow_mut().touch = FINGER;
        assert_eq!(bench.poll_at(20), Some(HardwareEvent::Touch(FINGER)));
        assert_eq!(bench.poll_at(40), None);
        bench.reader.0.borrow_mut().touch = None;
        assert_eq!(bench.poll_at(60), Some(HardwareEvent::Touch(None)));
        assert_eq!(bench.poll_at(80), None);
        assert_eq!(bench.restarts(), 1);
    }

    #[tokio::test]
    async fn a_failing_controller_is_reset_after_growing_waits() {
        let mut bench = Bench::new();
        bench.poll_at(0);
        bench.reader.0.borrow_mut().broken = true;
        assert_eq!(bench.poll_at(20), Some(HardwareEvent::Touch(UNREADABLE)));

        let mut attempts = Vec::new();
        for millis in (40..20_000).step_by(20) {
            let before = bench.restarts();
            assert_eq!(bench.poll_at(millis), None);
            if bench.restarts() > before {
                attempts.push(millis);
            }
        }
        assert_eq!(attempts, [1020, 3020, 7020, 11020, 15020, 19020]);
    }

    #[tokio::test]
    async fn after_an_outage_the_true_state_is_reported_again() {
        for held in [None, FINGER] {
            let mut bench = Bench::new();
            bench.poll_at(0);
            bench.reader.0.borrow_mut().touch = FINGER;
            assert_eq!(bench.poll_at(20), Some(HardwareEvent::Touch(FINGER)));
            bench.reader.0.borrow_mut().broken = true;
            assert_eq!(bench.poll_at(40), Some(HardwareEvent::Touch(UNREADABLE)));

            let mut script = bench.reader.0.borrow_mut();
            script.broken = false;
            script.touch = held;
            drop(script);
            assert_eq!(bench.poll_at(1040), Some(HardwareEvent::Touch(held)));
        }
    }

    #[tokio::test]
    async fn a_working_controller_is_checked_once_in_each_interval() {
        let mut bench = Bench::new();
        for millis in (0..=8000).step_by(20) {
            bench.poll_at(millis);
        }
        assert_eq!(bench.reader.0.borrow().checks, 4);
        assert_eq!(bench.restarts(), 1);
    }

    #[tokio::test]
    async fn a_controller_that_reset_itself_is_set_up_again() {
        let mut bench = Bench::new();
        bench.poll_at(0);
        bench.reader.0.borrow_mut().silently_reset = true;
        assert_eq!(bench.poll_at(1980), None, "the check is not due yet");
        assert_eq!(bench.poll_at(2000), Some(HardwareEvent::Touch(UNREADABLE)));
        assert_eq!(bench.poll_at(3000), Some(HardwareEvent::Touch(None)));
        assert_eq!(bench.restarts(), 2);
    }

    #[tokio::test]
    async fn a_controller_that_stays_up_earns_a_quick_retry_again() {
        let mut bench = Bench::new();
        bench.reader.0.borrow_mut().broken = true;
        for millis in [0, 1000, 3000] {
            bench.poll_at(millis);
        }
        assert_eq!(bench.restarts(), 3);
        bench.reader.0.borrow_mut().broken = false;
        assert_eq!(bench.poll_at(7000), Some(HardwareEvent::Touch(None)));
        // It passes a check two seconds later, then fails.
        assert_eq!(bench.poll_at(9000), None);
        bench.reader.0.borrow_mut().broken = true;
        assert_eq!(bench.poll_at(9020), Some(HardwareEvent::Touch(UNREADABLE)));
        bench.poll_at(10_020);
        assert_eq!(bench.restarts(), 5);
    }

    #[tokio::test]
    async fn a_bus_that_appears_late_is_opened_then() {
        let mut bench = Bench::new();
        bench.reader.0.borrow_mut().absent = true;
        assert_eq!(bench.poll_at(0), Some(HardwareEvent::Touch(UNREADABLE)));
        assert_eq!(bench.poll_at(1000), None);
        assert_eq!(bench.restarts(), 0);
        bench.reader.0.borrow_mut().absent = false;
        assert_eq!(bench.poll_at(3000), Some(HardwareEvent::Touch(None)));
        assert_eq!(bench.restarts(), 1);
    }
}
