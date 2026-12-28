//! Follows the finger on the screen and publishes what changed.
//!
//! The controller has an I2C bus of its own. A controller that stops answering
//! is reset and set up again after growing waits, while everything else runs.

mod error;
mod ft6336;
mod monitor;

use std::{
    io,
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
};

use embedded_graphics::geometry::Point;
use tokio::{runtime::Handle, task::JoinHandle, time::Instant};

use super::{
    HardwareEventBus,
    display::{HEIGHT, WIDTH},
    orientation::Orientation,
};
use crate::tuning::{RecoveryTuning, TouchTuning};
use monitor::Monitor;

pub use error::TouchError;
pub use ft6336::Ft6336;

/// What is on the screen while it is touched.
#[derive(Clone, Copy, Debug, Eq, PartialEq)]
pub enum Touch {
    /// One finger, at this point of the picture as White sees it.
    Finger(Point),
    /// Something that must not count as a tap: a second finger, or a position off
    /// the screen.
    Unclear,
    /// Unknown, because the controller does not answer. It must count neither as
    /// a tap nor as the end of one.
    Unreadable,
}

impl Touch {
    /// The same touch in the picture as the player it faces sees it.
    #[must_use]
    pub fn seen_from(self, orientation: Orientation) -> Self {
        match (self, orientation) {
            (Self::Finger(point), Orientation::FacingBlack) => {
                let last = Point::new(i32::from(WIDTH) - 1, i32::from(HEIGHT) - 1);
                Self::Finger(last - point)
            }
            _ => self,
        }
    }
}

/// A touch controller. Another screen module needs only another reader.
pub trait TouchReader {
    /// Resets the controller and sets it up. Blocks for about 300 ms.
    ///
    /// # Errors
    ///
    /// Returns [`TouchError`] when the controller does not answer as expected.
    fn restart(&mut self) -> Result<(), TouchError>;

    /// What touches the screen now, or `None` when nothing does.
    ///
    /// # Errors
    ///
    /// Returns [`TouchError`] when the controller cannot be read.
    fn read(&mut self) -> Result<Option<Touch>, TouchError>;

    /// Confirms that the controller still runs with the settings
    /// [`Self::restart`] gave it.
    ///
    /// # Errors
    ///
    /// Returns [`TouchError`] when it does not, or cannot be read.
    fn check(&mut self) -> Result<(), TouchError>;
}

/// A running touch poller. Dropping it stops publication; a kernel transfer in
/// flight finishes before its bus is released.
#[must_use = "dropping it stops the readings"]
#[derive(Debug)]
pub struct TouchPanel {
    worker: JoinHandle<()>,
    stopped: Arc<AtomicBool>,
}

impl TouchPanel {
    /// Starts polling the controller. `open` is called in the background until
    /// it yields the reader, so a controller that is missing or never answers
    /// does not hold up the start.
    ///
    /// # Errors
    ///
    /// Returns an error if no runtime is active.
    pub fn start<R, O>(
        open: O,
        events: &HardwareEventBus,
        tuning: TouchTuning,
        recovery: RecoveryTuning,
    ) -> io::Result<Self>
    where
        R: TouchReader + Send + 'static,
        O: FnMut() -> Result<R, TouchError> + Send + 'static,
    {
        let runtime = Handle::try_current()
            .map_err(|_| io::Error::other("the touch panel requires an active Tokio runtime"))?;
        let events = events.clone();
        let stopped = Arc::new(AtomicBool::new(false));
        let cancelled = Arc::clone(&stopped);
        let worker = runtime.spawn(async move {
            let mut interval = tokio::time::interval(tuning.poll_interval);
            interval.set_missed_tick_behavior(tokio::time::MissedTickBehavior::Skip);
            let mut monitor = Monitor::new(open, recovery, Instant::now());
            loop {
                interval.tick().await;
                let now = Instant::now();
                let stop = Arc::clone(&cancelled);
                let poll = tokio::task::spawn_blocking(move || {
                    let change = if stop.load(Ordering::Acquire) {
                        None
                    } else {
                        monitor.poll(now)
                    };
                    (monitor, change)
                })
                .await;
                let change;
                (monitor, change) = match poll {
                    Ok(result) => result,
                    Err(error) => {
                        logger::error!("touch worker failed: {error}");
                        break;
                    }
                };
                if let Some(event) = change {
                    let _ = events.emit(event);
                }
            }
        });
        Ok(Self { worker, stopped })
    }
}

impl Drop for TouchPanel {
    fn drop(&mut self) {
        self.stopped.store(true, Ordering::Release);
        self.worker.abort();
    }
}

#[cfg(test)]
mod tests {
    use std::{sync::Mutex, time::Duration};

    use super::*;
    use crate::{
        hardware::{HardwareEvent, HardwareEventSubscription},
        tuning::Tuning,
    };

    const FINGER: Option<Touch> = Some(Touch::Finger(Point::new(5, 6)));

    type Reading = Result<Option<Touch>, TouchError>;

    /// A controller that answers every read with the reading the test sets.
    #[derive(Clone)]
    struct FakeReader(Arc<Mutex<Reading>>);

    impl FakeReader {
        fn set(&self, reading: Reading) {
            *self.0.lock().unwrap() = reading;
        }
    }

    impl TouchReader for FakeReader {
        fn restart(&mut self) -> Result<(), TouchError> {
            Ok(())
        }

        fn read(&mut self) -> Result<Option<Touch>, TouchError> {
            self.0.lock().unwrap().clone()
        }

        fn check(&mut self) -> Result<(), TouchError> {
            Ok(())
        }
    }

    fn start(reader: &FakeReader, events: &HardwareEventBus) -> TouchPanel {
        let (reader, tuning) = (reader.clone(), Tuning::DEFAULT);
        TouchPanel::start(
            move || Ok(reader.clone()),
            events,
            tuning.touch,
            tuning.recovery,
        )
        .unwrap()
    }

    /// Waits for the next touch that is published.
    async fn next(published: &mut HardwareEventSubscription) -> Option<Touch> {
        let event = tokio::time::timeout(Duration::from_secs(1), published.recv()).await;
        let HardwareEvent::Touch(touch) = event.unwrap().unwrap() else {
            panic!("a touch panel publishes touches only");
        };
        touch
    }

    #[tokio::test]
    async fn changes_are_published_until_the_panel_is_dropped() {
        let reader = FakeReader(Arc::new(Mutex::new(Ok(FINGER))));
        let events = HardwareEventBus::new();
        let mut published = events.subscribe();
        let panel = start(&reader, &events);
        assert_eq!(next(&mut published).await, FINGER);
        reader.set(Ok(None));
        assert_eq!(next(&mut published).await, None);

        drop(panel);
        reader.set(Ok(FINGER));
        tokio::time::sleep(5 * Tuning::DEFAULT.touch.poll_interval).await;
        assert_eq!(published.try_recv(), Ok(None));
    }

    #[tokio::test]
    async fn a_controller_that_cannot_be_read_is_published_as_unreadable() {
        let down = TouchError::Bus("down".to_owned());
        let reader = FakeReader(Arc::new(Mutex::new(Err(down))));
        let events = HardwareEventBus::new();
        let mut published = events.subscribe();
        let _panel = start(&reader, &events);
        assert_eq!(next(&mut published).await, Some(Touch::Unreadable));
    }

    #[test]
    fn starting_without_a_runtime_is_an_error() {
        let open = || Err::<FakeReader, _>(TouchError::Bus("no such bus".to_owned()));
        let tuning = Tuning::DEFAULT;
        let events = HardwareEventBus::new();
        assert!(TouchPanel::start(open, &events, tuning.touch, tuning.recovery).is_err());
    }

    #[test]
    fn a_turned_screen_turns_the_finger_but_nothing_else() {
        let corner = Touch::Finger(Point::new(0, 0));
        let inside = Touch::Finger(Point::new(100, 50));
        assert_eq!(corner.seen_from(Orientation::FacingWhite), corner);
        assert_eq!(
            corner.seen_from(Orientation::FacingBlack),
            Touch::Finger(Point::new(319, 479))
        );
        assert_eq!(
            inside.seen_from(Orientation::FacingBlack),
            Touch::Finger(Point::new(219, 429))
        );
        for elsewhere in [Touch::Unclear, Touch::Unreadable] {
            assert_eq!(elsewhere.seen_from(Orientation::FacingBlack), elsewhere);
        }
    }
}
