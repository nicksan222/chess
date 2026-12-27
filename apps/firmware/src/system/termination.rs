use std::io;

use tokio::signal::unix::{SignalKind, signal};

/// Waits until systemd or a person at a terminal asks this process to stop.
///
/// # Errors
///
/// Fails when the process cannot receive signals.
pub async fn termination() -> io::Result<()> {
    let mut terminate = signal(SignalKind::terminate())?;
    let mut interrupt = signal(SignalKind::interrupt())?;
    tokio::select! {
        _ = terminate.recv() => {}
        _ = interrupt.recv() => {}
    }
    Ok(())
}
