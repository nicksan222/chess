"""Build a reviewer-focused pull-request report from generated PCB artifacts.

Role: turns two sets of generated files (the fresh output of `just ... review` and
the same files at a Git ref, `main` by default) into one Markdown comment that says
what changed in *design* terms: components, nets, placements, design rules, copper
geometry and ERC/DRC counts. Reviewers read that instead of diffing KiCad files.

Inputs: `netlist.json`, `layout.json` and the board, project and rule files of KiCad,
under `--current` and from `git show <ref>:...`; `manifest.json`, `erc.json` and
`drc.json` only under `--current`. Output: the Markdown file (`--output`). The HTML
comment markers let CI find and update its single comment, and tell it whether the design
actually changed. Read-only with respect to the repository and generated files.
"""

from __future__ import annotations

import argparse
import hashlib
import os
import re
import subprocess
import tempfile
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Protocol, cast

from shared.json_values import parse_json

# Where generated artifacts live, relative to the repo root; also the path used to
# read the base ref's copies through `git show`.
GENERATED = Path("hardware/pcb/generated")
BOARD_FILE = "chess-board.kicad_pcb"
PROJECT_FILE = "chess-board.kicad_pro"
RULE_FILE = "chess-board.kicad_dru"
# Hidden marker identifying this report's comment so CI updates it instead of
# posting a new one each run.
MARKER = "<!-- pcb-review-report -->"
# Hidden machine-readable flag: CI keeps the comment only when this says true.
CHANGE_MARKER = "<!-- pcb-design-changed: {changed} -->"
# Most detail bullets shown per section; the rest are summarised as "…and N more"
# so a big re-route cannot make the comment unreadably long.
MAX_DETAILS = 24


@dataclass(frozen=True, order=True, slots=True)
class CopperPoint:
    """Millimetre coordinate in the native board coordinate system."""

    x_mm: float
    y_mm: float


@dataclass(frozen=True, order=True, slots=True)
class CopperTrack:
    """Stable identity of one routed copper segment.

    Compared by value as a set member, so identical geometry on the same net and
    layer is "unchanged" regardless of the order KiCad stores it in.
    """

    net_name: str
    layer: str
    start: CopperPoint
    end: CopperPoint
    width_mm: float


@dataclass(frozen=True, order=True, slots=True)
class CopperVia:
    """Stable identity of one through-board copper via."""

    net_name: str
    centre: CopperPoint
    diameter_mm: float
    drill_mm: float
    layers: tuple[str, ...]


@dataclass(frozen=True, order=True, slots=True)
class CopperBounds:
    """Axis-aligned native board bounds in millimetres."""

    left_mm: float
    top_mm: float
    right_mm: float
    bottom_mm: float


@dataclass(frozen=True, order=True, slots=True)
class CopperZone:
    """Stable identity of one filled copper zone."""

    net_name: str
    layers: tuple[str, ...]
    bounds: CopperBounds


@dataclass(frozen=True, slots=True)
class BoardSnapshot:
    """Stable copper facts extracted from a native KiCad board.

    Sets of immutable items allow cheap added/removed comparison between boards.
    `board_sha256` detects any other change to the file that those facts miss.
    """

    tracks: frozenset[CopperTrack]
    vias: frozenset[CopperVia]
    zones: frozenset[CopperZone]
    board_sha256: str


def _json_object(value: object, label: str) -> dict[str, object]:
    """Narrow decoded JSON to a string-keyed object; `label` names it in the error."""
    if not isinstance(value, dict):
        raise ValueError(f"{label} must be a JSON object")
    mapping = cast(dict[object, object], value)
    if not all(isinstance(key, str) for key in mapping):
        raise ValueError(f"{label} must be a JSON object")
    return cast(dict[str, object], mapping)


def _json_list(value: object, label: str) -> list[object]:
    if not isinstance(value, list):
        raise ValueError(f"{label} must be a JSON array")
    return cast(list[object], value)


def _load_json(path: Path) -> dict[str, object]:
    return _json_object(parse_json(path.read_text()), str(path))


def _git_file(ref: str, path: Path) -> bytes | None:
    """Bytes of `path` at Git `ref`, or None if it does not exist there.

    None is how a brand-new artifact (not present on the base) is represented, and
    is treated as "everything is new" rather than as an error.
    """
    result = subprocess.run(
        ["git", "show", f"{ref}:{path.as_posix()}"],
        check=False,
        capture_output=True,
    )
    return result.stdout if result.returncode == 0 else None


def _base_json(ref: str, name: str) -> dict[str, object] | None:
    """A generated JSON file as committed at `ref`, or None if absent."""
    contents = _git_file(ref, GENERATED / name)
    if contents is None:
        return None
    return _json_object(parse_json(contents), f"{ref}:{name}")


# One rule of KiCad's rule file: its name, then what it applies to and its limits.
_NAMED_RULE = re.compile(
    r'^\(rule "(?P<name>[^"]+)"(?P<content>.*?)\)\s*(?=^\(|\Z)',
    re.DOTALL | re.MULTILINE,
)


def design_rules(project: bytes | None, rule_file: bytes | None) -> dict[str, object]:
    """The limits of a project file, and then the named rules in the order of their file."""
    rules: dict[str, object] = {}
    if project is not None:
        settings = _json_object(parse_json(project), "project")
        for name in ("board", "design_settings", "rules"):
            settings = _json_object(settings[name], f"project {name}")
        rules.update(sorted(settings.items()))
    if rule_file is not None:
        for rule in _NAMED_RULE.finditer(rule_file.decode()):
            rules[rule["name"]] = " ".join(rule["content"].split())
    return rules


def _endpoint(value: object) -> str:
    """Format a netlist `[reference, pin]` pair as "REF.PIN"."""
    if not isinstance(value, list):
        raise ValueError("net endpoint must be a two-item list")
    parts = cast(list[object], value)
    if len(parts) != 2:
        raise ValueError("net endpoint must be a two-item list")
    return f"{parts[0]}.{parts[1]}"


# Minimal structural types for the parts of `pcbnew` used here. `pcbnew` is
# imported lazily (it needs KiCad installed), so these let the helpers be
# type-checked without it.
class PcbnewApi(Protocol):
    def ToMM(self, value: int) -> float: ...


class NativePoint(Protocol):
    x: int
    y: int


def _millimetres(pcbnew: PcbnewApi, value: int) -> float:
    """KiCad internal units to mm, rounded to 3 decimals (1 um) to hide float noise."""
    return round(pcbnew.ToMM(value), 3)


def _point(pcbnew: PcbnewApi, value: NativePoint) -> CopperPoint:
    """Convert a KiCad point to a rounded mm `CopperPoint`."""
    return CopperPoint(
        x_mm=_millimetres(pcbnew, value.x),
        y_mm=_millimetres(pcbnew, value.y),
    )


def board_snapshot(path: Path) -> BoardSnapshot:
    """Load track, via, and zone geometry using KiCad's native Python API.

    Coordinates are KiCad page coordinates (not the shared centre-origin ones);
    that is fine because both sides of the comparison use the same convention.
    Track endpoints are sorted so a segment drawn in either direction is equal.
    """
    try:
        import pcbnew
    except ImportError as error:
        raise RuntimeError(
            "KiCad pcbnew is required to generate the PR report"
        ) from error

    board = pcbnew.LoadBoard(str(path))
    # KiCad stores vias and track segments in the same list; split them by type.
    tracks: set[CopperTrack] = set()
    vias: set[CopperVia] = set()
    for item in board.GetTracks():
        if isinstance(item, pcbnew.PCB_VIA):
            layers = tuple(
                board.GetLayerName(layer) for layer in item.GetLayerSet().CuStack()
            )
            vias.add(
                CopperVia(
                    net_name=item.GetNetname(),
                    centre=_point(pcbnew, item.GetPosition()),
                    diameter_mm=_millimetres(pcbnew, item.GetWidth(pcbnew.F_Cu)),
                    drill_mm=_millimetres(pcbnew, item.GetDrillValue()),
                    layers=layers,
                )
            )
            continue
        endpoints = sorted(
            (_point(pcbnew, item.GetStart()), _point(pcbnew, item.GetEnd()))
        )
        tracks.add(
            CopperTrack(
                net_name=item.GetNetname(),
                layer=board.GetLayerName(item.GetLayer()),
                start=endpoints[0],
                end=endpoints[1],
                width_mm=_millimetres(pcbnew, item.GetWidth()),
            )
        )

    # Zones are summarised by net, layers and bounding box (not their fill polygons).
    # A rule area is stored as a zone too, but it holds no copper.
    zones: set[CopperZone] = set()
    for zone in board.Zones():
        if zone.GetIsRuleArea():
            continue
        bounds = zone.GetBoundingBox()
        layers = tuple(
            board.GetLayerName(layer) for layer in zone.GetLayerSet().CuStack()
        )
        zones.add(
            CopperZone(
                net_name=zone.GetNetname(),
                layers=layers,
                bounds=CopperBounds(
                    left_mm=_millimetres(pcbnew, bounds.GetLeft()),
                    top_mm=_millimetres(pcbnew, bounds.GetTop()),
                    right_mm=_millimetres(pcbnew, bounds.GetRight()),
                    bottom_mm=_millimetres(pcbnew, bounds.GetBottom()),
                ),
            )
        )

    return BoardSnapshot(
        tracks=frozenset(tracks),
        vias=frozenset(vias),
        zones=frozenset(zones),
        board_sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
    )


def _base_board(ref: str) -> BoardSnapshot | None:
    """Snapshot of the board committed at `ref`, or None if there is none.

    KiCad can only load a board from a file, so the committed bytes are written to
    a temporary directory first.
    """
    contents = _git_file(ref, GENERATED / BOARD_FILE)
    if contents is None:
        return None
    with tempfile.TemporaryDirectory(prefix="pcb-pr-report-") as directory:
        path = Path(directory) / "base.kicad_pcb"
        path.write_bytes(contents)
        return board_snapshot(path)


def _git_text(*arguments: str) -> str:
    """Run `git <arguments>` and return stripped stdout; raises on failure."""
    result = subprocess.run(
        ["git", *arguments],
        check=True,
        capture_output=True,
        text=True,
    )
    return result.stdout.strip()


def _repository_from_origin() -> str | None:
    """Guess "owner/name" from the `origin` URL (https or scp-style ssh), else None.

    Only a fallback for when `--repository` is not given; used to build links.
    """
    remote = _git_text("remote", "get-url", "origin").removesuffix(".git")
    if "://" in remote:
        path = remote.split("://", maxsplit=1)[1].split("/", maxsplit=1)
        return path[1] if len(path) == 2 else None
    if ":" in remote:
        return remote.split(":", maxsplit=1)[1]
    return None


def _run_url(repository: str | None) -> str | None:
    """Link to the current GitHub Actions run (or the Actions page), if known.

    Uses the standard `GITHUB_SERVER_URL` / `GITHUB_RUN_ID` variables set by CI.
    """
    server = os.environ.get("GITHUB_SERVER_URL", "https://github.com")
    run_id = os.environ.get("GITHUB_RUN_ID")
    if repository is None:
        return None
    suffix = f"/runs/{run_id}" if run_id else ""
    return f"{server}/{repository}/actions{suffix}"


def _signed(value: int) -> str:
    return f"{value:+d}" if value else "0"


def _limited(items: list[str]) -> list[str]:
    """Cap a detail list at `MAX_DETAILS`, noting how many were omitted."""
    visible = items[:MAX_DETAILS]
    if len(items) > MAX_DETAILS:
        visible.append(f"…and {len(items) - MAX_DETAILS} more")
    return visible


def _details(summary: str, items: list[str]) -> list[str]:
    """A collapsible `<details>` block of bullets; nothing at all if there are none."""
    if not items:
        return []
    return [
        "<details>",
        f"<summary>{summary}</summary>",
        "",
        *[f"- {item}" for item in _limited(items)],
        "",
        "</details>",
        "",
    ]


def _component_label(reference: str, component: object) -> str:
    """One-line description: reference, purpose, and (value, package) if known."""
    fields = _json_object(component, f"component {reference}")
    description = str(fields.get("description", "component"))
    value = str(fields.get("value", ""))
    package = str(fields.get("package", ""))
    specifics = ", ".join(item for item in (value, package) if item)
    return f"`{reference}` — {description}" + (f" ({specifics})" if specifics else "")


def _added_removed_changed(
    before: Mapping[str, object], after: Mapping[str, object]
) -> tuple[list[str], list[str], list[str]]:
    """Sorted keys only in `after`, only in `before`, and in both with new values."""
    added = sorted(set(after) - set(before))
    removed = sorted(set(before) - set(after))
    changed = sorted(
        key for key in set(before) & set(after) if before[key] != after[key]
    )
    return added, removed, changed


def _differing_keys(
    before: Mapping[str, object], after: Mapping[str, object]
) -> list[str]:
    """Sorted keys whose value differs, counting a missing key as a difference."""
    return sorted(
        key for key in set(before) | set(after) if before.get(key) != after.get(key)
    )


def _component_changes(
    base: Mapping[str, object], current: Mapping[str, object]
) -> tuple[str, list[str]]:
    """Added/removed/modified components between two layouts.

    Returns (summary line for the table, detail bullets). A modified component lists
    only the names of the fields that differ. The other `_*_changes` helpers below
    follow the same (summary, details) shape.
    """
    before = _json_object(base.get("components", {}), "base components")
    after = _json_object(current.get("components", {}), "current components")
    added, removed, modified = _added_removed_changed(before, after)
    details = [f"Added {_component_label(key, after[key])}" for key in added]
    details += [f"Removed {_component_label(key, before[key])}" for key in removed]
    for key in modified:
        old_fields = _json_object(before[key], f"base component {key}")
        new_fields = _json_object(after[key], f"current component {key}")
        fields = _differing_keys(old_fields, new_fields)
        details.append(f"Changed `{key}`: {', '.join(fields)}")
    summary = (
        f"{len(after)} total ({_signed(len(added))} added, "
        f"{_signed(-len(removed))} removed, {len(modified)} modified)"
    )
    return summary, details


def _net_changes(
    before: Mapping[str, object], after: Mapping[str, object]
) -> tuple[str, list[str]]:
    """Added, removed and rewired nets; a rewired net shows +/- pin differences."""
    added, removed, rewired = _added_removed_changed(before, after)
    details: list[str] = []
    for name in added:
        endpoints = _json_list(after[name], f"net {name}")
        pins = ", ".join(_endpoint(item) for item in endpoints)
        details.append(f"Added net `{name}`: {pins}")
    for name in removed:
        endpoints = _json_list(before[name], f"base net {name}")
        pins = ", ".join(_endpoint(item) for item in endpoints)
        details.append(f"Removed net `{name}`: {pins}")
    for name in rewired:
        old_endpoints = _json_list(before[name], f"base net {name}")
        new_endpoints = _json_list(after[name], f"current net {name}")
        old_pins = {_endpoint(item) for item in old_endpoints}
        new_pins = {_endpoint(item) for item in new_endpoints}
        additions = ", ".join(f"+{pin}" for pin in sorted(new_pins - old_pins))
        removals = ", ".join(f"−{pin}" for pin in sorted(old_pins - new_pins))
        changes = ", ".join(filter(None, (additions, removals)))
        details.append(f"Rewired `{name}`: {changes}")
    summary = (
        f"{len(after)} nets ({_signed(len(added))} added, "
        f"{_signed(-len(removed))} removed, {len(rewired)} rewired)"
    )
    return summary, details


def _placement_changes(
    base_layout: Mapping[str, object], current_layout: Mapping[str, object]
) -> tuple[str, list[str]]:
    """Footprints placed, removed or moved, from `layout.json` placements.

    Each placement is [x_mm, y_mm, rotation_degrees] in shared centre-origin Y-up
    coordinates, shown as-is for before/after comparison.
    """
    before = _json_object(base_layout.get("placements", {}), "base placements")
    after = _json_object(current_layout.get("placements", {}), "current placements")
    changed = _differing_keys(before, after)
    details: list[str] = []
    for reference in changed:
        if reference not in before:
            details.append(f"Placed `{reference}` at {after[reference]}")
        elif reference not in after:
            details.append(f"Removed placement for `{reference}`")
        else:
            details.append(
                f"Moved `{reference}`: {before[reference]} → {after[reference]}"
            )
    return f"{len(after)} footprints ({len(changed)} changed)", details


def _rule_changes(
    before: Mapping[str, object], after: Mapping[str, object]
) -> tuple[str, list[str]]:
    """Changed limits and named rules, in the order of `design_rules`.

    `_limited` cuts a long list. The limits of the whole board must not fall off its end.
    """
    changed = [
        name for name in {**after, **before} if before.get(name) != after.get(name)
    ]
    details = [
        f"`{key}`: `{before.get(key, 'not set')}` → `{after.get(key, 'not set')}`"
        for key in changed
    ]
    summary = f"{len(changed)} settings changed"
    kept_before = [name for name in before if name in after]
    kept_after = [name for name in after if name in before]
    if kept_before != kept_after:
        summary += ", other order"
        details.append("The order of the rules counts: KiCad obeys the last that fits")
    return summary, details


def _copper_changes(
    base: BoardSnapshot | None, current: BoardSnapshot
) -> tuple[str, list[str]]:
    """Compare routed copper (tracks, vias, zones) as added/removed set members.

    With no base board only totals are reported. Tracks and vias are grouped by net
    (and layer) so a large re-route reads as a few lines, not thousands.
    """
    if base is None:
        return (
            (
                f"{len(current.tracks)} segments, {len(current.vias)} vias, "
                f"{len(current.zones)} zones (no base board)"
            ),
            [],
        )
    added_tracks = current.tracks - base.tracks
    removed_tracks = base.tracks - current.tracks
    added_vias = current.vias - base.vias
    removed_vias = base.vias - current.vias
    added_zones = current.zones - base.zones
    removed_zones = base.zones - current.zones
    details: list[str] = []
    track_groups = Counter((track.net_name, track.layer) for track in added_tracks)
    removed_groups = Counter((track.net_name, track.layer) for track in removed_tracks)
    for net, layer in sorted(set(track_groups) | set(removed_groups)):
        details.append(
            f"`{net}` on {layer}: +{track_groups[net, layer]} / "
            f"−{removed_groups[net, layer]} track segments"
        )
    via_groups = Counter(via.net_name for via in added_vias)
    removed_via_groups = Counter(via.net_name for via in removed_vias)
    for net in sorted(set(via_groups) | set(removed_via_groups)):
        details.append(f"`{net}`: +{via_groups[net]} / −{removed_via_groups[net]} vias")
    for zone in sorted(added_zones):
        details.append(
            f"Added `{zone.net_name}` copper zone on {', '.join(zone.layers)}"
        )
    for zone in sorted(removed_zones):
        details.append(
            f"Removed `{zone.net_name}` copper zone on {', '.join(zone.layers)}"
        )
    changed = sum(
        len(items)
        for items in (
            added_tracks,
            removed_tracks,
            added_vias,
            removed_vias,
            added_zones,
            removed_zones,
        )
    )
    summary = (
        f"{len(current.tracks)} segments "
        f"({_signed(len(added_tracks) - len(removed_tracks))}), "
        f"{len(current.vias)} vias ({_signed(len(added_vias) - len(removed_vias))}), "
        f"{len(current.zones)} zones "
        f"({_signed(len(added_zones) - len(removed_zones))}); "
        f"{changed} geometry changes"
    )
    # Safety net: if the file changed but none of the tracked facts did, say so
    # rather than report "no changes" for a board that actually differs.
    if current.board_sha256 != base.board_sha256 and not details:
        details.append("Native board file changed outside tracked copper geometry")
    return summary, details


def _violations(current: Path) -> str:
    """One-line ERC/DRC/unconnected/parity counts from the current review reports."""
    erc = _load_json(current / "erc.json")
    sheets = _json_list(erc.get("sheets", []), "ERC sheets")
    erc_count = sum(
        len(
            _json_list(
                _json_object(sheet, "ERC sheet").get("violations", []),
                "ERC violations",
            )
        )
        for sheet in sheets
    )
    drc = _load_json(current / "drc.json")
    drc_count = len(_json_list(drc.get("violations", []), "DRC violations"))
    unconnected = len(_json_list(drc.get("unconnected_items", []), "unconnected items"))
    parity = len(_json_list(drc.get("schematic_parity", []), "schematic parity"))
    return (
        f"ERC {erc_count}, DRC {drc_count}, unconnected {unconnected}, "
        f"schematic parity {parity}"
    )


def build_report(
    *,
    base_ref: str,
    head_ref: str,
    current: Path,
    repository: str | None,
    run_url: str | None,
) -> str:
    """Assemble the full Markdown report.

    `base_ref`/`head_ref` label the comparison; `current` is the generated directory
    to describe; `repository` and `run_url` only add links. A missing base artifact
    is treated as empty (everything shows as added), so a first report still works.
    The `semantic_changes` flag feeds `CHANGE_MARKER` so CI can drop the comment when
    nothing about the design changed.
    """
    current_layout = _load_json(current / "layout.json")
    base_layout = _base_json(base_ref, "layout.json") or {}
    current_board = board_snapshot(current / BOARD_FILE)
    base_board = _base_board(base_ref)

    component_summary, component_details = _component_changes(
        base_layout, current_layout
    )
    net_summary, net_details = _net_changes(
        _base_json(base_ref, "netlist.json") or {},
        _load_json(current / "netlist.json"),
    )
    placement_summary, placement_details = _placement_changes(
        base_layout, current_layout
    )
    rule_summary, rule_details = _rule_changes(
        design_rules(
            _git_file(base_ref, GENERATED / PROJECT_FILE),
            _git_file(base_ref, GENERATED / RULE_FILE),
        ),
        design_rules(
            (current / PROJECT_FILE).read_bytes(), (current / RULE_FILE).read_bytes()
        ),
    )
    copper_summary, copper_details = _copper_changes(base_board, current_board)

    manifest = _load_json(current / "manifest.json")
    tests = _json_object(manifest["electrical_checks"], "manifest electrical checks")
    semantic_changes = any(
        (
            component_details,
            net_details,
            placement_details,
            rule_details,
            copper_details,
        )
    )
    status = (
        "PCB design changes detected; review the sections below."
        if semantic_changes
        else "No electrical, placement, rule, or copper changes detected."
    )
    board_link = None
    if repository:
        board_link = (
            f"https://github.com/{repository}/blob/{head_ref}/"
            f"{(GENERATED / BOARD_FILE).as_posix()}"
        )

    lines = [
        MARKER,
        CHANGE_MARKER.format(changed=str(semantic_changes).lower()),
        "## PCB change report",
        "",
        f"**Revision {manifest['revision']}: {status}**",
        "",
        f"Compared `{base_ref[:12]}` to `{head_ref[:12]}`.",
        "",
        "| Review surface | Result |",
        "| --- | --- |",
        f"| Components | {component_summary} |",
        f"| Wiring / nets | {net_summary} |",
        f"| Placement | {placement_summary} |",
        f"| Design rules | {rule_summary} |",
        f"| Copper | {copper_summary} |",
        f"| Native checks | {_violations(current)} |",
        "",
        *_details("Component changes", component_details),
        *_details("Wiring changes", net_details),
        *_details("Placement changes", placement_details),
        *_details("Design-rule changes", rule_details),
        *_details("Copper changes", copper_details),
        "### Evidence",
        "",
        f"- Circuit tests: {tests['passed']} of {tests['planned']} passed",
        *([f"- [Open the generated board]({board_link})"] if board_link else []),
        *(
            [
                f"- [Open board renders, schematics, BOMs, and reports]({run_url}#artifacts)"
            ]
            if run_url
            else []
        ),
        "- Physical Hall/magnet evidence remains a separate release gate.",
        "",
        "_This comment is updated automatically after each CI run._",
        "",
    ]
    return "\n".join(lines)


def main() -> None:
    """CLI: write the report to `--output` (default `pcb-pr-report.md`).

    Defaults: compare against `main`, head is the current `HEAD`, repository comes
    from the `origin` remote.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-ref", default="main")
    parser.add_argument("--head-ref", default=None)
    parser.add_argument("--current", type=Path, default=GENERATED)
    parser.add_argument("--repository", default=None)
    parser.add_argument("--run-url", default=None)
    parser.add_argument("--output", type=Path, default=Path("pcb-pr-report.md"))
    args = parser.parse_args()
    base_ref = cast(str, args.base_ref)
    head_ref = cast(str | None, args.head_ref)
    current = cast(Path, args.current)
    repository = cast(str | None, args.repository) or _repository_from_origin()
    run_url = cast(str | None, args.run_url)
    output = cast(Path, args.output)
    report = build_report(
        base_ref=base_ref,
        head_ref=head_ref or _git_text("rev-parse", "HEAD"),
        current=current,
        repository=repository,
        run_url=run_url or _run_url(repository),
    )
    output.write_text(report)


if __name__ == "__main__":
    main()
