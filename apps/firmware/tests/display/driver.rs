//! The display driver against a panel that decodes what crosses the wires.

use embedded_graphics::{
    mono_font::{MonoTextStyle, ascii::FONT_10X20},
    pixelcolor::Rgb565,
    prelude::*,
    primitives::{PrimitiveStyle, Rectangle},
    text::Text,
};
use embedded_graphics_simulator::SimulatorDisplay;
use firmware::hardware::{
    display::{DisplayError, HEIGHT, Panel as _, WIDTH},
    orientation::Orientation,
};

use crate::panel::{FakeDisplay, FakePanel, Step};

const MILLISECOND: u64 = 1_000_000;

/// A picture without any symmetry, so mirrored or swapped output differs.
fn draw_scene<D: DrawTarget<Color = Rgb565>>(target: &mut D)
where
    D::Error: core::fmt::Debug,
{
    target.clear(Rgb565::CSS_DARK_SLATE_GRAY).unwrap();
    Rectangle::new(Point::new(0, 0), Size::new(40, 90))
        .into_styled(PrimitiveStyle::with_fill(Rgb565::RED))
        .draw(target)
        .unwrap();
    Rectangle::new(Point::new(300, 470), Size::new(60, 60))
        .into_styled(PrimitiveStyle::with_fill(Rgb565::BLUE))
        .draw(target)
        .unwrap();
    Text::new(
        "e4 e5",
        Point::new(120, 200),
        MonoTextStyle::new(&FONT_10X20, Rgb565::YELLOW),
    )
    .draw(target)
    .unwrap();
}

fn reference() -> SimulatorDisplay<Rgb565> {
    let mut reference = SimulatorDisplay::new(Size::new(WIDTH.into(), HEIGHT.into()));
    draw_scene(&mut reference);
    reference
}

/// A display that shows a black picture, with its start-up traffic forgotten.
fn running(panel: &FakePanel) -> FakeDisplay {
    let mut display = panel.display();
    display.initialize().unwrap();
    display.flush().unwrap();
    panel.take_steps();
    display
}

fn fill_row(display: &mut FakeDisplay, row: i32) {
    Rectangle::new(Point::new(10, row), Size::new(5, 1))
        .into_styled(PrimitiveStyle::with_fill(Rgb565::WHITE))
        .draw(display)
        .unwrap();
}

#[test]
fn initialization_resets_the_panel_and_sends_its_settings() {
    let panel = FakePanel::new();
    panel.display().initialize().unwrap();

    let command = |code, parameters: &[u8]| Step::Command {
        code,
        parameters: parameters.to_vec(),
    };
    let wait = |ms| Step::Wait {
        ns: ms * MILLISECOND,
    };
    assert_eq!(
        panel.take_steps(),
        [
            // At least 10 us low, then 120 ms before the panel must answer.
            Step::Reset { low_ns: 10_000 },
            wait(150),
            command(0x11, &[]),
            wait(10),
            command(0x36, &[0x48]),
            command(0x21, &[]),
            command(0x3A, &[0x55]),
            wait(10),
            command(0x13, &[]),
            wait(10),
            command(0x29, &[]),
            wait(120),
            // What the maker's example program sets for this glass (LCD.c, `LCD_Init`).
            command(0xF0, &[0xC3]),
            command(0xF0, &[0x96]),
            command(0xB4, &[0x02]),
            command(0xB7, &[0xC6]),
            command(0xC0, &[0xC0, 0x00]),
            command(0xC1, &[0x13]),
            command(0xC2, &[0xA7]),
            command(0xC5, &[0x21]),
            command(0xE8, &[0x40, 0x8A, 0x1B, 0x1B, 0x23, 0x0A, 0xAC, 0x33]),
            command(
                0xE0,
                &[
                    0xD2, 0x05, 0x08, 0x06, 0x05, 0x02, 0x2A, 0x44, 0x46, 0x39, 0x15, 0x15, 0x2D,
                    0x32,
                ],
            ),
            command(
                0xE1,
                &[
                    0x96, 0x08, 0x0C, 0x09, 0x09, 0x25, 0x2E, 0x43, 0x42, 0x35, 0x11, 0x11, 0x28,
                    0x2E,
                ],
            ),
            command(0xF0, &[0x3C]),
            command(0xF0, &[0x69]),
        ]
    );
}

#[test]
fn the_first_flush_replaces_the_noise_with_the_whole_picture() {
    let panel = FakePanel::new();
    let mut display = panel.display();
    display.initialize().unwrap();
    panel.take_steps();

    draw_scene(&mut display);
    display.flush().unwrap();

    assert_eq!(panel.take_windows(), [(0, 479)]);
    let picture = panel.picture(Orientation::FacingWhite);
    assert_eq!(picture.diff(&reference()), None);
}

#[test]
fn a_flush_sends_only_rows_that_changed() {
    let panel = FakePanel::new();
    let mut display = running(&panel);

    display.flush().unwrap();
    assert_eq!(panel.take_steps(), []);

    for row in [0, 100, 101, 479] {
        fill_row(&mut display, row);
    }
    display.flush().unwrap();
    assert_eq!(panel.take_windows(), [(0, 0), (100, 101), (479, 479)]);

    display.flush().unwrap();
    assert_eq!(panel.take_steps(), []);
}

#[test]
fn both_players_can_see_the_picture_upright() {
    let panel = FakePanel::new();
    let mut display = running(&panel);
    draw_scene(&mut display);

    for (orientation, address_mode) in [
        (Orientation::FacingBlack, 0x88),
        (Orientation::FacingWhite, 0x48),
    ] {
        display.set_orientation(orientation).unwrap();
        display.flush().unwrap();
        assert_eq!(panel.state().address_mode, address_mode);
        assert_eq!(panel.take_windows(), [(0, 479)], "{orientation:?}");
        assert_eq!(panel.picture(orientation).diff(&reference()), None);
    }

    // Asking for the orientation it already has costs nothing.
    display.set_orientation(Orientation::FacingWhite).unwrap();
    display.flush().unwrap();
    assert_eq!(panel.take_steps(), []);
}

#[test]
fn initialization_keeps_the_orientation() {
    let panel = FakePanel::new();
    let mut display = running(&panel);
    draw_scene(&mut display);
    display.set_orientation(Orientation::FacingBlack).unwrap();

    panel.brown_out();
    display.initialize().unwrap();
    display.flush().unwrap();
    let picture = panel.picture(Orientation::FacingBlack);
    assert_eq!(picture.diff(&reference()), None);
    assert_eq!(display.is_healthy(), Ok(true));
}

#[test]
fn a_running_panel_reads_back_as_healthy_in_either_orientation() {
    let panel = FakePanel::new();
    let mut display = running(&panel);
    assert_eq!(display.is_healthy(), Ok(true));
    assert_eq!(
        panel.take_steps(),
        [0x0A, 0x0B, 0x0C].map(|code| Step::StatusRead { code })
    );
    display.set_orientation(Orientation::FacingBlack).unwrap();
    assert_eq!(display.is_healthy(), Ok(true));
}

#[test]
fn a_panel_that_was_reset_or_does_not_answer_is_not_healthy() {
    let panel = FakePanel::new();
    let mut display = running(&panel);

    for stuck in [0x00, 0xFF] {
        panel.stick_status(Some(stuck));
        assert_eq!(display.is_healthy(), Ok(false), "{stuck:#04x}");
    }
    panel.stick_status(None);
    panel.brown_out();
    assert_eq!(display.is_healthy(), Ok(false));

    display.initialize().unwrap();
    assert_eq!(display.is_healthy(), Ok(true));
}

#[test]
fn a_changed_setting_is_noticed_even_while_the_panel_runs() {
    let panel = FakePanel::new();
    let mut display = running(&panel);
    panel.state().address_mode ^= 0x40;
    assert_eq!(display.is_healthy(), Ok(false));

    display.initialize().unwrap();
    // 18 bits a pixel, as after a reset.
    panel.state().pixel_format = 0x06;
    assert_eq!(display.is_healthy(), Ok(false));
}

#[test]
fn a_dead_bus_fails_every_operation_with_its_cause() {
    let panel = FakePanel::new();
    let mut display = panel.display();
    panel.fail_after(0);
    let down = DisplayError::Bus("Broken".to_owned());

    assert_eq!(display.initialize(), Err(down.clone()));
    assert_eq!(display.flush(), Err(down.clone()));
    assert_eq!(display.is_healthy(), Err(down.clone()));
    assert_eq!(
        display.set_orientation(Orientation::FacingBlack),
        Err(down.clone())
    );
    assert_eq!(down.to_string(), "display SPI error: Broken");
}

#[test]
fn a_flush_cut_short_sends_the_whole_picture_next_time() {
    let panel = FakePanel::new();
    let mut display = running(&panel);
    draw_scene(&mut display);

    panel.fail_after(20);
    display.flush().unwrap_err();
    panel.repair();
    panel.take_steps();

    display.initialize().unwrap();
    panel.take_steps();
    display.flush().unwrap();
    assert_eq!(panel.take_windows(), [(0, 479)]);
    let picture = panel.picture(Orientation::FacingWhite);
    assert_eq!(picture.diff(&reference()), None);
}

#[test]
fn a_start_that_fails_at_any_step_works_the_next_time() {
    // Eight messages start the panel, 26 set the glass up, five open the window, pixels follow.
    for messages in 0..=40 {
        let panel = FakePanel::new();
        let mut display = panel.display();
        draw_scene(&mut display);
        panel.fail_after(messages);
        display
            .initialize()
            .and_then(|()| display.flush())
            .unwrap_err();

        panel.repair();
        display.initialize().unwrap();
        display.flush().unwrap();
        let picture = panel.picture(Orientation::FacingWhite);
        assert_eq!(picture.diff(&reference()), None, "{messages} messages");
        assert_eq!(display.is_healthy(), Ok(true), "{messages} messages");
    }
}

#[test]
fn a_flush_cut_short_leaves_no_row_that_is_taken_for_the_old_picture() {
    let panel = FakePanel::new();
    let mut display = running(&panel);
    draw_scene(&mut display);
    panel.fail_after(20);
    display.flush().unwrap_err();
    panel.repair();
    panel.take_steps();

    // The picture from before the failure is wanted again.
    display.clear(Rgb565::BLACK).unwrap();
    display.flush().unwrap();
    assert_eq!(panel.take_windows(), [(0, 479)]);
}

#[test]
fn a_panel_that_lost_its_memory_gets_the_unchanged_picture_again() {
    let panel = FakePanel::new();
    let mut display = running(&panel);
    draw_scene(&mut display);
    display.flush().unwrap();

    panel.brown_out();
    display.initialize().unwrap();
    display.flush().unwrap();
    let picture = panel.picture(Orientation::FacingWhite);
    assert_eq!(picture.diff(&reference()), None);
}

#[test]
fn a_spoiled_picture_is_whole_again_after_ten_refreshes() {
    let panel = FakePanel::new();
    let mut display = running(&panel);
    draw_scene(&mut display);
    display.flush().unwrap();
    panel.take_steps();

    // Start in the middle: the refresh goes round, whatever was sent last.
    for _ in 0..7 {
        display.refresh().unwrap();
    }
    panel.spoil_picture();
    assert_eq!(display.is_healthy(), Ok(true), "no status tells");
    panel.take_steps();
    for _ in 0..10 {
        display.refresh().unwrap();
    }

    let bands = [336, 384, 432, 0, 48, 96, 144, 192, 240, 288].map(|row| (row, row + 47));
    assert_eq!(panel.take_windows(), bands);
    let picture = panel.picture(Orientation::FacingWhite);
    assert_eq!(picture.diff(&reference()), None);
    display.flush().unwrap();
    assert_eq!(panel.take_steps(), [], "a refresh makes no row stale");
}

#[test]
fn a_refresh_cut_short_sends_the_whole_picture_next_time() {
    let panel = FakePanel::new();
    let mut display = running(&panel);
    panel.fail_after(7);
    display.refresh().unwrap_err();
    panel.repair();
    panel.take_steps();

    display.flush().unwrap();
    assert_eq!(panel.take_windows(), [(0, 479)]);
}

#[test]
fn writing_is_fast_again_after_a_status_read_fails() {
    let panel = FakePanel::new();
    let mut display = running(&panel);
    panel.fail_after(1);
    display.is_healthy().unwrap_err();
    assert_eq!(panel.state().hertz(), 9_000_000);
}

#[test]
fn a_restart_makes_writing_fast_again_when_the_clock_could_not_be_changed_back() {
    let panel = FakePanel::new();
    let mut display = running(&panel);
    panel.fail_clock_after(1);
    display.is_healthy().unwrap_err();
    assert_eq!(panel.state().hertz(), 2_000_000);

    panel.repair();
    display.initialize().unwrap();
    assert_eq!(panel.state().hertz(), 9_000_000);
}
