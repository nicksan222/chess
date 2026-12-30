//! The LED under each square.
//!
//! A frame gives every square a colour. The driver limits what a frame may draw,
//! switches the chain's power on only while something is lit, and switches it
//! off again when the firmware stops. Nothing lights up on its own.

mod brightness;
mod chain;
mod current;
mod encoding;
#[cfg(test)]
mod fake;
mod frame;
#[cfg(test)]
mod model;
mod monitor;

use std::io;

use tokio::{runtime::Handle, sync::watch, task::JoinHandle, time::Instant};

use super::supply::Supply;
use crate::tuning::{LedTuning, RecoveryTuning};
use monitor::{Monitor, Scene};

pub use brightness::Brightness;
pub use chain::{Chain, LedChain, LedError, SPI_HERTZ};
#[cfg(test)]
pub(crate) use current::frame_current_ma;
pub use current::{MAX_FRAME_CURRENT_MA, WEAK_SUPPLY_FRAME_CURRENT_MA};
pub use encoding::{ColourOrder, encode, encode_within};
pub use frame::{LED_COUNT, LedFrame};

/// The LEDs, driven in the background. They start dark.
#[derive(Debug)]
pub struct Leds {
    scene: watch::Sender<Scene>,
    worker: JoinHandle<()>,
}

impl Leds {
    /// Starts driving the chain. `open` is called when something is to be shown,
    /// until it yields the chain. A chain that fails is retried after growing
    /// waits; it never stops the firmware.
    ///
    /// # Errors
    ///
    /// Returns an error if no runtime is active.
    pub fn start<C, O>(open: O, tuning: LedTuning, recovery: RecoveryTuning) -> io::Result<Self>
    where
        C: Chain + Send + 'static,
        O: FnMut() -> Result<C, LedError> + Send + 'static,
    {
        let runtime = Handle::try_current()
            .map_err(|_| io::Error::other("the LEDs require an active Tokio runtime"))?;
        let (scene, mut requested) = watch::channel(Scene {
            frame: LedFrame::DARK,
            brightness: Brightness::MAX,
            supply: Supply::Good,
        });
        let worker = runtime.spawn(async move {
            let mut monitor = Monitor::new(open, tuning.colour_order, recovery);
            let mut interval = tokio::time::interval(tuning.refresh_interval);
            interval.set_missed_tick_behavior(tokio::time::MissedTickBehavior::Skip);
            loop {
                tokio::select! {
                    changed = requested.changed() => if changed.is_err() {
                        // The handle is gone; dropping the chain switches it off.
                        break;
                    },
                    _ = interval.tick() => {}
                }
                let scene = requested.borrow_and_update().clone();
                let update = tokio::task::spawn_blocking(move || {
                    monitor.update(&scene, Instant::now());
                    monitor
                });
                monitor = match update.await {
                    Ok(monitor) => monitor,
                    Err(error) => {
                        logger::error!("LED worker failed: {error}");
                        break;
                    }
                };
            }
        });
        Ok(Self { scene, worker })
    }

    /// Shows `frame` until the next call.
    pub fn show(&self, frame: LedFrame) {
        self.change(|scene| scene.frame = frame);
    }

    pub fn set_brightness(&self, brightness: Brightness) {
        self.change(|scene| scene.brightness = brightness);
    }

    /// Lowers the current limit while the supply is weak.
    pub fn set_supply(&self, supply: Supply) {
        self.change(|scene| scene.supply = supply);
    }

    /// Switches the LEDs off and waits until they are.
    ///
    /// # Errors
    ///
    /// Fails when the runtime cancels the worker before the LEDs are off.
    pub async fn shutdown(self) -> io::Result<()> {
        drop(self.scene);
        self.worker.await.map_err(io::Error::other)
    }

    fn change(&self, change: impl FnOnce(&mut Scene)) {
        self.scene.send_if_modified(|scene| {
            let before = scene.clone();
            change(scene);
            *scene != before
        });
    }
}

#[cfg(test)]
mod tests {
    use std::time::Duration;

    use embedded_graphics::pixelcolor::{Rgb888, RgbColor};

    use super::{
        fake::{FakeChain, Step},
        *,
    };
    use crate::tuning::Tuning;

    fn start(chain: &FakeChain) -> Leds {
        let tuning = Tuning::DEFAULT;
        let chain = chain.clone();
        Leds::start(move || chain.open(), tuning.leds, tuning.recovery).unwrap()
    }

    /// Waits until the worker has sent a frame that `wanted` accepts.
    async fn sent(chain: &FakeChain, wanted: impl Fn(&[u8]) -> bool) {
        tokio::time::timeout(Duration::from_secs(5), async {
            loop {
                let found = chain
                    .take_steps()
                    .iter()
                    .any(|step| matches!(step, Step::Sent(bytes) if wanted(bytes)));
                if found {
                    return;
                }
                tokio::time::sleep(Duration::from_millis(1)).await;
            }
        })
        .await
        .expect("the frame should reach the chain");
    }

    #[tokio::test]
    async fn the_leds_stay_dark_until_asked_and_go_dark_at_the_end() {
        let chain = FakeChain::default();
        let leds = start(&chain);
        tokio::time::sleep(Duration::from_millis(50)).await;
        assert_eq!(chain.take_steps(), []);

        leds.set_brightness(Brightness::from_level(1));
        leds.show(LedFrame::filled(Rgb888::RED));
        sent(&chain, |bytes| bytes[4..8] == [0xE1, 0x00, 0x00, 0xFF]).await;
        leds.set_supply(Supply::Weak);
        leds.show(LedFrame::filled(Rgb888::WHITE));
        sent(&chain, |bytes| bytes[4..8] == [0xE1, 0xD9, 0xD9, 0xD9]).await;

        leds.shutdown().await.unwrap();
        assert_eq!(chain.take_steps().last(), Some(&Step::Enable(false)));
    }

    #[test]
    fn starting_without_a_runtime_is_an_error() {
        let tuning = Tuning::DEFAULT;
        let open = || FakeChain::default().open();
        assert!(Leds::start(open, tuning.leds, tuning.recovery).is_err());
    }
}
