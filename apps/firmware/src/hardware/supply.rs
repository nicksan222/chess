//! Watches for the Pi reporting that its supply voltage is too low.

use std::{
    fs, io,
    path::{Path, PathBuf},
};

use tokio::{runtime::Handle, task::JoinHandle, time::Instant};

use super::HardwareEventBus;
use crate::tuning::SupplyTuning;

/// Name the kernel's voltage monitor registers itself under.
const MONITOR_NAME: &str = "rpi_volt";
/// Reads "1" while the Pi's firmware saw less than 4.63 V, else "0".
const ALARM_FILE: &str = "in0_lcrit_alarm";

/// Whether the supply holds up under the present load.
#[derive(Clone, Copy, Debug, Default, Eq, PartialEq)]
pub enum Supply {
    #[default]
    Good,
    /// The Pi reports low voltage.
    Weak,
}

/// Decides when a weak supply counts as good again. Lowering the LEDs raises the
/// voltage, so without a wait the LEDs would go up and down with the alarm.
struct Watch {
    tuning: SupplyTuning,
    supply: Supply,
    last_alarm: Option<Instant>,
}

impl Watch {
    const fn new(tuning: SupplyTuning) -> Self {
        Self {
            tuning,
            supply: Supply::Good,
            last_alarm: None,
        }
    }

    /// Takes one reading and returns the supply state if it changed.
    fn observe(&mut self, alarm: bool, now: Instant) -> Option<Supply> {
        if alarm {
            self.last_alarm = Some(now);
        }
        let weak = self
            .last_alarm
            .is_some_and(|last| now < last + self.tuning.recovery_delay);
        let supply = if weak { Supply::Weak } else { Supply::Good };
        (supply != self.supply).then(|| {
            self.supply = supply;
            supply
        })
    }
}

/// A running supply monitor. Dropping it stops the readings.
#[must_use = "dropping it stops the readings"]
#[derive(Debug)]
pub struct SupplyMonitor {
    worker: JoinHandle<()>,
}

impl SupplyMonitor {
    /// Starts reading the voltage monitor listed under `class`, the kernel's
    /// `/sys/class/hwmon`. A system without one is logged and taken as good.
    ///
    /// # Errors
    ///
    /// Returns an error if no runtime is active.
    pub fn start(
        class: impl Into<PathBuf>,
        events: &HardwareEventBus,
        tuning: SupplyTuning,
    ) -> io::Result<Self> {
        let runtime = Handle::try_current()
            .map_err(|_| io::Error::other("the supply monitor requires a Tokio runtime"))?;
        let class = class.into();
        let events = events.clone();
        let worker = runtime.spawn(async move {
            let mut watch = Watch::new(tuning);
            let mut interval = tokio::time::interval(tuning.poll_interval);
            interval.set_missed_tick_behavior(tokio::time::MissedTickBehavior::Skip);
            let mut readable = true;
            loop {
                interval.tick().await;
                // The kernel answers from memory, so this does not block.
                let alarm = read_alarm(&class);
                if let Err(error) = &alarm
                    && readable
                {
                    logger::warn!("supply voltage is not monitored: {error}");
                }
                readable = alarm.is_ok();
                if let Some(supply) = watch.observe(alarm.unwrap_or(false), Instant::now()) {
                    match supply {
                        Supply::Weak => logger::warn!("weak supply: the Pi reports low voltage"),
                        Supply::Good => logger::info!("the supply voltage is good again"),
                    }
                    let _ = events.emit(supply.into());
                }
            }
        });
        Ok(Self { worker })
    }
}

impl Drop for SupplyMonitor {
    fn drop(&mut self) {
        self.worker.abort();
    }
}

fn read_alarm(class: &Path) -> io::Result<bool> {
    for entry in fs::read_dir(class)? {
        let device = entry?.path();
        if fs::read_to_string(device.join("name")).is_ok_and(|name| name.trim() == MONITOR_NAME) {
            return Ok(fs::read_to_string(device.join(ALARM_FILE))?.trim() == "1");
        }
    }
    Err(io::Error::new(
        io::ErrorKind::NotFound,
        format!("no {MONITOR_NAME} device in {}", class.display()),
    ))
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use super::*;
    use crate::{hardware::HardwareEvent, testing::TempDir};

    const TUNING: SupplyTuning = SupplyTuning {
        poll_interval: Duration::from_millis(5),
        recovery_delay: Duration::from_secs(30),
    };

    /// A hwmon class with another sensor in front of the voltage monitor.
    fn hwmon(alarm: &str) -> TempDir {
        let class = TempDir::new();
        class.write("hwmon0/name", "cpu_thermal\n");
        class.write("hwmon3/name", "rpi_volt\n");
        class.write("hwmon3/in0_lcrit_alarm", alarm);
        class
    }

    #[test]
    fn the_alarm_is_read_from_the_monitor_with_the_right_name() {
        assert!(read_alarm(hwmon("1\n").path()).unwrap());
        assert!(!read_alarm(hwmon("0\n").path()).unwrap());
    }

    #[test]
    fn a_system_without_the_monitor_says_so() {
        let class = TempDir::new();
        class.write("hwmon0/name", "cpu_thermal\n");
        let error = read_alarm(class.path()).unwrap_err();
        assert!(error.to_string().starts_with("no rpi_volt device in "));
        assert!(read_alarm(&class.path().join("missing")).is_err());
    }

    #[tokio::test]
    async fn a_weak_supply_is_good_again_only_after_a_quiet_time() {
        let start = Instant::now();
        let mut watch = Watch::new(TUNING);
        let mut observe =
            |alarm, seconds| watch.observe(alarm, start + Duration::from_secs(seconds));
        assert_eq!(observe(false, 0), None);
        assert_eq!(observe(true, 1), Some(Supply::Weak));
        assert_eq!(observe(false, 20), None);
        assert_eq!(observe(true, 25), None);
        assert_eq!(observe(false, 54), None);
        assert_eq!(observe(false, 55), Some(Supply::Good));
        assert_eq!(observe(false, 56), None);
    }

    #[tokio::test]
    async fn the_monitor_publishes_a_low_voltage_report() {
        let class = hwmon("0\n");
        let events = HardwareEventBus::new();
        let mut received = events.subscribe();
        let _monitor = SupplyMonitor::start(class.path(), &events, TUNING).unwrap();
        tokio::time::sleep(Duration::from_millis(20)).await;
        class.write("hwmon3/in0_lcrit_alarm", "1\n");
        let event = tokio::time::timeout(Duration::from_secs(5), received.recv())
            .await
            .unwrap()
            .unwrap();
        assert_eq!(event, HardwareEvent::Supply(Supply::Weak));
    }

    #[tokio::test]
    async fn a_monitor_that_is_missing_is_not_a_weak_supply() {
        let events = HardwareEventBus::new();
        let mut received = events.subscribe();
        let class = TempDir::new();
        let _monitor = SupplyMonitor::start(class.path(), &events, TUNING).unwrap();
        tokio::time::sleep(10 * TUNING.poll_interval).await;
        assert_eq!(received.try_recv(), Ok(None));
    }
}
