//! The firmware's place in the system that runs it.

mod heartbeat;
mod supervisor;
mod termination;

pub(crate) use heartbeat::Heartbeat;
pub use supervisor::Supervisor;
pub use termination::termination;
