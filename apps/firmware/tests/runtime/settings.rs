//! The settings menu, the weak-supply warning and shutting down.

use std::{fs, path::PathBuf, time::Duration};

use embedded_graphics::geometry::Point;
use firmware::{
    hardware::{orientation::Orientation, supply::Supply},
    harness::FirmwareHarness,
    modules::{
        Config, Request,
        device::{self, Brightness, Power},
    },
    runtime::Snapshot,
    ui::{Body, Detail, Notice},
};

use crate::{
    Navigator,
    navigator::{BACK, row},
};

const CHANGE_BRIGHTNESS: Request = Request::Device(device::Request::ChangeBrightness);
const TURN_SCREEN: Request = Request::Device(device::Request::TurnScreen);
const SHUT_DOWN: Request = Request::Device(device::Request::ShutDown);

fn details(snapshot: &Snapshot) -> Vec<Detail> {
    let Body::Menu { rows, .. } = &snapshot.view.body else {
        panic!("{:?} is not a menu", snapshot.view);
    };
    rows.iter().map(|row| row.detail).collect()
}

#[tokio::test]
async fn each_tap_on_brightness_goes_one_step_and_shows_it() {
    let mut panel = Navigator::start();
    assert_eq!(panel.firmware.snapshot().presentation().backlight, 100);
    panel.open(CHANGE_BRIGHTNESS).await;
    for (brightness, name) in [
        (Brightness::Low, "Low"),
        (Brightness::Medium, "Medium"),
        (Brightness::High, "High"),
    ] {
        let changed = panel
            .firmware
            .until(|snapshot| snapshot.modules.device.preferences.brightness == brightness)
            .await
            .unwrap();
        assert_eq!(details(&changed)[0], Detail::Value(name));
        assert_eq!(changed.presentation().backlight, brightness.backlight());
        panel.tap(row(0)).await;
    }
    panel.firmware.shutdown().await.unwrap();
}

#[tokio::test]
async fn a_turned_screen_is_touched_the_way_it_is_read() {
    let mut panel = Navigator::start();
    panel.open(TURN_SCREEN).await;
    let turned = panel
        .firmware
        .until(|snapshot| snapshot.presentation().orientation == Orientation::FacingBlack)
        .await
        .unwrap();
    assert_eq!(turned.view.title, "Settings");

    // On the glass, the back area is now in the opposite corner.
    let unmoved = panel.firmware.tap(BACK).await.unwrap();
    assert_eq!(unmoved.view.title, "Settings", "that corner is empty now");
    let main = panel.firmware.tap(Point::new(283, 443)).await.unwrap();
    assert_eq!(main.view.title, "Main Menu");
    let play = panel.firmware.tap(Point::new(159, 371)).await.unwrap();
    assert_eq!(play.view.title, "Play");
    panel.firmware.shutdown().await.unwrap();
}

#[tokio::test]
async fn the_first_picture_after_a_restart_faces_the_same_player() {
    let database = PathBuf::from(env!("CARGO_TARGET_TMPDIR")).join("turned.sqlite3");
    let _ = fs::remove_file(&database);
    let config = Config {
        device: device::Settings {
            storage: Some(database),
            ..device::Settings::default()
        },
        ..Config::offline()
    };
    let mut panel = Navigator::new(FirmwareHarness::with_config(&config).unwrap());
    panel.open(TURN_SCREEN).await;

    // The save runs in the background, so give it time to land.
    for _ in 0..500 {
        tokio::time::sleep(Duration::from_millis(10)).await;
        let restarted = FirmwareHarness::with_config(&config).unwrap();
        let first = restarted.snapshot().presentation();
        if first.orientation == Orientation::FacingBlack {
            return;
        }
    }
    panic!("the restarted firmware starts with the screen turned back");
}

#[tokio::test]
async fn shutting_down_asks_first_and_can_be_left() {
    let mut panel = Navigator::start();
    panel.tap(row(4)).await;
    let question = panel.tap(row(2)).await;
    assert_eq!(question.view.title, "Shut Down?");
    assert_eq!(question.requested_action, None);
    let left = panel.tap(BACK).await;
    assert_eq!(left.view.title, "Settings");
    assert_eq!(left.modules.device.power, Power::On);
    panel.firmware.shutdown().await.unwrap();
}

#[tokio::test]
async fn a_shutdown_that_fails_says_so_and_leaves_the_device_usable() {
    // Offline firmware has nobody who could switch the system off.
    let mut panel = Navigator::start();
    let asked = panel.open(SHUT_DOWN).await;
    assert_eq!(asked.requested_action, Some(SHUT_DOWN));
    let failed = panel
        .firmware
        .until(|snapshot| snapshot.modules.device.power == Power::ShutdownFailed)
        .await
        .unwrap();
    assert_eq!(
        failed.view.notice,
        Some(Notice::Warning("Shutdown failed".to_owned()))
    );
    panel.tap(BACK).await;
    assert_eq!(panel.title(), "Settings");
    panel.firmware.shutdown().await.unwrap();
}

#[tokio::test]
async fn a_weak_supply_is_shown_for_as_long_as_it_lasts() {
    let mut firmware = FirmwareHarness::start().unwrap();
    let weak = firmware.trigger(Supply::Weak).await.unwrap();
    assert_eq!(weak.health.supply, Supply::Weak);
    assert_eq!(
        weak.view.notice,
        Some(Notice::Warning("Weak supply".to_owned()))
    );
    let good = firmware.trigger(Supply::Good).await.unwrap();
    assert_eq!(good.health.supply, Supply::Good);
    assert_eq!(good.view.notice, None);
    firmware.shutdown().await.unwrap();
}
