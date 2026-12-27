//! Fast, Docker-free tests of the production runtime with injected hardware.

#![allow(
    clippy::unwrap_used,
    clippy::expect_used,
    clippy::panic,
    reason = "integration-test helpers panic to report a failure"
)]

mod hall;
mod modules;
mod navigator;
mod outputs;
mod pieces;
mod settings;
mod touch;
mod updates;

use std::time::Duration;

use firmware::{runtime::Firmware, ui::Notice};
use navigator::Navigator;

/// Waits until the line under the title is `notice`.
async fn shows(firmware: &mut Firmware, notice: Option<Notice>) {
    let shown = firmware.until(|snapshot| snapshot.view.notice == notice);
    tokio::time::timeout(Duration::from_secs(5), shown)
        .await
        .unwrap_or_else(|_| panic!("the screen never showed {notice:?}"))
        .unwrap();
}
