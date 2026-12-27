//! Keeps the screen and the LEDs in step with the firmware's state.

use std::io;

use tokio::{sync::watch, task::JoinHandle};

use crate::{
    hardware::{
        backlight::Backlight,
        display::{DisplayError, Panel},
        leds::{Chain, LedError, Leds},
    },
    runtime::{Firmware, Snapshot},
    tuning::Tuning,
    ui::Screen,
};

/// How to reach the devices behind the outputs. The panel and the LEDs are
/// opened by a function that is called until it succeeds, so a missing device
/// never stops the firmware.
#[derive(Debug)]
pub struct Devices<P, B, C> {
    pub panel: P,
    pub backlight: B,
    pub leds: C,
}

/// The running outputs.
#[derive(Debug)]
pub struct Outputs {
    follower: JoinHandle<(Screen, Leds)>,
    stop: watch::Sender<bool>,
}

impl Outputs {
    /// Starts presenting the state of `firmware`.
    ///
    /// # Errors
    ///
    /// Returns an error if no runtime is active.
    pub fn start<P, OpenPanel, B, C, OpenChain>(
        firmware: &Firmware,
        devices: Devices<OpenPanel, B, OpenChain>,
        tuning: &Tuning,
    ) -> io::Result<Self>
    where
        P: Panel + Send + 'static,
        OpenPanel: FnMut() -> Result<P, DisplayError> + Send + 'static,
        B: Backlight + Send + 'static,
        C: Chain + Send + 'static,
        OpenChain: FnMut() -> Result<C, LedError> + Send + 'static,
    {
        let mut updates = firmware.updates();
        let first = updates.borrow_and_update().presentation();
        let leds = Leds::start(devices.leds, tuning.leds, tuning.recovery)?;
        let screen = Screen::start(devices.panel, devices.backlight, first, tuning.recovery)?;
        let (stop, mut stopped) = watch::channel(false);
        let follower = tokio::spawn(async move {
            loop {
                let snapshot = updates.borrow_and_update().clone();
                present(&snapshot, &screen, &leds);
                tokio::select! {
                    // Both also end the wait when the other side is gone.
                    _ = stopped.changed() => break,
                    changed = updates.changed() => if changed.is_err() {
                        break;
                    },
                }
            }
            (screen, leds)
        });
        Ok(Self { follower, stop })
    }

    /// Turns the screen and the LEDs dark and waits until they are.
    ///
    /// # Errors
    ///
    /// Fails when one of the workers had stopped with a panic.
    pub async fn shutdown(self) -> io::Result<()> {
        self.stop.send_replace(true);
        let (screen, leds) = self.follower.await.map_err(io::Error::other)?;
        let (screen, leds) = tokio::join!(screen.shutdown(), leds.shutdown());
        screen.and(leds)
    }
}

fn present(snapshot: &Snapshot, screen: &Screen, leds: &Leds) {
    screen.show(snapshot.presentation());
    leds.set_brightness(snapshot.modules.device.preferences.brightness.leds());
    leds.set_supply(snapshot.supply);
}
