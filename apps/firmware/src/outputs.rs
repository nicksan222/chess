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
    /// Fails when the runtime cancels one of the workers before that.
    pub async fn shutdown(self) -> io::Result<()> {
        self.stop.send_replace(true);
        let (screen, leds) = self.follower.await.map_err(io::Error::other)?;
        let (screen, leds) = tokio::join!(screen.shutdown(), leds.shutdown());
        screen.and(leds)
    }
}

fn present(snapshot: &Snapshot, screen: &Screen, leds: &Leds) {
    screen.show(snapshot.presentation());
    limit(snapshot, leds);
}

/// Tells the LEDs how bright they may be and how much current the supply spares.
fn limit(snapshot: &Snapshot, leds: &Leds) {
    leds.set_brightness(snapshot.modules.device.preferences.brightness.leds());
    leds.set_supply(snapshot.health.supply);
}

#[cfg(test)]
mod tests {
    use std::{
        sync::{Arc, Mutex},
        time::Duration,
    };

    use embedded_graphics::pixelcolor::{Rgb888, RgbColor};
    use tokio::time::Instant;

    use super::*;
    use crate::{
        hardware::{
            leds::{
                ColourOrder, LedFrame, MAX_FRAME_CURRENT_MA, WEAK_SUPPLY_FRAME_CURRENT_MA,
                encode_within,
            },
            supply::Supply,
        },
        modules::{Config, device::Brightness},
        system::Supervisor,
    };

    const WHITE: LedFrame = LedFrame::filled(Rgb888::WHITE);

    /// Keeps the bytes it was sent last.
    #[derive(Clone, Default)]
    struct FakeChain(Arc<Mutex<Vec<u8>>>);

    impl Chain for FakeChain {
        fn show(&mut self, encoded: &[u8], _: Instant) -> Result<(), LedError> {
            *self.0.lock().unwrap() = encoded.to_vec();
            Ok(())
        }

        fn check(&mut self, _: Instant) -> Result<bool, LedError> {
            Ok(true)
        }

        fn switch_off(&mut self) -> Result<(), LedError> {
            Ok(())
        }
    }

    #[tokio::test]
    async fn the_brightness_and_a_weak_supply_reach_lit_leds() {
        let firmware = Firmware::start(&Config::offline(), Supervisor::default()).unwrap();
        let mut snapshot = firmware.snapshot();
        let chain = FakeChain::default();
        let opened = chain.clone();
        let tuning = Tuning::DEFAULT;
        let leds = Leds::start(move || Ok(opened.clone()), tuning.leds, tuning.recovery).unwrap();
        leds.show(WHITE);
        for (brightness, supply, limit_ma) in [
            (Brightness::High, Supply::Good, MAX_FRAME_CURRENT_MA),
            (Brightness::Low, Supply::Good, MAX_FRAME_CURRENT_MA),
            (Brightness::High, Supply::Weak, WEAK_SUPPLY_FRAME_CURRENT_MA),
        ] {
            snapshot.modules.device.preferences.brightness = brightness;
            snapshot.health.supply = supply;
            limit(&snapshot, &leds);

            let order = ColourOrder::default();
            let wanted = encode_within(&WHITE, brightness.leds(), order, limit_ma);
            let sent = async {
                while *chain.0.lock().unwrap() != wanted {
                    tokio::time::sleep(Duration::from_millis(1)).await;
                }
            };
            tokio::time::timeout(Duration::from_secs(5), sent)
                .await
                .unwrap_or_else(|_| panic!("{brightness:?} and {supply:?} never arrived"));
        }
    }
}
