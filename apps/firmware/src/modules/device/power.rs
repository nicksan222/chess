//! Switching the system off through systemd's D-Bus interface.

use std::{fmt, time::Duration};

use zbus::Connection;

/// How long systemd may take to answer.
// Not a `tuning!` value: bounds a D-Bus call; a protocol bound, not a prototype knob.
// ast-grep-ignore: no-hardcoded-timing
const CALL_TIMEOUT: Duration = Duration::from_secs(5);

/// Who switches the system off.
#[derive(Clone, Debug, Default)]
pub enum PowerControl {
    /// Nobody: a shutdown fails.
    #[default]
    Unavailable,
    /// The systemd instance this process runs under.
    Systemd,
    #[cfg(test)]
    Fake(std::sync::Arc<std::sync::atomic::AtomicUsize>),
}

impl PowerControl {
    /// Asks for an orderly shutdown. Success means that it has begun; systemd
    /// then stops this process like every other service.
    pub(super) async fn shut_down(&self) -> Result<(), Error> {
        match self {
            Self::Unavailable => Err(Error::Unavailable),
            Self::Systemd => {
                answer(async { start_power_off(&Connection::system().await?).await }).await
            }
            #[cfg(test)]
            Self::Fake(shutdowns) => {
                shutdowns.fetch_add(1, std::sync::atomic::Ordering::SeqCst);
                Ok(())
            }
        }
    }
}

/// Waits for `call`, but not forever: the player cannot leave the screen that
/// says the device is shutting down.
async fn answer(call: impl Future<Output = zbus::Result<()>>) -> Result<(), Error> {
    tokio::time::timeout(CALL_TIMEOUT, call)
        .await
        .map_err(|_| Error::TimedOut)?
        .map_err(Error::Refused)
}

/// Starts the same unit as `systemctl poweroff`, so services stop and file
/// systems are unmounted first.
async fn start_power_off(bus: &Connection) -> zbus::Result<()> {
    bus.call_method(
        Some("org.freedesktop.systemd1"),
        "/org/freedesktop/systemd1",
        Some("org.freedesktop.systemd1.Manager"),
        "StartUnit",
        &("poweroff.target", "replace-irreversibly"),
    )
    .await
    .map(drop)
}

/// Why the shutdown did not begin.
#[derive(Debug)]
pub(super) enum Error {
    Unavailable,
    TimedOut,
    Refused(zbus::Error),
}

impl fmt::Display for Error {
    fn fmt(&self, formatter: &mut fmt::Formatter<'_>) -> fmt::Result {
        match self {
            Self::Unavailable => formatter.write_str("nothing here can switch the system off"),
            Self::TimedOut => formatter.write_str("systemd did not answer"),
            Self::Refused(cause) => write!(formatter, "systemd refused to shut down: {cause}"),
        }
    }
}

impl std::error::Error for Error {
    fn source(&self) -> Option<&(dyn std::error::Error + 'static)> {
        match self {
            Self::Refused(cause) => Some(cause),
            Self::Unavailable | Self::TimedOut => None,
        }
    }
}

#[cfg(test)]
mod tests {
    use std::{
        os::unix::net::UnixStream,
        sync::{Arc, Mutex},
    };

    use zbus::{
        Guid, connection, fdo, interface,
        zvariant::{ObjectPath, OwnedObjectPath},
    };

    use super::*;

    /// The one method of systemd's manager object that a shutdown needs.
    struct FakeSystemd {
        started: Arc<Mutex<Vec<(String, String)>>>,
        refuses: bool,
    }

    #[interface(name = "org.freedesktop.systemd1.Manager")]
    impl FakeSystemd {
        #[allow(
            clippy::needless_pass_by_value,
            reason = "the D-Bus interface macro hands over owned arguments"
        )]
        fn start_unit(&self, name: String, mode: String) -> fdo::Result<OwnedObjectPath> {
            if self.refuses {
                return Err(fdo::Error::AccessDenied("not today".to_owned()));
            }
            self.started.lock().unwrap().push((name, mode));
            Ok(ObjectPath::from_static_str_unchecked("/org/freedesktop/systemd1/job/1").into())
        }
    }

    /// Runs the call against `systemd` over a private connection without a bus.
    async fn power_off(systemd: FakeSystemd) -> zbus::Result<()> {
        let (server, client) = UnixStream::pair().unwrap();
        let server = connection::Builder::async_io_unix_stream(server)
            .server(Guid::generate())
            .unwrap()
            .p2p()
            .serve_at("/org/freedesktop/systemd1", systemd)
            .unwrap()
            .build();
        let client = connection::Builder::async_io_unix_stream(client).p2p().build();
        let (_server, client) = tokio::try_join!(server, client).unwrap();
        start_power_off(&client).await
    }

    #[tokio::test]
    async fn a_shutdown_starts_the_power_off_unit_like_systemctl() {
        let started = Arc::new(Mutex::new(Vec::new()));
        power_off(FakeSystemd {
            started: Arc::clone(&started),
            refuses: false,
        })
        .await
        .unwrap();
        assert_eq!(
            *started.lock().unwrap(),
            [(
                "poweroff.target".to_owned(),
                "replace-irreversibly".to_owned()
            )]
        );
    }

    #[tokio::test]
    async fn a_refusal_is_reported_with_its_cause() {
        let cause = power_off(FakeSystemd {
            started: Arc::default(),
            refuses: true,
        })
        .await
        .unwrap_err();
        let error = Error::Refused(cause);
        assert!(error.to_string().contains("not today"), "{error}");
        assert!(std::error::Error::source(&error).is_some());
    }

    #[tokio::test(start_paused = true)]
    async fn a_systemd_that_never_answers_fails_the_shutdown_after_five_seconds() {
        let asked = tokio::time::Instant::now();
        let error = answer(std::future::pending()).await.unwrap_err();
        assert_eq!(error.to_string(), "systemd did not answer");
        assert_eq!(asked.elapsed().as_secs(), 5);
    }

    #[tokio::test]
    async fn without_a_power_control_a_shutdown_fails() {
        let error = PowerControl::default().shut_down().await.unwrap_err();
        assert_eq!(error.to_string(), "nothing here can switch the system off");
    }
}
