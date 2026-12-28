//! How the firmware is asked to stop. The signals reach the whole process, so this
//! test has one of its own.

#![allow(
    clippy::disallowed_types,
    reason = "this test sends itself signals through a shell; the firmware itself never shells out"
)]

use std::{
    io,
    pin::pin,
    process::{Command, ExitStatus},
    time::Duration,
};

use firmware::system::termination;
use tokio::time::timeout;

/// Sends this process a signal, as systemd or a terminal does.
fn signal(name: &str) -> io::Result<ExitStatus> {
    Command::new("sh")
        .args(["-c", "kill -s \"$0\" \"$PPID\"", name])
        .status()
}

#[tokio::test]
async fn systemd_and_a_terminal_can_both_ask_for_the_end() {
    for name in ["TERM", "INT"] {
        let mut asked = pin!(termination());
        timeout(Duration::from_millis(20), &mut asked)
            .await
            .expect_err("nobody asked yet");
        assert!(signal(name).unwrap().success(), "{name} was not sent");
        timeout(Duration::from_secs(5), asked)
            .await
            .unwrap_or_else(|_| panic!("{name} was not noticed"))
            .unwrap();
    }
}
