//! Hardware-free E2E entry point. There is no separate test event loop.

use std::{io, time::Duration};

use embedded_graphics::geometry::Point;

use crate::{
    hardware::{HardwareEvent, touch::Touch},
    modules::{Config, Facade, ModuleEvent},
    runtime::{Firmware, Snapshot},
    system::Supervisor,
};

/// An isolated real firmware instance, with hardware replaced by event injection.
/// Events are injected sequentially so each returned snapshot acknowledges them.
#[derive(Debug)]
pub struct FirmwareHarness {
    firmware: Firmware,
}

impl FirmwareHarness {
    /// Starts firmware with [`Config::offline`], so tests never reach the network.
    ///
    /// # Errors
    ///
    /// Fails without an active async runtime.
    pub fn start() -> io::Result<Self> {
        Self::with_config(&Config::offline())
    }

    /// Starts firmware with explicit module settings, such as a local fake.
    ///
    /// # Errors
    ///
    /// Fails without an active async runtime or when module startup fails.
    pub fn with_config(config: &Config) -> io::Result<Self> {
        Ok(Self {
            firmware: Firmware::start(config, Supervisor::default())?,
        })
    }

    pub fn snapshot(&self) -> Snapshot {
        self.firmware.snapshot()
    }

    /// The public API of a registered module, as other modules use it.
    pub fn module<F: Facade>(&self) -> F {
        self.firmware.module()
    }

    /// Injects a hardware observation and waits for the application to process
    /// it.
    ///
    /// # Errors
    ///
    /// Fails when the event cannot be emitted or is not processed within two
    /// seconds.
    pub async fn trigger<E>(&mut self, event: E) -> io::Result<Snapshot>
    where
        E: Into<HardwareEvent>,
    {
        let event = event.into();
        let processed = self.snapshot().processed_events;
        self.firmware
            .events()
            .emit(event)
            .map_err(io::Error::other)?;
        tokio::time::timeout(Duration::from_secs(2), self.firmware.after(processed))
            .await
            .map_err(|_| {
                io::Error::new(
                    io::ErrorKind::TimedOut,
                    format!("firmware did not process {event:?}"),
                )
            })?
    }

    /// Puts a finger on the glass at `point`, lifts it again, and returns the
    /// state after that.
    ///
    /// # Errors
    ///
    /// Fails like [`Self::trigger`].
    pub async fn tap(&mut self, point: Point) -> io::Result<Snapshot> {
        self.trigger(HardwareEvent::Touch(Some(Touch::Finger(point))))
            .await?;
        self.trigger(HardwareEvent::Touch(None)).await
    }

    /// Injects a module report, as background work would send it, and waits
    /// for the application to apply it. Acknowledgement counts reports, so no
    /// real background report may be in flight.
    ///
    /// # Errors
    ///
    /// Fails when the report cannot be emitted or is not applied within five
    /// seconds.
    pub async fn report(&mut self, event: ModuleEvent) -> io::Result<Snapshot> {
        let reported = self.snapshot().reported_events;
        self.firmware
            .reports()
            .emit(event)
            .map_err(io::Error::other)?;
        self.until(|snapshot| snapshot.reported_events > reported)
            .await
    }

    /// Waits for background work, such as an update check, to reach a state.
    ///
    /// # Errors
    ///
    /// Fails when the state is not reached within five seconds.
    pub async fn until(&mut self, condition: impl Fn(&Snapshot) -> bool) -> io::Result<Snapshot> {
        tokio::time::timeout(Duration::from_secs(5), self.firmware.until(condition))
            .await
            .map_err(|_| {
                io::Error::new(
                    io::ErrorKind::TimedOut,
                    format!(
                        "firmware never reached the state; last {:?}",
                        self.snapshot()
                    ),
                )
            })?
    }

    /// Stops the firmware and waits for its loop to release its resources.
    ///
    /// # Errors
    ///
    /// Fails when the event loop had already failed.
    pub async fn shutdown(self) -> io::Result<()> {
        self.firmware.shutdown().await
    }
}

#[cfg(test)]
mod tests {
    use super::FirmwareHarness;

    #[test]
    fn starting_firmware_without_runtime_is_an_error() {
        assert!(FirmwareHarness::start().is_err());
    }
}
