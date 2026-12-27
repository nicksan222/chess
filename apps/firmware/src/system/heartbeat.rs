use tokio::time::{Interval, MissedTickBehavior, interval};

use super::Supervisor;

/// Feeds the supervisor's watchdog for as long as someone keeps waiting for the
/// next beat. The event loop does, so a loop that hangs stops the feeding.
#[derive(Debug)]
pub(crate) struct Heartbeat {
    supervisor: Supervisor,
    /// `None` when the supervisor has no watchdog.
    interval: Option<Interval>,
}

impl Heartbeat {
    /// Must be created inside a Tokio runtime.
    pub(crate) fn new(supervisor: Supervisor) -> Self {
        let interval = supervisor.watchdog_interval().map(|period| {
            let mut interval = interval(period);
            interval.set_missed_tick_behavior(MissedTickBehavior::Delay);
            interval
        });
        Self {
            supervisor,
            interval,
        }
    }

    /// Waits until the next beat is due and sends it. Dropping the future early
    /// loses nothing.
    pub(crate) async fn beat(&mut self) {
        match &mut self.interval {
            Some(interval) => {
                interval.tick().await;
                self.supervisor.alive();
            }
            None => std::future::pending().await,
        }
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use super::*;
    use crate::{modules::Config, runtime::Firmware, system::supervisor::tests::FakeManager};

    /// Lets the spawned loop run for `time` of the paused clock.
    async fn pass(time: Duration) {
        for _ in 0..time.as_secs() {
            tokio::time::sleep(Duration::from_secs(1)).await;
        }
    }

    #[tokio::test(start_paused = true)]
    async fn the_event_loop_feeds_the_watchdog_until_it_stops() {
        let manager = FakeManager::new();
        let supervisor = manager.supervisor(Some("20000000"));
        let firmware = Firmware::start(&Config::offline(), supervisor).unwrap();
        pass(Duration::from_secs(35)).await;
        assert_eq!(
            manager.received(),
            ["WATCHDOG=1"; 4],
            "at 0, 10, 20 and 30 s"
        );

        firmware.shutdown().await.unwrap();
        pass(Duration::from_secs(60)).await;
        assert_eq!(manager.received(), <[String; 0]>::default());
    }

    #[tokio::test(start_paused = true)]
    async fn an_event_loop_that_hangs_is_not_covered_for() {
        let manager = FakeManager::new();
        let mut heartbeat = Heartbeat::new(manager.supervisor(Some("20000000")));
        heartbeat.beat().await;
        manager.received();
        // Nobody waits for the next beat, whatever else the runtime does.
        pass(Duration::from_secs(120)).await;
        assert_eq!(manager.received(), <[String; 0]>::default());
    }

    #[tokio::test(start_paused = true)]
    async fn without_a_watchdog_there_is_no_beat() {
        let manager = FakeManager::new();
        let mut heartbeat = Heartbeat::new(manager.supervisor(None));
        let beat = tokio::time::timeout(Duration::from_secs(3600), heartbeat.beat());
        assert!(beat.await.is_err());
        assert_eq!(manager.received(), <[String; 0]>::default());
    }
}
