//! Event-driven firmware. Hardware adapters and tests share the same runtime.

pub mod board;
#[cfg(target_os = "linux")]
pub mod devices;
pub mod events;
pub mod hardware;
pub mod harness;
pub mod menu;
pub mod modules;
pub mod outputs;
pub mod runtime;
pub mod system;
#[cfg(test)]
mod testing;
pub mod tuning;
pub mod ui;
