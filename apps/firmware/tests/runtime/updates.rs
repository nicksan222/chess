//! "Check for Updates" through the production menu: a blocking item whose
//! result reaches the snapshot and releases the menu.

use std::{
    io::{Read, Write},
    net::TcpListener,
    sync::{
        Arc,
        atomic::{AtomicUsize, Ordering},
    },
    thread,
};

use firmware::{
    harness::FirmwareHarness,
    modules::{
        Config, Request,
        firmware::{self as fw, Error, Release, Status},
    },
};

use crate::{
    Navigator,
    navigator::{BACK, CANCEL, row},
};

const CHECK: Request = Request::Updates(fw::Request::Check);
const CANCEL_CHECK: Request = Request::Updates(fw::Request::CancelCheck);
const INSTALL: Request = Request::Updates(fw::Request::Install);

/// Serves one canned HTTP response on a local port, counting requests.
fn feed(response: String) -> (Navigator, Arc<AtomicUsize>) {
    let listener = TcpListener::bind("127.0.0.1:0").unwrap();
    let url = format!("http://{}/releases/latest", listener.local_addr().unwrap());
    let requests = Arc::new(AtomicUsize::new(0));
    let served = requests.clone();
    thread::spawn(move || {
        for mut stream in listener.incoming().flatten() {
            // Preflight probes connect without sending a request.
            if stream.read(&mut [0; 4096]).unwrap_or(0) > 0 {
                served.fetch_add(1, Ordering::SeqCst);
                let _ = stream.write_all(response.as_bytes());
            }
        }
    });
    let config = Config {
        firmware: Some(url),
        ..Config::offline()
    };
    let panel = Navigator::new(FirmwareHarness::with_config(&config).unwrap());
    (panel, requests)
}

#[tokio::test]
async fn a_newer_release_reaches_the_snapshot() {
    let body = r#"{"tag_name": "v99.0.0", "html_url": "https://example.invalid/v99.0.0"}"#;
    let (mut panel, _) = feed(format!(
        "HTTP/1.1 200 OK\r\nContent-Length: {}\r\nConnection: close\r\n\r\n{body}",
        body.len()
    ));

    panel.open(CHECK).await;
    let snapshot = panel
        .firmware
        .until(|snapshot| snapshot.blocking.is_none())
        .await
        .unwrap();

    assert_eq!(
        snapshot.modules.firmware,
        Status::Available(Release {
            version: semver::Version::new(99, 0, 0),
            page: "https://example.invalid/v99.0.0".into(),
        })
    );
    panel.firmware.shutdown().await.unwrap();
}

#[tokio::test]
async fn a_running_check_holds_the_screen_until_it_is_cancelled() {
    // Accepts connections but never answers, so the check stays in flight.
    let silent = TcpListener::bind("127.0.0.1:0").unwrap();
    let config = Config {
        firmware: Some(format!(
            "http://{}/releases/latest",
            silent.local_addr().unwrap()
        )),
        ..Config::offline()
    };
    let mut panel = Navigator::new(FirmwareHarness::with_config(&config).unwrap());

    let checking = panel.open(CHECK).await;
    assert_eq!(checking.blocking, Some(CHECK));
    panel
        .firmware
        .until(|snapshot| snapshot.modules.firmware == Status::Checking)
        .await
        .unwrap();
    for elsewhere in [BACK, row(0), row(4)] {
        let blocked = panel.tap(elsewhere).await;
        assert_eq!(blocked.blocking, Some(CHECK), "{elsewhere}");
        assert_eq!(blocked.view, checking.view, "{elsewhere}");
        assert_eq!(blocked.requested_action, None, "{elsewhere}");
    }

    let cancelled = panel.tap(CANCEL).await;
    assert_eq!(cancelled.blocking, None);
    assert_eq!(cancelled.requested_action, Some(CANCEL_CHECK));
    assert_eq!(cancelled.view.title, "Update");
    panel.firmware.shutdown().await.unwrap();
}

#[tokio::test]
async fn a_failed_check_releases_the_menu_and_can_be_retried() {
    let (mut panel, requests) = feed(
        "HTTP/1.1 503 Service Unavailable\r\nContent-Length: 0\r\nConnection: close\r\n\r\n".into(),
    );

    for attempt in 1..=2 {
        panel.open(CHECK).await;
        let failed = panel
            .firmware
            .until(|snapshot| snapshot.blocking.is_none())
            .await
            .unwrap();
        assert_eq!(
            failed.modules.firmware,
            Status::Failed(Error::ServiceDown(503))
        );
        assert_eq!(requests.load(Ordering::SeqCst), attempt);
    }
    // The menu navigates normally again.
    panel.open(INSTALL).await;
    panel.firmware.shutdown().await.unwrap();
}

#[tokio::test]
async fn offline_firmware_reports_disabled_and_stays_navigable() {
    let mut panel = Navigator::start();
    panel.open(CHECK).await;
    let snapshot = panel
        .firmware
        .until(|snapshot| snapshot.blocking.is_none())
        .await
        .unwrap();
    assert_eq!(snapshot.modules.firmware, Status::Disabled);
    panel.open(INSTALL).await;
    panel.firmware.shutdown().await.unwrap();
}

#[tokio::test]
async fn without_internet_the_check_fails_offline_and_releases_the_menu() {
    // `.invalid` never resolves (RFC 6761), as when the device has no internet.
    let config = Config {
        firmware: Some("https://update-check.invalid/releases/latest".into()),
        ..Config::offline()
    };
    let mut panel = Navigator::new(FirmwareHarness::with_config(&config).unwrap());

    panel.open(CHECK).await;
    let snapshot = panel
        .firmware
        .until(|snapshot| snapshot.blocking.is_none())
        .await
        .unwrap();
    assert_eq!(
        snapshot.modules.firmware,
        Status::Failed(Error::Offline {
            host: "update-check.invalid".into()
        })
    );
    panel.open(INSTALL).await;
    panel.firmware.shutdown().await.unwrap();
}
