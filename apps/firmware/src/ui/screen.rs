//! Keeps the panel showing the latest view, whatever happens to the panel.

use std::io;

use tokio::{runtime::Handle, sync::watch, task::JoinHandle, time::Instant};

use super::{View, draw};
use crate::{
    hardware::{
        backlight::Backlight,
        backoff::Backoff,
        display::{DisplayError, Panel},
        orientation::Orientation,
    },
    tuning::RecoveryTuning,
};

/// What the panel should present.
#[derive(Clone, Debug, Eq, PartialEq)]
pub struct Presentation {
    pub view: View,
    pub orientation: Orientation,
    /// Backlight in percent of full.
    pub backlight: u8,
}

/// The screen, drawn in the background. A panel that fails is set up again
/// after growing waits; it never stops the firmware.
#[derive(Debug)]
pub struct Screen {
    wanted: watch::Sender<Presentation>,
    worker: JoinHandle<()>,
}

impl Screen {
    /// Starts presenting `first`. `open` is called until it yields the panel.
    ///
    /// # Errors
    ///
    /// Returns an error if no runtime is active.
    pub fn start<P, B, O>(
        open: O,
        backlight: B,
        first: Presentation,
        recovery: RecoveryTuning,
    ) -> io::Result<Self>
    where
        P: Panel + Send + 'static,
        B: Backlight + Send + 'static,
        O: FnMut() -> Result<P, DisplayError> + Send + 'static,
    {
        let runtime = Handle::try_current()
            .map_err(|_| io::Error::other("the screen requires an active Tokio runtime"))?;
        let (wanted, mut requested) = watch::channel(first);
        let worker = runtime.spawn(async move {
            let mut monitor = Monitor::new(open, backlight, recovery, Instant::now());
            loop {
                let presentation = requested.borrow_and_update().clone();
                let update = tokio::task::spawn_blocking(move || {
                    monitor.update(&presentation, Instant::now());
                    monitor
                });
                monitor = match update.await {
                    Ok(monitor) => monitor,
                    Err(error) => {
                        logger::error!("screen worker failed: {error}");
                        break;
                    }
                };
                tokio::select! {
                    changed = requested.changed() => if changed.is_err() {
                        // The handle is gone; dropping the monitor goes dark.
                        break;
                    },
                    () = tokio::time::sleep_until(monitor.due) => {}
                }
            }
        });
        Ok(Self { wanted, worker })
    }

    /// Presents `presentation` as soon as the panel is ready for it. Anything
    /// not drawn yet is skipped.
    pub fn show(&self, presentation: Presentation) {
        self.wanted.send_if_modified(|wanted| {
            let changed = *wanted != presentation;
            *wanted = presentation;
            changed
        });
    }

    /// Turns the screen dark and waits until it is.
    ///
    /// # Errors
    ///
    /// Fails when the runtime cancels the worker before the screen is dark.
    pub async fn shutdown(self) -> io::Result<()> {
        drop(self.wanted);
        self.worker.await.map_err(io::Error::other)
    }
}

/// Watches one panel. Each [`Self::update`] blocks while the panel is set up,
/// about 300 ms, or drawn, up to 180 ms.
struct Monitor<P, B: Backlight, O> {
    open: O,
    panel: Option<P>,
    light: Light<B>,
    /// What the panel shows; `None` while it has to be set up first.
    shown: Option<Presentation>,
    /// When to look after the panel next, if nothing else happens.
    due: Instant,
    recovery: RecoveryTuning,
    backoff: Backoff,
}

impl<P, B, O> Monitor<P, B, O>
where
    P: Panel,
    B: Backlight,
    O: FnMut() -> Result<P, DisplayError>,
{
    const fn new(open: O, backlight: B, recovery: RecoveryTuning, now: Instant) -> Self {
        Self {
            open,
            panel: None,
            light: Light::new(backlight),
            shown: None,
            due: now,
            recovery,
            backoff: Backoff::new(recovery.retry_delay, recovery.longest_retry_delay),
        }
    }

    fn update(&mut self, wanted: &Presentation, now: Instant) {
        if self.shown.is_none() && now < self.due {
            return;
        }
        if let Err(error) = self.try_update(wanted, now) {
            self.fail(&error, now);
        }
    }

    fn try_update(&mut self, wanted: &Presentation, now: Instant) -> Result<(), DisplayError> {
        if self.shown.is_some() && now >= self.due {
            self.check(now)?;
        }
        if self.shown.as_ref() != Some(wanted) {
            self.present(wanted, now)?;
        }
        // Only now is there a picture to light.
        self.light.set(wanted.backlight);
        Ok(())
    }

    /// Finds out whether the panel still has its settings. If not, it is set up
    /// again at once. If so, a part of the picture is sent again, because wrong
    /// pixels do not show in the settings.
    fn check(&mut self, now: Instant) -> Result<(), DisplayError> {
        let Some(panel) = &mut self.panel else {
            return Ok(());
        };
        let interval = self.recovery.check_interval;
        if panel.is_healthy()? {
            panel.refresh()?;
            self.backoff.reset();
            self.due = now + interval;
            return Ok(());
        }
        // The picture may be fine and only the answer lost. The light therefore
        // stays on, and each further mismatch is acted on later than the last.
        if self.backoff.is_fresh() {
            logger::warn!("the screen lost its settings; setting it up again");
        }
        self.shown = None;
        self.due = now + interval.max(self.backoff.after_failure());
        Ok(())
    }

    fn present(&mut self, wanted: &Presentation, now: Instant) -> Result<(), DisplayError> {
        let panel = match &mut self.panel {
            Some(panel) => panel,
            missing => missing.insert((self.open)()?),
        };
        if self.shown.is_none() {
            panel.initialize()?;
            self.due = self.due.max(now + self.recovery.check_interval);
        }
        panel.set_orientation(wanted.orientation)?;
        let Ok(()) = draw(&wanted.view, panel);
        panel.flush()?;
        self.shown = Some(wanted.clone());
        Ok(())
    }

    fn fail(&mut self, error: &DisplayError, now: Instant) {
        // One line for each outage; the retries after it would repeat it.
        if self.backoff.is_fresh() {
            logger::error!("{error}; setting the screen up again until it works");
        }
        // The panel may show noise or an old picture; neither may be trusted.
        self.light.set(0);
        self.shown = None;
        self.due = now + self.backoff.after_failure();
    }
}

/// The backlight as last set. Dropping it leaves the screen dark.
struct Light<B: Backlight> {
    backlight: B,
    /// `None` while the light is not known to follow.
    percent: Option<u8>,
    failing: bool,
}

impl<B: Backlight> Light<B> {
    const fn new(backlight: B) -> Self {
        Self {
            backlight,
            percent: None,
            failing: false,
        }
    }

    /// Sets the light unless it already is at `percent`. A light that cannot be
    /// set is tried again by the next update.
    fn set(&mut self, percent: u8) {
        if self.percent == Some(percent) {
            return;
        }
        let set = self.backlight.set(percent);
        self.percent = set.is_ok().then_some(percent);
        if let Err(error) = &set
            && !self.failing
        {
            logger::warn!("screen backlight: {error}");
        }
        self.failing = set.is_err();
    }
}

impl<B: Backlight> Drop for Light<B> {
    fn drop(&mut self) {
        self.set(0);
    }
}

#[cfg(test)]
mod tests {
    use std::{
        convert::Infallible,
        sync::{Arc, Mutex, MutexGuard},
        time::Duration,
    };

    use embedded_graphics::{
        Pixel,
        draw_target::DrawTarget,
        geometry::{OriginDimensions, Size},
        pixelcolor::Rgb565,
    };

    use super::*;
    use crate::ui::Body;

    const RECOVERY: RecoveryTuning = RecoveryTuning {
        check_interval: Duration::from_secs(2),
        retry_delay: Duration::from_secs(1),
        longest_retry_delay: Duration::from_secs(8),
    };

    #[derive(Clone, Copy, Debug, Eq, PartialEq)]
    enum Step {
        Open,
        Initialize,
        Turn(Orientation),
        Flush,
        Check,
        Refresh,
        Light(u8),
    }

    #[derive(Clone, Copy, Debug, Eq, PartialEq)]
    enum Fault {
        Absent,
        BusDown,
        Unhealthy,
        LightDown,
    }

    #[derive(Default)]
    struct Script {
        steps: Vec<Step>,
        fault: Option<Fault>,
    }

    #[derive(Clone, Default)]
    struct FakeScreen(Arc<Mutex<Script>>);

    impl FakeScreen {
        fn script(&self) -> MutexGuard<'_, Script> {
            self.0.lock().unwrap()
        }

        fn take(&self) -> Vec<Step> {
            std::mem::take(&mut self.script().steps)
        }

        fn step(&self, step: Step) -> Result<(), DisplayError> {
            let mut script = self.script();
            script.steps.push(step);
            if script.fault == Some(Fault::BusDown) {
                return Err(DisplayError::Bus("down".to_owned()));
            }
            Ok(())
        }

        fn open(&self) -> Result<Self, DisplayError> {
            self.script().steps.push(Step::Open);
            if self.script().fault == Some(Fault::Absent) {
                return Err(DisplayError::Bus("no such device".to_owned()));
            }
            Ok(self.clone())
        }
    }

    impl OriginDimensions for FakeScreen {
        fn size(&self) -> Size {
            Size::new(320, 480)
        }
    }

    impl DrawTarget for FakeScreen {
        type Color = Rgb565;
        type Error = Infallible;

        fn draw_iter<I>(&mut self, _: I) -> Result<(), Infallible>
        where
            I: IntoIterator<Item = Pixel<Rgb565>>,
        {
            Ok(())
        }
    }

    impl Panel for FakeScreen {
        fn initialize(&mut self) -> Result<(), DisplayError> {
            self.step(Step::Initialize)
        }

        fn set_orientation(&mut self, orientation: Orientation) -> Result<(), DisplayError> {
            self.step(Step::Turn(orientation))
        }

        fn flush(&mut self) -> Result<(), DisplayError> {
            self.step(Step::Flush)
        }

        fn is_healthy(&mut self) -> Result<bool, DisplayError> {
            self.step(Step::Check)?;
            Ok(self.script().fault != Some(Fault::Unhealthy))
        }

        fn refresh(&mut self) -> Result<(), DisplayError> {
            self.step(Step::Refresh)
        }
    }

    impl Backlight for FakeScreen {
        fn set(&mut self, percent: u8) -> io::Result<()> {
            let mut script = self.script();
            script.steps.push(Step::Light(percent));
            if script.fault == Some(Fault::LightDown) {
                return Err(io::Error::other("no light"));
            }
            Ok(())
        }
    }

    fn presentation(title: &'static str) -> Presentation {
        Presentation {
            view: View {
                title,
                notice: None,
                body: Body::Message {
                    lines: Vec::new(),
                    cancel: false,
                },
                pressed: None,
            },
            orientation: Orientation::FacingWhite,
            backlight: 60,
        }
    }

    type FakeMonitor = Monitor<FakeScreen, FakeScreen, Box<dyn FnMut() -> Opened + Send>>;
    type Opened = Result<FakeScreen, DisplayError>;

    /// A monitor and a clock that starts with it.
    fn monitor(screen: &FakeScreen) -> (FakeMonitor, impl Fn(u64) -> Instant + use<>) {
        let start = Instant::now();
        let panel = screen.clone();
        let open: Box<dyn FnMut() -> Opened + Send> = Box::new(move || panel.open());
        (
            Monitor::new(open, screen.clone(), RECOVERY, start),
            move |millis| start + Duration::from_millis(millis),
        )
    }

    const WHITE: Step = Step::Turn(Orientation::FacingWhite);

    #[tokio::test]
    async fn the_light_goes_on_only_once_the_picture_is_there() {
        let screen = FakeScreen::default();
        let (mut monitor, at) = monitor(&screen);
        monitor.update(&presentation("Menu"), at(0));
        assert_eq!(
            screen.take(),
            [
                Step::Open,
                Step::Initialize,
                WHITE,
                Step::Flush,
                Step::Light(60)
            ]
        );
        monitor.update(&presentation("Menu"), at(10));
        assert_eq!(screen.take(), [], "nothing changed");
        monitor.update(&presentation("Other"), at(20));
        assert_eq!(screen.take(), [WHITE, Step::Flush]);
        drop(monitor);
        assert_eq!(screen.take(), [Step::Light(0)], "dark at the end");
    }

    #[tokio::test]
    async fn turning_or_dimming_the_screen_needs_no_setup() {
        let screen = FakeScreen::default();
        let (mut monitor, at) = monitor(&screen);
        let mut wanted = presentation("Menu");
        monitor.update(&wanted, at(0));
        screen.take();
        wanted.orientation = Orientation::FacingBlack;
        monitor.update(&wanted, at(10));
        assert_eq!(
            screen.take(),
            [Step::Turn(Orientation::FacingBlack), Step::Flush]
        );
        wanted.backlight = 20;
        monitor.update(&wanted, at(20));
        assert_eq!(screen.take().last(), Some(&Step::Light(20)));
    }

    #[tokio::test]
    async fn a_healthy_panel_is_checked_and_refreshed_at_the_interval() {
        let screen = FakeScreen::default();
        let (mut monitor, at) = monitor(&screen);
        let wanted = presentation("Menu");
        monitor.update(&wanted, at(0));
        screen.take();
        for (millis, expected) in [
            (1999, vec![]),
            (2000, vec![Step::Check, Step::Refresh]),
            (3999, vec![]),
            (4000, vec![Step::Check, Step::Refresh]),
        ] {
            monitor.update(&wanted, at(millis));
            assert_eq!(screen.take(), expected, "after {millis} ms");
        }
        assert_eq!(monitor.due, at(6000));
    }

    #[tokio::test]
    async fn a_panel_that_lost_its_settings_is_set_up_again_at_once() {
        let screen = FakeScreen::default();
        let (mut monitor, at) = monitor(&screen);
        let wanted = presentation("Menu");
        monitor.update(&wanted, at(0));
        screen.take();
        screen.script().fault = Some(Fault::Unhealthy);
        monitor.update(&wanted, at(2000));
        assert_eq!(
            screen.take(),
            [Step::Check, Step::Initialize, WHITE, Step::Flush],
            "the light stays on"
        );
    }

    #[tokio::test]
    async fn a_panel_that_never_reads_back_right_is_set_up_less_and_less_often() {
        let screen = FakeScreen::default();
        let (mut monitor, at) = monitor(&screen);
        let wanted = presentation("Menu");
        monitor.update(&wanted, at(0));
        screen.script().fault = Some(Fault::Unhealthy);
        let mut setups = Vec::new();
        for millis in (100..40_000).step_by(100) {
            screen.take();
            monitor.update(&wanted, at(millis));
            let steps = screen.take();
            assert!(!steps.contains(&Step::Light(0)), "the picture may be fine");
            if steps.contains(&Step::Initialize) {
                setups.push(millis);
            }
        }
        assert_eq!(setups, [2000, 4000, 6000, 10_000, 18_000, 26_000, 34_000]);
    }

    #[tokio::test]
    async fn a_panel_that_never_answers_is_retried_in_the_dark() {
        let screen = FakeScreen::default();
        let (mut monitor, at) = monitor(&screen);
        screen.script().fault = Some(Fault::Absent);
        let mut attempts = Vec::new();
        for millis in (0..30_000).step_by(100) {
            // New content does not hurry the retry.
            let wanted = presentation(if millis % 200 == 0 { "A" } else { "B" });
            monitor.update(&wanted, at(millis));
            if screen.take().contains(&Step::Open) {
                attempts.push(millis);
            }
        }
        assert_eq!(attempts, [0, 1000, 3000, 7000, 15_000, 23_000]);

        screen.script().fault = None;
        monitor.update(&presentation("Menu"), at(31_000));
        assert_eq!(screen.take().last(), Some(&Step::Light(60)));
    }

    #[tokio::test]
    async fn a_bus_failure_goes_dark_and_a_later_success_shows_the_latest_view() {
        let screen = FakeScreen::default();
        let (mut monitor, at) = monitor(&screen);
        monitor.update(&presentation("Menu"), at(0));
        screen.take();
        screen.script().fault = Some(Fault::BusDown);
        monitor.update(&presentation("Other"), at(100));
        assert_eq!(screen.take(), [WHITE, Step::Light(0)]);

        screen.script().fault = None;
        monitor.update(&presentation("Latest"), at(1100));
        assert_eq!(
            screen.take(),
            [Step::Initialize, WHITE, Step::Flush, Step::Light(60)]
        );
        assert_eq!(monitor.shown, Some(presentation("Latest")));
        assert!(!monitor.backoff.is_fresh(), "not proven yet");
        monitor.update(&presentation("Latest"), at(3100));
        assert!(monitor.backoff.is_fresh());
    }

    #[tokio::test]
    async fn a_missing_backlight_does_not_stop_the_drawing() {
        let screen = FakeScreen::default();
        let (mut monitor, at) = monitor(&screen);
        screen.script().fault = Some(Fault::LightDown);
        monitor.update(&presentation("Menu"), at(0));
        assert!(monitor.shown.is_some());
        screen.take();
        screen.script().fault = None;
        monitor.update(&presentation("Menu"), at(2000));
        assert_eq!(screen.take(), [Step::Check, Step::Refresh, Step::Light(60)]);
    }

    #[tokio::test]
    async fn the_worker_draws_retries_and_ends_dark() {
        let screen = FakeScreen::default();
        screen.script().fault = Some(Fault::Absent);
        let panel = screen.clone();
        let quick = RecoveryTuning {
            retry_delay: Duration::from_millis(5),
            ..RECOVERY
        };
        let worker = Screen::start(
            move || panel.open(),
            screen.clone(),
            presentation("First"),
            quick,
        )
        .unwrap();
        tokio::time::sleep(Duration::from_millis(30)).await;
        screen.script().fault = None;
        worker.show(presentation("Second"));

        let mut lit = false;
        for _ in 0..500 {
            tokio::time::sleep(Duration::from_millis(5)).await;
            if screen.script().steps.contains(&Step::Light(60)) {
                lit = true;
                break;
            }
        }
        assert!(lit, "the screen should come up");
        worker.shutdown().await.unwrap();
        assert_eq!(screen.take().last(), Some(&Step::Light(0)));
    }

    #[test]
    fn starting_without_a_runtime_is_an_error() {
        let screen = FakeScreen::default();
        let panel = screen.clone();
        let started = Screen::start(
            move || panel.open(),
            screen,
            presentation("First"),
            RECOVERY,
        );
        assert!(started.is_err());
    }
}
