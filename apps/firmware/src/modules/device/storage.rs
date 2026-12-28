//! Keeps the preferences in a database without holding up the event loop.
//!
//! A card that is slow, full or missing never disturbs the player: the settings
//! still apply, and only remembering them fails.

use std::{
    io,
    path::PathBuf,
    sync::{Arc, Mutex, MutexGuard, PoisonError},
};

use logger::{error, warn};
use persistence::implementations::SqliteStore;
use tokio::task::JoinHandle;

use super::Preferences;

pub(super) struct Storage {
    path: PathBuf,
    /// Opened on first use, and again after a failure.
    store: Mutex<Option<SqliteStore>>,
    /// What the database should hold.
    wanted: Mutex<Preferences>,
}

impl Storage {
    pub(super) fn new(path: PathBuf) -> Self {
        Self {
            path,
            store: Mutex::new(None),
            wanted: Mutex::new(Preferences::default()),
        }
    }

    /// What was saved last, or the defaults when nothing can be read.
    pub(super) fn load(&self) -> Preferences {
        self.with_store(|store| Preferences::load(store).map_err(io::Error::other))
            .unwrap_or_else(|cause| {
                warn!("using default settings: {cause}");
                Preferences::default()
            })
    }

    /// Saves `preferences` in the background. When saves overlap, the last call
    /// wins: each write takes the newest value once it has the database.
    pub(super) fn save(self: &Arc<Self>, preferences: Preferences) -> JoinHandle<()> {
        *lock(&self.wanted) = preferences;
        let storage = Arc::clone(self);
        tokio::task::spawn_blocking(move || {
            let written = storage.with_store(|store| {
                let newest = *lock(&storage.wanted);
                newest.save(store).map_err(io::Error::other)
            });
            if let Err(cause) = written {
                error!("the settings will be forgotten at the next start: {cause}");
            }
        })
    }

    fn with_store<T>(
        &self,
        work: impl FnOnce(&mut SqliteStore) -> io::Result<T>,
    ) -> io::Result<T> {
        let mut slot = lock(&self.store);
        let mut store = match slot.take() {
            Some(store) => store,
            None => SqliteStore::open(&self.path).map_err(|cause| self.describe(cause))?,
        };
        let result = work(&mut store).map_err(|cause| self.describe(cause))?;
        *slot = Some(store);
        Ok(result)
    }

    fn describe(&self, cause: impl std::fmt::Display) -> io::Error {
        io::Error::other(format!("{}: {cause}", self.path.display()))
    }
}

/// Only a build that unwinds can poison a lock. The data behind it is whole even
/// then, because it is only ever replaced as a whole.
fn lock<T>(mutex: &Mutex<T>) -> MutexGuard<'_, T> {
    mutex.lock().unwrap_or_else(PoisonError::into_inner)
}

#[cfg(test)]
mod tests {
    use super::*;
    use crate::{hardware::orientation::Orientation, modules::device::Brightness, testing::TempDir};

    const TURNED: Preferences = Preferences {
        brightness: Brightness::Low,
        orientation: Orientation::FacingBlack,
    };

    fn storage(directory: &TempDir) -> Arc<Storage> {
        Arc::new(Storage::new(directory.path().join("settings.sqlite3")))
    }

    #[tokio::test]
    async fn saved_preferences_are_there_after_a_restart() {
        let directory = TempDir::new();
        assert_eq!(storage(&directory).load(), Preferences::default());
        storage(&directory).save(TURNED).await.unwrap();
        assert_eq!(storage(&directory).load(), TURNED);
    }

    #[tokio::test]
    async fn the_last_of_many_quick_changes_is_the_one_kept() {
        let directory = TempDir::new();
        let storage = storage(&directory);
        let saves: Vec<_> = (0..20)
            .map(|round| {
                storage.save(if round == 19 {
                    TURNED
                } else {
                    Preferences::default()
                })
            })
            .collect();
        for save in saves {
            save.await.unwrap();
        }
        assert_eq!(storage.load(), TURNED);
    }

    #[tokio::test]
    async fn a_save_that_had_to_wait_writes_the_newest_change() {
        let directory = TempDir::new();
        let storage = storage(&directory);
        let busy = lock(&storage.store);
        let waiting = storage.save(Preferences::default());
        // What a later call does before its own write gets its turn.
        *lock(&storage.wanted) = TURNED;
        drop(busy);
        waiting.await.unwrap();
        assert_eq!(storage.load(), TURNED);
    }

    #[tokio::test]
    async fn an_unusable_card_gives_defaults_and_is_tried_again() {
        let directory = TempDir::new();
        let late = directory.path().join("not-mounted-yet");
        let storage = Arc::new(Storage::new(late.join("settings.sqlite3")));
        assert_eq!(storage.load(), Preferences::default());
        storage.save(TURNED).await.unwrap();

        std::fs::create_dir(&late).unwrap();
        storage.save(TURNED).await.unwrap();
        assert_eq!(storage.load(), TURNED);
    }

    #[tokio::test]
    async fn a_damaged_database_gives_defaults() {
        let directory = TempDir::new();
        directory.write("settings.sqlite3", "this is not a database, only text");
        assert_eq!(storage(&directory).load(), Preferences::default());
    }
}
