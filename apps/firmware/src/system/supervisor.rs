//! Tells systemd how the firmware is doing, over its notification socket.
//!
//! The protocol is a datagram of `NAME=value` text; see `sd_notify(3)` and
//! `sd_watchdog_enabled(3)`. The service has to be of `Type=notify`.

use std::{
    ffi::{OsStr, OsString},
    io,
    os::unix::net::{SocketAddr, UnixDatagram},
    sync::Arc,
    time::Duration,
};

/// The service manager that started this process. The default has none and
/// everything sent to it goes nowhere, as when the firmware runs from a shell.
#[derive(Clone, Debug, Default)]
pub struct Supervisor {
    socket: Option<Arc<Socket>>,
    watchdog: Option<Duration>,
}

/// What systemd put into this process's environment.
#[derive(Debug, Default)]
struct Variables {
    /// `NOTIFY_SOCKET`: a path, or an abstract name after an `@`.
    socket: Option<OsString>,
    /// `WATCHDOG_USEC`: how long the service may stay silent.
    watchdog_micros: Option<OsString>,
    /// `WATCHDOG_PID`: the process that has to report, if it is a certain one.
    watchdog_process: Option<OsString>,
}

impl Supervisor {
    /// The manager described by this process's environment.
    ///
    /// # Errors
    ///
    /// Fails when a manager is named but cannot be reached. It would then stop
    /// the firmware for being silent, so the start must not go on.
    #[allow(
        clippy::disallowed_methods,
        reason = "systemd passes these per process; they are no settings a person tunes"
    )]
    pub fn from_env() -> io::Result<Self> {
        Self::from_variables(&Variables {
            socket: std::env::var_os("NOTIFY_SOCKET"),
            watchdog_micros: std::env::var_os("WATCHDOG_USEC"),
            watchdog_process: std::env::var_os("WATCHDOG_PID"),
        })
    }

    fn from_variables(variables: &Variables) -> io::Result<Self> {
        let Some(name) = &variables.socket else {
            return Ok(Self::default());
        };
        Ok(Self {
            socket: Some(Arc::new(Socket::to(name)?)),
            watchdog: variables.watchdog()?,
        })
    }

    /// Says that the start is complete.
    pub fn ready(&self) {
        self.send("READY=1");
    }

    /// Says that the firmware is stopping on purpose.
    pub fn stopping(&self) {
        self.send("STOPPING=1");
    }

    /// Says that the firmware still works.
    pub(super) fn alive(&self) {
        self.send("WATCHDOG=1");
    }

    /// How often [`Self::alive`] has to be called: twice in the time the manager
    /// waits, as systemd recommends. `None` when it does not wait for that.
    pub(super) fn watchdog_interval(&self) -> Option<Duration> {
        self.watchdog.map(|timeout| timeout / 2)
    }

    fn send(&self, state: &str) {
        if let Some(socket) = &self.socket
            && let Err(error) = socket.send(state)
        {
            logger::warn!("systemd did not receive {state}: {error}");
        }
    }
}

impl Variables {
    fn watchdog(&self) -> io::Result<Option<Duration>> {
        let ours = std::process::id().to_string();
        let for_another = self
            .watchdog_process
            .as_ref()
            .is_some_and(|process| process.as_os_str() != OsStr::new(&ours));
        let Some(micros) = self.watchdog_micros.as_ref().filter(|_| !for_another) else {
            return Ok(None);
        };
        micros
            .to_str()
            .and_then(|micros| micros.parse().ok())
            .filter(|&micros: &u64| micros > 0)
            .map(|micros| Some(Duration::from_micros(micros)))
            .ok_or_else(|| {
                io::Error::new(
                    io::ErrorKind::InvalidInput,
                    format!("WATCHDOG_USEC is {}", micros.display()),
                )
            })
    }
}

#[derive(Debug)]
struct Socket {
    datagram: UnixDatagram,
    manager: SocketAddr,
}

impl Socket {
    fn to(name: &OsStr) -> io::Result<Self> {
        let manager = address(name)?;
        let datagram = UnixDatagram::unbound()?;
        // A full queue must not hold up the event loop.
        datagram.set_nonblocking(true)?;
        Ok(Self { datagram, manager })
    }

    fn send(&self, state: &str) -> io::Result<()> {
        self.datagram
            .send_to_addr(state.as_bytes(), &self.manager)
            .map(drop)
    }
}

fn address(name: &OsStr) -> io::Result<SocketAddr> {
    #[cfg(target_os = "linux")]
    {
        use std::os::{linux::net::SocketAddrExt, unix::ffi::OsStrExt};
        if let Some(name) = name.as_bytes().strip_prefix(b"@") {
            return SocketAddr::from_abstract_name(name);
        }
    }
    SocketAddr::from_pathname(name)
}

#[cfg(test)]
pub(super) mod tests {
    use super::*;
    use crate::testing::TempDir;

    /// The other end of the notification socket.
    pub(in crate::system) struct FakeManager {
        socket: UnixDatagram,
        name: OsString,
        _directory: TempDir,
    }

    impl FakeManager {
        pub(in crate::system) fn new() -> Self {
            let directory = TempDir::new();
            let path = directory.path().join("notify");
            let socket = UnixDatagram::bind(&path).unwrap();
            socket.set_nonblocking(true).unwrap();
            Self {
                socket,
                name: path.into(),
                _directory: directory,
            }
        }

        pub(in crate::system) fn supervisor(&self, watchdog_micros: Option<&str>) -> Supervisor {
            Supervisor::from_variables(&Variables {
                socket: Some(self.name.clone()),
                watchdog_micros: watchdog_micros.map(OsString::from),
                watchdog_process: None,
            })
            .unwrap()
        }

        /// Everything received since the last call.
        pub(in crate::system) fn received(&self) -> Vec<String> {
            received(&self.socket)
        }
    }

    fn received(socket: &UnixDatagram) -> Vec<String> {
        let mut buffer = [0; 64];
        std::iter::from_fn(|| {
            socket
                .recv(&mut buffer)
                .ok()
                .map(|length| buffer[..length].to_vec())
        })
        .map(|bytes| String::from_utf8(bytes).unwrap())
        .collect()
    }

    #[test]
    fn each_state_is_one_datagram_in_the_words_of_systemd() {
        let manager = FakeManager::new();
        let supervisor = manager.supervisor(None);
        supervisor.ready();
        supervisor.alive();
        supervisor.stopping();
        assert_eq!(manager.received(), ["READY=1", "WATCHDOG=1", "STOPPING=1"]);
    }

    #[cfg(target_os = "linux")]
    #[test]
    fn a_name_after_an_at_sign_is_an_abstract_socket() {
        use std::os::linux::net::SocketAddrExt;

        let name = format!("firmware-test-{}", std::process::id());
        let address = SocketAddr::from_abstract_name(&name).unwrap();
        let socket = UnixDatagram::bind_addr(&address).unwrap();
        socket.set_nonblocking(true).unwrap();
        let supervisor = Supervisor::from_variables(&Variables {
            socket: Some(format!("@{name}").into()),
            ..Variables::default()
        })
        .unwrap();
        supervisor.ready();
        assert_eq!(received(&socket), ["READY=1"]);
    }

    #[test]
    fn without_a_manager_nothing_is_sent_and_nothing_fails() {
        let supervisor = Supervisor::from_variables(&Variables {
            watchdog_micros: Some("1000000".into()),
            ..Variables::default()
        })
        .unwrap();
        supervisor.ready();
        assert_eq!(supervisor.watchdog_interval(), None);
    }

    #[test]
    fn a_manager_that_went_away_does_not_disturb_the_firmware() {
        let supervisor = FakeManager::new().supervisor(None);
        supervisor.alive();
    }

    #[test]
    fn a_manager_that_stopped_reading_does_not_hold_up_the_firmware() {
        let manager = FakeManager::new();
        let supervisor = manager.supervisor(None);
        let (done, finished) = std::sync::mpsc::channel();
        std::thread::spawn(move || {
            // Far more than the socket holds.
            (0..10_000).for_each(|_| supervisor.alive());
            done.send(()).unwrap();
        });
        assert_eq!(finished.recv_timeout(Duration::from_secs(5)), Ok(()));
        assert!(manager.received().len() < 10_000);
    }

    #[test]
    fn the_watchdog_is_fed_twice_in_its_time() {
        let manager = FakeManager::new();
        let interval = manager.supervisor(Some("20000000")).watchdog_interval();
        assert_eq!(interval, Some(Duration::from_secs(10)));
        assert_eq!(manager.supervisor(None).watchdog_interval(), None);
    }

    #[test]
    fn a_watchdog_meant_for_another_process_is_not_fed() {
        let watchdog = |process: String| {
            Variables {
                watchdog_micros: Some("20000000".into()),
                watchdog_process: Some(process.into()),
                ..Variables::default()
            }
            .watchdog()
            .unwrap()
        };
        let ours = std::process::id();
        assert_eq!(watchdog(ours.to_string()), Some(Duration::from_secs(20)));
        assert_eq!(watchdog((ours + 1).to_string()), None);
    }

    #[test]
    fn settings_that_make_no_sense_stop_the_start() {
        for micros in ["", "0", "-5", "soon"] {
            let variables = Variables {
                watchdog_micros: Some(micros.into()),
                ..Variables::default()
            };
            assert!(variables.watchdog().is_err(), "{micros:?}");
        }
        let endless = Variables {
            socket: Some("/x".repeat(100).into()),
            ..Variables::default()
        };
        assert!(Supervisor::from_variables(&endless).is_err());
    }
}
