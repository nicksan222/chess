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

use navigator::Navigator;
