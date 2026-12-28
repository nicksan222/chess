//! Every kind of screen the product shows, compared pixel by pixel with a
//! picture a person has looked at.
//!
//! After an intended change, run this package's tests with
//! `rewrite_the_screenshots -- --ignored`, then look at every changed picture.

use std::{net::TcpListener, path::PathBuf};

use embedded_graphics::{geometry::Point, pixelcolor::Rgb565, prelude::*};
use embedded_graphics_simulator::{OutputSettings, SimulatorDisplay};
use firmware::{
    hardware::{HardwareEvent, supply::Supply, touch::Touch},
    harness::FirmwareHarness,
    modules::{
        Config, ModuleEvent, Phase,
        device::{self, Device, Power},
        firmware::{Error, Status, Updates},
    },
    ui::{View, draw},
};

fn picture(view: &View) -> SimulatorDisplay<Rgb565> {
    let mut display = SimulatorDisplay::new(Size::new(320, 480));
    draw(view, &mut display).unwrap();
    display
}

fn path(name: &str) -> PathBuf {
    PathBuf::from(env!("CARGO_MANIFEST_DIR"))
        .join("tests/display/screenshots")
        .join(format!("{name}.png"))
}

/// Whether `view` looks exactly like the stored picture of this name.
fn matches(name: &str, view: &View) -> bool {
    let stored = SimulatorDisplay::load_png(path(name))
        .unwrap_or_else(|error| panic!("{}: {error}", path(name).display()));
    stored.size() == picture(view).size() && picture(view).diff(&stored).is_none()
}

/// The middle of the row with this index.
const fn row(index: i32) -> Point {
    Point::new(160, 108 + 68 * index)
}

/// How to bring a screen up.
struct Scene {
    /// The name of its screenshot.
    name: &'static str,
    /// The rows to tap one after the other, starting in the main menu.
    path: &'static [i32],
    /// What happens after that.
    then: Option<Happening>,
}

enum Happening {
    Event(HardwareEvent),
    Report(ModuleEvent),
}

fn finger(point: Point) -> Happening {
    Happening::Event(HardwareEvent::Touch(Some(Touch::Finger(point))))
}

fn checked(status: Status) -> Happening {
    Happening::Report(ModuleEvent::new::<Updates>(None, Phase::Finished, status))
}

fn device(power: Power) -> Happening {
    let status = device::Status {
        power,
        ..device::Status::default()
    };
    Happening::Report(ModuleEvent::new::<Device>(None, Phase::Progress, status))
}

fn scenes() -> Vec<Scene> {
    let scene = |name, path, then| Scene { name, path, then };
    let offline = Error::Offline {
        host: "example.invalid".to_owned(),
    };
    vec![
        scene("main-menu", &[], None),
        scene("row-pressed", &[], Some(finger(row(1)))),
        scene("connection", &[1], None),
        scene("back-pressed", &[1], Some(finger(Point::new(36, 36)))),
        scene("update-current", &[3], Some(checked(Status::UpToDate))),
        scene(
            "update-failed",
            &[3],
            Some(checked(Status::Failed(offline))),
        ),
        scene("checking-for-updates", &[3, 0], None),
        scene("cancel-pressed", &[3, 0], Some(finger(row(5)))),
        scene("settings", &[4], None),
        scene("shut-down-question", &[4, 2], None),
        scene(
            "shut-down-failed",
            &[4, 2],
            Some(device(Power::ShutdownFailed)),
        ),
        scene("shutting-down", &[4, 2], Some(device(Power::ShuttingDown))),
        scene(
            "weak-supply",
            &[4],
            Some(Happening::Event(Supply::Weak.into())),
        ),
    ]
}

/// Plays the scene on firmware that reaches nothing outside this process.
async fn play(scene: Scene) -> View {
    // Accepts update checks but never answers, so they stay in flight.
    let feed = TcpListener::bind("127.0.0.1:0").unwrap();
    let config = Config {
        firmware: Some(format!("http://{}/", feed.local_addr().unwrap())),
        ..Config::offline()
    };
    let mut firmware = FirmwareHarness::with_config(&config).unwrap();
    for &index in scene.path {
        firmware.tap(row(index)).await.unwrap();
    }
    match scene.then {
        Some(Happening::Event(event)) => firmware.trigger(event).await.unwrap(),
        Some(Happening::Report(report)) => firmware.report(report).await.unwrap(),
        None => firmware.snapshot(),
    }
    .view
}

#[tokio::test]
async fn every_screen_looks_like_its_screenshot() {
    let mut different = Vec::new();
    for scene in scenes() {
        let name = scene.name;
        if !matches(name, &play(scene).await) {
            different.push(name);
        }
    }
    assert_eq!(different, <[&str; 0]>::default());
}

#[tokio::test]
async fn a_single_changed_value_is_noticed() {
    let mut firmware = FirmwareHarness::start().unwrap();
    let settings = firmware.tap(row(4)).await.unwrap();
    assert!(matches("settings", &settings.view));
    firmware.tap(row(0)).await.unwrap();
    let dimmed = firmware
        .until(|snapshot| snapshot.reported_events > 0)
        .await
        .unwrap();
    assert!(!matches("settings", &dimmed.view));
}

#[tokio::test]
#[ignore = "replaces the stored screenshots; look at every changed one"]
async fn rewrite_the_screenshots() {
    for scene in scenes() {
        let name = scene.name;
        picture(&play(scene).await)
            .to_rgb_output_image(&OutputSettings::default())
            .save_png(path(name))
            .unwrap();
    }
}
