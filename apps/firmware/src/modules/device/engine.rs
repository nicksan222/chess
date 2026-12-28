//! Applies the requests of the Settings menu.

use std::sync::Arc;

use ::menu::Menu;
use logger::{error, info};

use super::{Device, Power, PowerControl, Request, Settings, Status, storage::Storage};
use crate::{
    board::SETTINGS_DATABASE,
    modules::{
        MissingDependency,
        module::{Context, Module, Reporter},
    },
};

/// The device settings of one firmware instance.
pub(in crate::modules) struct Engine {
    status: Status,
    storage: Option<Arc<Storage>>,
    power: PowerControl,
}

impl Engine {
    /// Reports what the player changed, then remembers it.
    fn apply(&mut self, report: &Reporter<Status>) {
        report.finish(self.status);
        if let Some(storage) = &self.storage {
            // Nobody waits for the write; it logs its own failure.
            drop(storage.save(self.status.preferences));
        }
    }

    fn shut_down(&self, report: Reporter<Status>) {
        info!("shutting down at the player's request");
        let with = |power| Status {
            power,
            ..self.status
        };
        report.progress(with(Power::ShuttingDown));
        let failed = with(Power::ShutdownFailed);
        let power = self.power.clone();
        tokio::spawn(async move {
            // On success the screen keeps its message until systemd stops this
            // process.
            if let Err(cause) = power.shut_down().await {
                error!("{cause}");
                report.finish(failed);
            }
        });
    }
}

impl Module for Engine {
    type Settings = Settings;
    type Status = Status;
    type Request = Request;
    type Facade = Device;

    const MENU: Option<&'static Menu<'static, crate::modules::Request>> = Some(&super::MENU);

    fn device() -> Settings {
        Settings {
            storage: Some(SETTINGS_DATABASE.into()),
            power: PowerControl::Systemd,
        }
    }

    fn new(settings: &Settings, context: &Context<'_, Status>) -> Result<Self, MissingDependency> {
        let storage = settings.storage.clone().map(Storage::new).map(Arc::new);
        let mut status = Status::default();
        if let Some(storage) = &storage {
            status.preferences = storage.load();
            context.reporter().finish(status);
        }
        Ok(Self {
            status,
            storage,
            power: settings.power.clone(),
        })
    }

    fn facade(&self) -> Device {
        Device
    }

    fn request(&mut self, request: Request, report: Reporter<Status>) {
        let preferences = &mut self.status.preferences;
        match request {
            Request::ChangeBrightness => {
                preferences.brightness = preferences.brightness.next();
                self.apply(&report);
            }
            Request::TurnScreen => {
                preferences.orientation = preferences.orientation.turned();
                self.apply(&report);
            }
            Request::ShutDown => self.shut_down(report),
        }
    }
}

#[cfg(test)]
mod tests {
    use std::{
        path::PathBuf,
        sync::atomic::{AtomicUsize, Ordering},
        time::Duration,
    };

    use super::*;
    use crate::{
        events::Subscription,
        hardware::orientation::Orientation,
        modules::{
            Facades, ModuleEvent, ModuleEventBus, Phase,
            device::{Brightness, Preferences},
            module::sealed::Registered,
        },
        testing::TempDir,
    };

    struct Fixture {
        engine: Engine,
        events: ModuleEventBus,
        reports: Subscription<ModuleEvent>,
    }

    impl Fixture {
        fn new(settings: &Settings) -> Self {
            let events = ModuleEventBus::new();
            let reports = events.subscribe();
            let facades = Facades::default();
            let context = Context::new("device", &facades, reporter(&events, None));
            Self {
                engine: Engine::new(settings, &context).unwrap(),
                events,
                reports,
            }
        }

        fn request(&mut self, request: Request) {
            let report = reporter(&self.events, Some(request));
            self.engine.request(request, report);
        }

        async fn next(&mut self) -> ModuleEvent {
            tokio::time::timeout(Duration::from_secs(5), self.reports.recv())
                .await
                .expect("the module reported nothing")
                .unwrap()
        }
    }

    fn reporter(events: &ModuleEventBus, request: Option<Request>) -> Reporter<Status> {
        let request = request.map(crate::modules::Request::Device);
        Reporter::new(events, request, <Device as Registered>::wrap)
    }

    fn event(request: Option<Request>, phase: Phase, status: Status) -> ModuleEvent {
        let request = request.map(crate::modules::Request::Device);
        ModuleEvent::new::<Device>(request, phase, status)
    }

    fn stored_in(path: PathBuf) -> Settings {
        Settings {
            storage: Some(path),
            ..Settings::default()
        }
    }

    const DIM: Status = Status {
        preferences: Preferences {
            brightness: Brightness::Low,
            orientation: Orientation::FacingWhite,
        },
        power: Power::On,
    };
    const DIM_AND_TURNED: Status = Status {
        preferences: Preferences {
            brightness: Brightness::Low,
            orientation: Orientation::FacingBlack,
        },
        power: Power::On,
    };

    #[tokio::test]
    async fn settings_apply_at_once_and_are_there_after_a_restart() {
        let directory = TempDir::new();
        let settings = stored_in(directory.path().join("settings.sqlite3"));
        let mut fixture = Fixture::new(&settings);
        let started = event(None, Phase::Finished, Status::default());
        assert_eq!(fixture.next().await, started);

        for (request, expected) in [
            (Request::ChangeBrightness, DIM),
            (Request::TurnScreen, DIM_AND_TURNED),
        ] {
            fixture.request(request);
            assert_eq!(
                fixture.next().await,
                event(Some(request), Phase::Finished, expected)
            );
        }
        // The saves run in the background, so give the last one time to land.
        for _ in 0..500 {
            let mut restarted = Fixture::new(&settings);
            if restarted.next().await == event(None, Phase::Finished, DIM_AND_TURNED) {
                return;
            }
            tokio::time::sleep(Duration::from_millis(10)).await;
        }
        panic!("the settings were not saved");
    }

    #[tokio::test]
    async fn without_storage_settings_work_until_the_next_start() {
        let mut fixture = Fixture::new(&Settings::default());
        assert_eq!(fixture.reports.try_recv(), Ok(None), "nothing to report");
        fixture.request(Request::ChangeBrightness);
        assert_eq!(
            fixture.next().await,
            event(Some(Request::ChangeBrightness), Phase::Finished, DIM)
        );
    }

    #[tokio::test]
    async fn a_shutdown_is_asked_for_once_and_never_finishes_here() {
        let shutdowns = Arc::new(AtomicUsize::new(0));
        let mut fixture = Fixture::new(&Settings {
            storage: None,
            power: PowerControl::Fake(Arc::clone(&shutdowns)),
        });
        for request in [Request::ChangeBrightness, Request::TurnScreen] {
            fixture.request(request);
            fixture.next().await;
        }
        fixture.request(Request::ShutDown);
        // The last picture faces the same player and is no brighter.
        let going_down = Status {
            power: Power::ShuttingDown,
            ..DIM_AND_TURNED
        };
        assert_eq!(
            fixture.next().await,
            event(Some(Request::ShutDown), Phase::Progress, going_down)
        );
        tokio::time::sleep(Duration::from_millis(20)).await;
        assert_eq!(shutdowns.load(Ordering::SeqCst), 1);
        assert_eq!(fixture.reports.try_recv(), Ok(None));
    }

    #[tokio::test]
    async fn a_refused_shutdown_is_reported_until_the_next_request() {
        let mut fixture = Fixture::new(&Settings::default());
        fixture.request(Request::ShutDown);
        fixture.next().await;
        let failed = Status {
            power: Power::ShutdownFailed,
            ..Status::default()
        };
        assert_eq!(
            fixture.next().await,
            event(Some(Request::ShutDown), Phase::Finished, failed)
        );

        fixture.request(Request::ChangeBrightness);
        assert_eq!(
            fixture.next().await,
            event(Some(Request::ChangeBrightness), Phase::Finished, DIM)
        );
    }

    #[test]
    fn the_product_keeps_its_settings_and_can_switch_itself_off() {
        let settings = Engine::device();
        assert_eq!(settings.storage, Some(PathBuf::from(SETTINGS_DATABASE)));
        assert!(matches!(settings.power, PowerControl::Systemd));
    }
}
