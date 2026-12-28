//! The state on the screen and the LEDs, whatever happens to either.

use std::{
    convert::Infallible,
    io,
    sync::{
        Arc, Mutex, MutexGuard,
        atomic::{AtomicUsize, Ordering},
    },
    time::Duration,
};

use chess::Square;
use embedded_graphics::{
    Pixel,
    draw_target::DrawTarget,
    geometry::{OriginDimensions, Point, Size},
    pixelcolor::Rgb565,
};
use embedded_graphics_simulator::SimulatorDisplay;
use firmware::{
    hardware::{
        HardwareEvent, PieceEvent,
        backlight::Backlight,
        display::{DisplayError, Panel},
        leds::{Chain, LedError},
        orientation::Orientation,
        touch::Touch,
    },
    modules::{Config, device},
    outputs::{Devices, Outputs},
    runtime::{Firmware, Snapshot},
    system::Supervisor,
    tuning::Tuning,
    ui::draw,
};
use tokio::time::Instant;

use crate::navigator::row;

const SCREEN: Size = Size::new(320, 480);

/// What the player sees.
#[derive(Clone)]
struct Seen {
    picture: Option<SimulatorDisplay<Rgb565>>,
    orientation: Orientation,
    backlight: u8,
}

/// The screen module: a panel and its light.
#[derive(Clone)]
struct FakeScreen {
    seen: Arc<Mutex<Seen>>,
    drawn: SimulatorDisplay<Rgb565>,
}

impl FakeScreen {
    fn new() -> Self {
        Self {
            seen: Arc::new(Mutex::new(Seen {
                picture: None,
                orientation: Orientation::default(),
                backlight: 0,
            })),
            drawn: SimulatorDisplay::new(SCREEN),
        }
    }

    fn seen(&self) -> MutexGuard<'_, Seen> {
        self.seen.lock().unwrap()
    }

    /// Waits until the lit screen shows `snapshot` the way the player set it.
    async fn shows(&self, snapshot: &Snapshot) {
        let wanted = snapshot.presentation();
        let mut picture = SimulatorDisplay::new(SCREEN);
        draw(&wanted.view, &mut picture).unwrap();
        for _ in 0..500 {
            tokio::time::sleep(Duration::from_millis(5)).await;
            let seen = self.seen().clone();
            let drawn = seen
                .picture
                .is_some_and(|seen| seen.diff(&picture).is_none());
            if drawn && seen.orientation == wanted.orientation && seen.backlight == wanted.backlight
            {
                return;
            }
        }
        panic!("the screen never showed {wanted:?}");
    }
}

impl DrawTarget for FakeScreen {
    type Color = Rgb565;
    type Error = Infallible;

    fn draw_iter<I>(&mut self, pixels: I) -> Result<(), Infallible>
    where
        I: IntoIterator<Item = Pixel<Rgb565>>,
    {
        self.drawn.draw_iter(pixels)
    }
}

impl OriginDimensions for FakeScreen {
    fn size(&self) -> Size {
        SCREEN
    }
}

impl Panel for FakeScreen {
    fn initialize(&mut self) -> Result<(), DisplayError> {
        Ok(())
    }

    fn set_orientation(&mut self, orientation: Orientation) -> Result<(), DisplayError> {
        self.seen().orientation = orientation;
        Ok(())
    }

    fn flush(&mut self) -> Result<(), DisplayError> {
        self.seen().picture = Some(self.drawn.clone());
        Ok(())
    }

    fn is_healthy(&mut self) -> Result<bool, DisplayError> {
        Ok(true)
    }

    fn refresh(&mut self) -> Result<(), DisplayError> {
        Ok(())
    }
}

impl Backlight for FakeScreen {
    fn set(&mut self, percent: u8) -> io::Result<()> {
        self.seen().backlight = percent;
        Ok(())
    }
}

/// The chain of a board whose LEDs were never lit.
enum NeverLit {}

impl Chain for NeverLit {
    fn show(&mut self, _: &[u8], _: Instant) -> Result<(), LedError> {
        match *self {}
    }

    fn check(&mut self, _: Instant) -> Result<bool, LedError> {
        match *self {}
    }

    fn switch_off(&mut self) -> Result<(), LedError> {
        match *self {}
    }
}

fn start_firmware() -> Firmware {
    Firmware::start(&Config::offline(), Supervisor::default()).unwrap()
}

/// Starts the outputs on `screen`, counting how often the LEDs are asked for.
fn start_outputs(firmware: &Firmware, screen: &FakeScreen) -> (Outputs, Arc<AtomicUsize>) {
    let lit = Arc::new(AtomicUsize::new(0));
    let (panel, count) = (screen.clone(), Arc::clone(&lit));
    let devices = Devices {
        panel: move || Ok(panel.clone()),
        backlight: screen.clone(),
        leds: move || {
            count.fetch_add(1, Ordering::SeqCst);
            Err::<NeverLit, _>(LedError::Fault)
        },
    };
    let outputs = Outputs::start(firmware, devices, &Tuning::DEFAULT).unwrap();
    (outputs, lit)
}

/// Sends the events and waits until the firmware has handled them.
async fn send(firmware: &mut Firmware, events: &[HardwareEvent]) -> Snapshot {
    let before = firmware.snapshot().processed_events;
    for &event in events {
        firmware.events().emit(event).unwrap();
    }
    let count = u64::try_from(events.len()).unwrap();
    firmware.after(before + count - 1).await.unwrap()
}

fn tap(point: Point) -> [HardwareEvent; 2] {
    [Some(Touch::Finger(point)), None].map(HardwareEvent::Touch)
}

#[tokio::test]
async fn the_screen_follows_the_finger_and_ends_dark() {
    let mut firmware = start_firmware();
    let screen = FakeScreen::new();
    let (outputs, lit) = start_outputs(&firmware, &screen);
    screen.shows(&firmware.snapshot()).await;

    let [down, up] = tap(row(4));
    let held = send(&mut firmware, &[down]).await;
    assert!(held.view.pressed.is_some());
    screen.shows(&held).await;
    let settings = send(&mut firmware, &[up]).await;
    assert_eq!(settings.view.title, "Settings");
    screen.shows(&settings).await;

    outputs.shutdown().await.unwrap();
    assert_eq!(screen.seen().backlight, 0);
    assert_eq!(lit.load(Ordering::SeqCst), 0, "nothing lights the LEDs");
    firmware.shutdown().await.unwrap();
}

#[tokio::test]
async fn brightness_and_direction_reach_the_screen() {
    let mut firmware = start_firmware();
    let screen = FakeScreen::new();
    let (_outputs, _) = start_outputs(&firmware, &screen);
    send(&mut firmware, &tap(row(4))).await;
    send(&mut firmware, &tap(row(0))).await;
    send(&mut firmware, &tap(row(1))).await;
    let changed = firmware
        .until(|snapshot| {
            let preferences = snapshot.modules.device.preferences;
            preferences.orientation == Orientation::FacingBlack
                && preferences.brightness == device::Brightness::Low
        })
        .await
        .unwrap();
    screen.shows(&changed).await;
}

#[tokio::test]
async fn a_board_without_a_screen_still_follows_its_pieces() {
    let mut firmware = start_firmware();
    let dead = || Err::<FakeScreen, _>(DisplayError::Bus("no answer".to_owned()));
    let screen = FakeScreen::new();
    let devices = Devices {
        panel: dead,
        backlight: screen.clone(),
        leds: || Err::<NeverLit, _>(LedError::Fault),
    };
    let outputs = Outputs::start(&firmware, devices, &Tuning::DEFAULT).unwrap();
    let placed = send(
        &mut firmware,
        &[HardwareEvent::Piece(PieceEvent::Placed(Square::E4))],
    )
    .await;
    assert!(placed.modules.pieces.is_occupied(Square::E4));
    outputs.shutdown().await.unwrap();
    assert_eq!(screen.seen().backlight, 0);
    firmware.shutdown().await.unwrap();
}

#[tokio::test]
async fn dropping_the_outputs_darkens_the_screen_too() {
    let firmware = start_firmware();
    let screen = FakeScreen::new();
    let (outputs, _) = start_outputs(&firmware, &screen);
    screen.shows(&firmware.snapshot()).await;
    drop(outputs);
    for _ in 0..500 {
        tokio::time::sleep(Duration::from_millis(5)).await;
        if screen.seen().backlight == 0 {
            return;
        }
    }
    panic!("the screen stayed lit");
}

#[test]
fn outputs_need_a_runtime() {
    let runtime = tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()
        .unwrap();
    let firmware = runtime.block_on(async { start_firmware() });
    let screen = FakeScreen::new();
    let panel = screen.clone();
    let devices = Devices {
        panel: move || Ok(panel.clone()),
        backlight: screen,
        leds: || Err::<NeverLit, _>(LedError::Fault),
    };
    assert!(Outputs::start(&firmware, devices, &Tuning::DEFAULT).is_err());
}
