//! What the screen says about the menu and the modules behind it.

use ::menu::{Menu, MenuItem, MenuState};

use crate::{
    hardware::{
        health::{BoardHealth, Health},
        supply::Supply,
    },
    modules::{
        ModuleStatus, Request,
        device::{self, Power},
        firmware::{self, Error, version},
    },
    ui::{Body, Detail, Notice, Row, Target, View},
};

/// The screen for this state of the product, with `pressed` highlighted.
pub(crate) fn view(
    menu: &MenuState<'static, Request>,
    modules: &ModuleStatus,
    health: BoardHealth,
    pressed: Option<Target>,
) -> View {
    let (title, news, body) = if modules.device.power == Power::ShuttingDown {
        ("Shutting Down", None, farewell())
    } else if menu.is_blocked() {
        (operation(menu), None, waiting(menu))
    } else {
        let open = menu.current_menu();
        (open.title(), news(open, modules), rows(menu, modules))
    };
    View {
        title,
        notice: notice(health, news),
        body,
        pressed,
    }
}

/// The one line under the title. A weak supply comes first because it can cause the
/// other faults, then touch because no menu can be used without it. A sensor fault gives
/// way to news: it can last for ever, and only the news answers a check for updates.
fn notice(health: BoardHealth, news: Option<Notice>) -> Option<Notice> {
    let fault = |text: &str| Some(Notice::Warning(text.to_owned()));
    if health.supply == Supply::Weak {
        fault("Weak supply")
    } else if health.touch == Health::Failed {
        fault("Touch not working")
    } else if health.sensors == Health::Failed && news.is_none() {
        fault("Sensors not working")
    } else {
        news
    }
}

fn farewell() -> Body {
    Body::Message {
        lines: vec!["Switch the power off", "when the screen is dark."],
        cancel: false,
    }
}

/// The name of the operation that blocks the menu.
fn operation(menu: &MenuState<'static, Request>) -> &'static str {
    menu.selected_item()
        .map_or_else(|| menu.current_menu().title(), MenuItem::label)
}

fn waiting(menu: &MenuState<'static, Request>) -> Body {
    Body::Message {
        lines: vec!["Please wait"],
        cancel: menu.blocking_escape_action().is_some(),
    }
}

fn rows(menu: &MenuState<'static, Request>, modules: &ModuleStatus) -> Body {
    let row = |item: &MenuItem<'static, Request>| Row {
        label: item.label(),
        detail: detail(item, modules),
    };
    Body::Menu {
        back: !menu.is_at_root(),
        rows: menu.current_menu().items().iter().map(row).collect(),
    }
}

fn detail(item: &MenuItem<'static, Request>, modules: &ModuleStatus) -> Detail {
    match item.as_action() {
        None => Detail::Submenu,
        Some(Request::Device(device::Request::ChangeBrightness)) => {
            Detail::Value(modules.device.preferences.brightness.label())
        }
        Some(_) => Detail::Nothing,
    }
}

/// What the module whose menu is open has to tell.
fn news(menu: &Menu<'static, Request>, modules: &ModuleStatus) -> Option<Notice> {
    if std::ptr::eq(menu, &raw const firmware::MENU) {
        return Some(update_notice(&modules.firmware));
    }
    (modules.device.power == Power::ShutdownFailed)
        .then(|| Notice::Warning("Shutdown failed".to_owned()))
}

fn update_notice(status: &firmware::Status) -> Notice {
    use firmware::Status;
    Notice::Information(match status {
        Status::NotChecked | Status::Checking => format!("Version {}", version()),
        Status::Disabled => "Updates are off".to_owned(),
        Status::WifiDisconnected => "Wi-Fi not connected".to_owned(),
        Status::NoRelease => "No updates yet".to_owned(),
        Status::UpToDate => "Up to date".to_owned(),
        Status::Available(release) => format!("Update: {}", release.version),
        Status::Failed(error) => return Notice::Warning(failure(error).to_owned()),
    })
}

/// A failed update check in a few words; the log has the details.
const fn failure(error: &Error) -> &'static str {
    match error {
        Error::ClockNotSet => "Clock not set yet",
        Error::Offline { .. } => "No internet",
        Error::Unreachable { .. } | Error::Request(_) => "Server not reached",
        Error::RateLimited => "Busy, try again later",
        Error::InvalidFeed(_)
        | Error::ServiceDown(_)
        | Error::Status(_)
        | Error::InvalidResponse(_)
        | Error::InvalidTag(_) => "Server error",
    }
}

#[cfg(test)]
mod tests {
    use ::menu::Event;
    use semver::Version;

    use super::*;
    use crate::{
        menu::MAIN_MENU,
        modules::device::{Brightness, Preferences},
        ui::{ROW_COUNT, clipped},
    };

    fn open(path: &[usize]) -> MenuState<'static, Request> {
        let mut menu = MenuState::new(&MAIN_MENU);
        for &index in path {
            assert_ne!(menu.activate_index(index), Event::Ignored);
        }
        menu
    }

    fn show(menu: &MenuState<'static, Request>, modules: &ModuleStatus) -> View {
        view(menu, modules, BoardHealth::default(), None)
    }

    fn device(brightness: Brightness, power: Power) -> ModuleStatus {
        ModuleStatus {
            device: device::Status {
                preferences: Preferences {
                    brightness,
                    ..Preferences::default()
                },
                power,
            },
            ..ModuleStatus::default()
        }
    }

    fn updates(status: firmware::Status) -> ModuleStatus {
        ModuleStatus {
            firmware: status,
            ..ModuleStatus::default()
        }
    }

    /// The path to every menu, the main menu first.
    fn every_menu() -> Vec<Vec<usize>> {
        fn walk(menu: &Menu<'static, Request>, path: &[usize], found: &mut Vec<Vec<usize>>) {
            found.push(path.to_vec());
            for (index, item) in menu.items().iter().enumerate() {
                if let Some(submenu) = item.as_submenu() {
                    walk(submenu, &[path, &[index]].concat(), found);
                }
            }
        }
        let mut found = Vec::new();
        walk(&MAIN_MENU, &[], &mut found);
        found
    }

    #[test]
    fn every_menu_fits_the_screen_whatever_the_settings_say() {
        for path in every_menu() {
            for brightness in [Brightness::Low, Brightness::Medium, Brightness::High] {
                let shown = show(&open(&path), &device(brightness, Power::On));
                assert_eq!(clipped(&shown), <[&str; 0]>::default(), "{path:?}");
                let Body::Menu { back, rows } = shown.body else {
                    panic!("{path:?} is not a menu");
                };
                assert!((1..=ROW_COUNT).contains(&rows.len()), "{path:?}");
                assert_eq!(back, !path.is_empty());
            }
        }
    }

    #[test]
    fn settings_show_the_brightness_and_lead_to_the_shutdown_question() {
        let shown = show(&open(&[4]), &device(Brightness::Medium, Power::On));
        let Body::Menu { rows, .. } = shown.body else {
            panic!("the settings are a menu");
        };
        let details: Vec<_> = rows.iter().map(|row| row.detail).collect();
        assert_eq!(
            details,
            [Detail::Value("Medium"), Detail::Nothing, Detail::Submenu]
        );
        assert_eq!(shown.notice, None);
    }

    #[test]
    fn a_blocking_operation_holds_the_screen_and_can_be_cancelled() {
        let menu = open(&[3, 0]);
        assert!(menu.is_blocked());
        let shown = show(&menu, &updates(firmware::Status::Checking));
        assert_eq!((shown.title, &shown.notice), ("Check for Updates", &None));
        assert_eq!(
            shown.body,
            Body::Message {
                lines: vec!["Please wait"],
                cancel: true,
            }
        );
        assert_eq!(clipped(&shown), <[&str; 0]>::default());
    }

    #[test]
    fn a_shutdown_replaces_the_menu_and_cannot_be_cancelled() {
        let shown = show(
            &open(&[4, 2]),
            &device(Brightness::High, Power::ShuttingDown),
        );
        assert_eq!(shown.title, "Shutting Down");
        assert!(matches!(shown.body, Body::Message { cancel: false, .. }));
        assert_eq!(clipped(&shown), <[&str; 0]>::default());
    }

    #[test]
    fn a_refused_shutdown_is_a_warning_above_the_menu() {
        let shown = show(
            &open(&[4, 2]),
            &device(Brightness::High, Power::ShutdownFailed),
        );
        assert_eq!(shown.title, "Shut Down?");
        assert_eq!(
            shown.notice,
            Some(Notice::Warning("Shutdown failed".to_owned()))
        );
    }

    #[test]
    fn a_weak_supply_and_dead_touch_are_shown_on_every_screen() {
        let everything = BoardHealth {
            supply: Supply::Weak,
            touch: Health::Failed,
            sensors: Health::Failed,
        };
        let touch_and_sensors = BoardHealth {
            supply: Supply::Good,
            ..everything
        };
        for (health, expected) in [
            (everything, "Weak supply"),
            (touch_and_sensors, "Touch not working"),
        ] {
            for path in every_menu().into_iter().chain([vec![3, 0]]) {
                let shown = view(&open(&path), &ModuleStatus::default(), health, None);
                let warning = Notice::Warning(expected.to_owned());
                assert_eq!(shown.notice, Some(warning), "{path:?}");
                assert_eq!(clipped(&shown), <[&str; 0]>::default(), "{path:?}");
            }
        }
    }

    #[test]
    fn a_sensor_fault_gives_way_to_news() {
        let health = BoardHealth {
            sensors: Health::Failed,
            ..BoardHealth::default()
        };
        let up_to_date = ModuleStatus {
            firmware: firmware::Status::UpToDate,
            ..ModuleStatus::default()
        };
        let not_shut_down = device(Brightness::High, Power::ShutdownFailed);
        for (path, modules, expected) in [
            (
                vec![],
                &up_to_date,
                Notice::Warning("Sensors not working".to_owned()),
            ),
            (
                vec![3],
                &up_to_date,
                Notice::Information("Up to date".to_owned()),
            ),
            (
                vec![4, 2],
                &not_shut_down,
                Notice::Warning("Shutdown failed".to_owned()),
            ),
        ] {
            let shown = view(&open(&path), modules, health, None);
            assert_eq!(shown.notice, Some(expected));
            assert_eq!(clipped(&shown), <[&str; 0]>::default());
        }
    }

    #[test]
    fn the_update_menu_tells_the_result_of_the_last_check() {
        use firmware::{Release, Status};
        let release = Release {
            version: Version::new(10, 20, 30),
            page: String::new(),
        };
        let offline = Error::Offline {
            host: "example.invalid".to_owned(),
        };
        let results = [
            (Status::NotChecked, format!("Version {}", version())),
            (Status::Disabled, "Updates are off".to_owned()),
            (Status::WifiDisconnected, "Wi-Fi not connected".to_owned()),
            (Status::NoRelease, "No updates yet".to_owned()),
            (Status::UpToDate, "Up to date".to_owned()),
            (Status::Available(release), "Update: 10.20.30".to_owned()),
            (Status::Failed(offline), "No internet".to_owned()),
        ];
        for (status, expected) in results {
            let failed = matches!(status, Status::Failed(_));
            let shown = show(&open(&[3]), &updates(status));
            assert_eq!(clipped(&shown), <[&str; 0]>::default());
            let expected = if failed {
                Notice::Warning(expected)
            } else {
                Notice::Information(expected)
            };
            assert_eq!(shown.notice, Some(expected));
        }
        let elsewhere = show(&open(&[]), &updates(firmware::Status::UpToDate));
        assert_eq!(elsewhere.notice, None, "only the update menu tells it");
    }

    #[test]
    fn every_failure_has_a_name_that_fits() {
        let host = || "example.invalid".to_owned();
        for error in [
            Error::ClockNotSet,
            Error::InvalidFeed(host()),
            Error::Offline { host: host() },
            Error::Unreachable { host: host() },
            Error::ServiceDown(503),
            Error::RateLimited,
            Error::Request(host()),
            Error::Status(404),
            Error::InvalidResponse(host()),
            Error::InvalidTag(host()),
        ] {
            let shown = show(&open(&[3]), &updates(firmware::Status::Failed(error)));
            assert_eq!(clipped(&shown), <[&str; 0]>::default());
        }
    }

    #[test]
    fn the_pressed_target_is_passed_on() {
        let pressed = Some(Target::Row(2));
        let health = BoardHealth::default();
        let shown = view(&open(&[]), &ModuleStatus::default(), health, pressed);
        assert_eq!(shown.pressed, pressed);
    }
}
