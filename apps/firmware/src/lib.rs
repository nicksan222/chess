//! Event-driven firmware. Hardware adapters and tests share the same runtime.

pub mod board;
pub mod events;
pub mod hardware;
pub mod harness;
pub mod menu;
pub mod modules;
pub mod runtime;
#[cfg(test)]
mod testing;
pub mod tuning;
pub mod ui;
