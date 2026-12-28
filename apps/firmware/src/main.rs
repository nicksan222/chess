#![warn(let_underscore_drop, reason = "a worker bound to `_` stops at once")]

use std::{env, io};

use firmware::{
    board::{HWMON_CLASS, SENSOR_BUS},
    devices,
    hardware::{hall::HallSensors, supply::SupplyMonitor, touch::TouchPanel},
    modules::{
        Config,
        firmware::{NAME, version},
    },
    outputs::{Devices, Outputs},
    runtime::Firmware,
    system::{Supervisor, termination},
    tuning::Tuning,
};
use logger::{LevelFilter, error, implementations::SystemdLogger, info, register};

static LOGGER: SystemdLogger = SystemdLogger::new(LevelFilter::Info);

#[allow(
    clippy::print_stdout,
    reason = "--version prints to stdout by CLI convention; diagnostics go through logger"
)]
fn print_version() {
    println!("{} {}", NAME, version());
}

fn main() -> io::Result<()> {
    if env::args().nth(1).as_deref() == Some("--version") {
        print_version();
        return Ok(());
    }

    register(&LOGGER).map_err(|_| io::Error::other("firmware logger already registered"))?;
    info!("starting {} {}", NAME, version());
    let tuning = Tuning::from_env().map_err(|cause| {
        error!("{cause}; fix it in /etc/default/firmware. Firmware startup cannot continue");
        io::Error::new(io::ErrorKind::InvalidInput, cause)
    })?;

    tokio::runtime::Builder::new_current_thread()
        .enable_all()
        .build()?
        .block_on(run(&tuning))
}

/// Runs until systemd stops the firmware or its event loop fails. Either way the
/// screen and the LEDs end dark. A worker that panics does not come back here: it
/// ends the released firmware on the spot (`panic` in `yocto/Cargo.toml`).
async fn run(tuning: &Tuning) -> io::Result<()> {
    let supervisor = Supervisor::from_env()?;
    let mut firmware = Firmware::start(&Config::device(), supervisor.clone())?;
    let events = firmware.events();
    let _hall = HallSensors::open(SENSOR_BUS, &events, tuning.hall)?;
    let _supply = SupplyMonitor::start(HWMON_CLASS, &events, tuning.supply)?;
    let _touch = TouchPanel::start(devices::touch, &events, tuning.touch, tuning.recovery)?;
    let outputs = Outputs::start(
        &firmware,
        Devices {
            panel: devices::panel,
            backlight: devices::backlight(),
            leds: devices::leds,
        },
        tuning,
    )?;
    supervisor.ready();

    let result = tokio::select! {
        failure = firmware.wait() => failure,
        asked = termination() => asked,
    };
    info!("stopping");
    supervisor.stopping();
    let dark = outputs.shutdown().await;
    result.and(dark)
}
