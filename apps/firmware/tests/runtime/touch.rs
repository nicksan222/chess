//! From a finger on the glass to the menu.

use std::{
    sync::{
        Arc,
        atomic::{AtomicBool, Ordering},
    },
    time::Duration,
};

use chess::Square;
use embedded_graphics::geometry::Point;
use firmware::{
    hardware::{
        HardwareEvent, PieceEvent,
        touch::{Touch, TouchError, TouchPanel, TouchReader},
    },
    harness::FirmwareHarness,
    modules::{Config, Request, connection, play},
    runtime::Firmware,
    system::Supervisor,
    tuning::{RecoveryTuning, TouchTuning},
    ui::{Body, Notice, Target},
};

use crate::{
    Navigator,
    navigator::{self, BACK, row},
    shows,
};

const LOCAL_GAME: Request = Request::Play(play::Request::LocalGame);

fn finger(point: Point) -> HardwareEvent {
    HardwareEvent::Touch(Some(Touch::Finger(point)))
}

const LIFTED: HardwareEvent = HardwareEvent::Touch(None);

#[tokio::test]
async fn a_new_firmware_waits_in_the_main_menu() {
    let firmware = FirmwareHarness::start().unwrap();
    let snapshot = firmware.snapshot();
    assert_eq!(snapshot.processed_events, 0);
    assert_eq!(snapshot.last_event, None);
    assert_eq!(snapshot.view.title, "Main Menu");
    assert_eq!(snapshot.view.pressed, None);
    assert!(matches!(snapshot.view.body, Body::Menu { back: false, .. }));
    assert_eq!(snapshot.requested_action, None);
    firmware.shutdown().await.unwrap();
}

#[tokio::test]
async fn taps_walk_through_the_real_menu() {
    let mut panel = Navigator::start();
    let opened = panel.tap(row(0)).await;
    assert_eq!(opened.view.title, "Play");
    assert_eq!(opened.requested_action, None);

    let requested = panel.tap(row(0)).await;
    assert_eq!(requested.view.title, "Play");
    assert_eq!(requested.requested_action, Some(LOCAL_GAME));

    let closed = panel.tap(BACK).await;
    assert_eq!(closed.view.title, "Main Menu");
    assert_eq!(closed.requested_action, None);
    panel.firmware.shutdown().await.unwrap();
}

#[tokio::test]
async fn every_request_of_the_menu_can_be_reached_by_tapping() {
    let mut panel = Navigator::start();
    for request in navigator::every_request() {
        let reported = panel.firmware.snapshot().reported_events;
        let snapshot = panel.open(request).await;
        assert_eq!(snapshot.requested_action, Some(request));
        // Its report may turn the screen or free the menu for the next request.
        panel
            .firmware
            .until(|snapshot| snapshot.reported_events > reported && snapshot.blocking.is_none())
            .await
            .unwrap();
    }
    panel.firmware.shutdown().await.unwrap();
}

#[tokio::test]
async fn the_row_acts_when_the_finger_lifts_and_is_highlighted_before() {
    let mut firmware = FirmwareHarness::start().unwrap();
    let down = firmware.trigger(finger(row(1))).await.unwrap();
    assert_eq!(down.view.title, "Main Menu");
    assert_eq!(down.view.pressed, Some(Target::Row(1)));

    let lifted = firmware.trigger(LIFTED).await.unwrap();
    assert_eq!(lifted.view.title, "Connection");
    assert_eq!(lifted.view.pressed, None);
    firmware.shutdown().await.unwrap();
}

#[tokio::test]
async fn a_finger_that_leaves_the_row_or_is_joined_by_another_does_nothing() {
    let elsewhere = [
        Touch::Finger(row(2)),
        Touch::Finger(BACK),
        Touch::Finger(Point::new(160, 142)),
        Touch::Unclear,
    ];
    let mut firmware = FirmwareHarness::start().unwrap();
    for second in elsewhere {
        firmware.trigger(finger(row(1))).await.unwrap();
        let left = firmware
            .trigger(HardwareEvent::Touch(Some(second)))
            .await
            .unwrap();
        assert_eq!(left.view.pressed, None, "{second:?}");
        // Coming back does not revive the tap.
        firmware.trigger(finger(row(1))).await.unwrap();
        let lifted = firmware.trigger(LIFTED).await.unwrap();
        assert_eq!(lifted.view.title, "Main Menu", "{second:?}");
        assert_eq!(lifted.requested_action, None, "{second:?}");
    }
    firmware.shutdown().await.unwrap();
}

#[tokio::test]
async fn places_without_a_meaning_never_act() {
    let mut panel = Navigator::start();
    let nowhere = [
        BACK,                 // The main menu has nothing above it.
        Point::new(200, 36),  // The title.
        Point::new(160, 73),  // The gap above the first row.
        Point::new(160, 142), // The gap between two rows.
        row(5),               // The main menu has five entries.
    ];
    for point in nowhere {
        let snapshot = panel.tap(point).await;
        assert_eq!(snapshot.view.title, "Main Menu", "{point}");
        assert_eq!(snapshot.view.pressed, None, "{point}");
        assert_eq!(snapshot.requested_action, None, "{point}");
    }
    panel.firmware.shutdown().await.unwrap();
}

#[tokio::test]
async fn a_request_is_reported_by_exactly_one_snapshot() {
    let mut panel = Navigator::start();
    let scan = Request::Connection(connection::Request::ScanWifi);
    let requested = panel.open(scan).await;
    assert_eq!(requested.requested_action, Some(scan));

    let next = panel
        .firmware
        .trigger(PieceEvent::Removed(Square::A1))
        .await
        .unwrap();
    assert_eq!(next.requested_action, None);
    assert_eq!(next.view.title, requested.view.title);
    panel.firmware.shutdown().await.unwrap();
}

#[tokio::test]
async fn firmware_instances_are_isolated_and_restart_cleanly() {
    let mut first = FirmwareHarness::start().unwrap();
    let second = FirmwareHarness::start().unwrap();
    first.tap(row(0)).await.unwrap();
    assert_eq!(second.snapshot().processed_events, 0);
    first.shutdown().await.unwrap();
    second.shutdown().await.unwrap();
    let restarted = FirmwareHarness::start().unwrap();
    assert_eq!(restarted.snapshot().view.title, "Main Menu");
    restarted.shutdown().await.unwrap();
}

/// A controller that nobody touches, and that answers while this is true.
#[derive(Clone)]
struct Controller(Arc<AtomicBool>);

impl Controller {
    fn answer<T>(&self, value: T) -> Result<T, TouchError> {
        if self.0.load(Ordering::SeqCst) {
            Ok(value)
        } else {
            Err(TouchError::Bus("no answer".to_owned()))
        }
    }
}

impl TouchReader for Controller {
    fn restart(&mut self) -> Result<(), TouchError> {
        self.answer(())
    }

    fn read(&mut self) -> Result<Option<Touch>, TouchError> {
        self.answer(None)
    }

    fn check(&mut self) -> Result<(), TouchError> {
        self.answer(())
    }
}

#[tokio::test]
async fn a_controller_that_does_not_answer_is_shown_until_it_does() {
    let answering = Arc::new(AtomicBool::new(false));
    let controller = Controller(Arc::clone(&answering));
    let mut firmware = Firmware::start(&Config::offline(), Supervisor::default()).unwrap();
    let recovery = RecoveryTuning {
        retry_delay: Duration::from_millis(10),
        ..RecoveryTuning::DEFAULT
    };
    let _panel = TouchPanel::start(
        move || Ok(controller.clone()),
        &firmware.events(),
        TouchTuning::DEFAULT,
        recovery,
    )
    .unwrap();
    let warning = Some(Notice::Warning("Touch not working".to_owned()));
    shows(&mut firmware, warning.clone()).await;

    answering.store(true, Ordering::SeqCst);
    shows(&mut firmware, None).await;
    answering.store(false, Ordering::SeqCst);
    shows(&mut firmware, warning).await;
    firmware.shutdown().await.unwrap();
}
