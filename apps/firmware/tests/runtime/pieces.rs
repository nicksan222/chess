//! Pieces are observed without touching the menu.

use chess::Square;
use firmware::{
    hardware::{HardwareEvent, PieceEvent},
    harness::FirmwareHarness,
};

#[tokio::test]
async fn every_square_is_observed_placed_and_removed_without_side_effects() {
    let mut firmware = FirmwareHarness::start().unwrap();
    let start = firmware.snapshot();
    let mut processed = 0;

    for position in Square::all() {
        for piece in [PieceEvent::Placed(position), PieceEvent::Removed(position)] {
            let snapshot = firmware.trigger(piece).await.unwrap();
            processed += 1;
            assert_eq!(snapshot.processed_events, processed);
            assert_eq!(snapshot.last_event, Some(HardwareEvent::Piece(piece)));
            assert_eq!(snapshot.view, start.view);
            assert_eq!(snapshot.requested_action, None);
        }
    }
    firmware.shutdown().await.unwrap();
}
