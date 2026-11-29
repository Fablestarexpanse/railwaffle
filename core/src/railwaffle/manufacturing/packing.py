"""Deterministic placement using conservative padded bounds on usable bed regions."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass, replace

from railwaffle.cad.print_bounds import Point, rotated_bounds
from railwaffle.manufacturing.bed import Bed, Rect, placement_candidates
from railwaffle.manufacturing.connectors import SegmentGeometry, finite_number
from railwaffle.manufacturing.segmentation import CutPath, Joint, SegmentationOptions

_TOLERANCE_MM = 1e-9


@dataclass(frozen=True)
class PlatePlacement:
    part_id: str
    plate_index: int
    rotation_deg: float
    translation_mm: Point
    reserved_rect: Rect | None = None


@dataclass(frozen=True)
class Plate:
    plate_index: int
    placements: tuple[PlatePlacement, ...]
    used_fraction: float


@dataclass(frozen=True)
class ManufacturingPlan:
    parts: tuple[SegmentGeometry, ...]
    joints: tuple[Joint, ...]
    plates: tuple[Plate, ...]
    options: SegmentationOptions
    placement_method: str = "heuristic"


def _area(rect: Rect) -> float:
    x0, y0, x1, y1 = rect
    return (x1 - x0) * (y1 - y0)


def _usable_area(rectangles: Sequence[Rect]) -> float:
    boundaries = sorted({x for x0, _, x1, _ in rectangles for x in (x0, x1)})
    area = 0.0
    for left, right in zip(boundaries, boundaries[1:]):
        intervals = sorted((y0, y1) for x0, y0, x1, y1 in rectangles if x0 <= left and right <= x1)
        end = -float("inf")
        coverage = 0.0
        for low, high in intervals:
            coverage += max(0, high - max(low, end))
            end = max(end, high)
        area += (right - left) * coverage
    return area


def _contains(outer: Rect, inner: Rect) -> bool:
    return all(low - _TOLERANCE_MM <= start for low, start in zip(outer[:2], inner[:2])) and all(
        end <= high + _TOLERANCE_MM for end, high in zip(inner[2:], outer[2:])
    )


def _overlaps(first: Rect, second: Rect) -> bool:
    return all(min(first[axis + 2], second[axis + 2]) - max(first[axis], second[axis]) > _TOLERANCE_MM for axis in (0, 1))


def _orientations(part: SegmentGeometry, bed: Bed, allowance: float) -> dict[float, Rect]:
    orientations = {}
    for pose in placement_candidates(part.geometry.positives, bed, allowance):
        if pose.rotation_deg in orientations:
            continue
        x0, y0, x1, y1 = pose.reserved_rect
        dx, dy = pose.translation_mm
        orientations[pose.rotation_deg] = (x0 - dx, y0 - dy, x1 - dx, y1 - dy)
    return orientations


def _place(part_id: str, plate: int, orientations: dict[float, Rect], bed: Bed,
           occupied: Sequence[PlatePlacement]) -> Iterator[PlatePlacement]:
    reserved = [placement.reserved_rect for placement in occupied if placement.reserved_rect is not None]
    xs = sorted({rect[0] for rect in bed.usable_rects} | {rect[2] for rect in reserved})
    ys = sorted({rect[1] for rect in bed.usable_rects} | {rect[3] for rect in reserved})
    for y in ys:
        for x in xs:
            regions = [rect for rect in bed.usable_rects if rect[0] <= x < rect[2] and rect[1] <= y < rect[3]]
            if not regions:
                continue
            for angle, (min_x, min_y, max_x, max_y) in orientations.items():
                rect = (x, y, x + (max_x - min_x), y + (max_y - min_y))
                if any(_contains(region, rect) for region in regions) and not any(_overlaps(rect, other) for other in reserved):
                    yield PlatePlacement(part_id, plate, angle, (x - min_x, y - min_y), rect)


def _plates(occupied: dict[int, list[PlatePlacement]], bed: Bed) -> list[Plate]:
    area = _usable_area(bed.usable_rects)
    return [Plate(index, tuple(placements), min(1, sum(_area(p.reserved_rect) for p in placements) / area))
            for index, placements in sorted(occupied.items())]


def _part_index(segments: Sequence[SegmentGeometry]) -> dict[str, SegmentGeometry]:
    parts = {part.id: part for part in segments}
    if len(parts) != len(segments):
        raise ValueError("packing requires unique part identifiers")
    return parts


def _check_allowance(allowance_mm: float) -> None:
    if not finite_number(allowance_mm) or allowance_mm < 0:
        raise ValueError("print allowance must be finite and non-negative")


def pack_segments(segments: Sequence[SegmentGeometry], bed: Bed, allowance_mm: float) -> list[Plate]:
    _check_allowance(allowance_mm)
    orientations = {part_id: _orientations(part, bed, allowance_mm) for part_id, part in _part_index(segments).items()}
    return pack_orientations(orientations, bed)


def pack_orientations(orientations: dict[str, dict[float, Rect]], bed: Bed) -> list[Plate]:
    """Pack precomputed, padded footprints in their local XY frames."""
    for part_id, poses in sorted(orientations.items()):
        if not poses:
            raise ValueError(f"part {part_id} does not fit the usable bed with its print allowance")
    order = sorted(orientations, key=lambda part_id: (-min(map(_area, orientations[part_id].values())), part_id))
    occupied: dict[int, list[PlatePlacement]] = {}
    for part_id in order:
        for index in range(len(occupied) + 1):
            placement = next(_place(part_id, index, orientations[part_id], bed, occupied.get(index, ())), None)
            if placement is not None:
                occupied.setdefault(index, []).append(placement)
                break
        else:
            raise ValueError(f"part {part_id} could not be placed on an empty plate")
    return _plates(occupied, bed)


def _finding(code: str, why: str, action: str, *part_ids: str) -> dict:
    return {"code": code, "why": why, "action": action, "part_ids": part_ids, "overridable": False}


def _validate_layout(segments: Sequence[SegmentGeometry], bed: Bed, allowance: float,
                     placements: Sequence[PlatePlacement]) -> tuple[dict[int, list[PlatePlacement]], list[dict]]:
    _check_allowance(allowance)
    parts = _part_index(segments)
    occupied: dict[int, list[PlatePlacement]] = {}
    findings = []
    seen = set()
    for pose in placements:
        part_id = pose.part_id
        if part_id not in parts:
            findings.append(_finding("unknown_part", f"Part {part_id} is not in the plan.", "Select a part in the plan.", part_id))
            continue
        if part_id in seen:
            findings.append(_finding("duplicate_part", f"Part {part_id} has multiple placements.", "Keep one placement for the part.", part_id))
            continue
        seen.add(part_id)
        if (type(pose.plate_index) is not int or pose.plate_index < 0 or not finite_number(pose.rotation_deg) or
            not isinstance(pose.translation_mm, (tuple, list)) or len(pose.translation_mm) != 2 or
            not all(finite_number(v) for v in pose.translation_mm)):
            findings.append(_finding("invalid_pose", f"Part {part_id} has an invalid plate or transform.",
                                     "Enter a non-negative plate index and finite XY and rotation.", part_id))
            continue
        bounds = rotated_bounds(parts[part_id].geometry.positives, pose.rotation_deg)
        x0, y0, z0 = bounds.min_mm
        x1, y1, z1 = bounds.max_mm
        if abs(z0) > _TOLERANCE_MM or z1 > bed.max_z_mm:
            findings.append(_finding("height_limit", f"Part {part_id} does not fit the printer's Z limits.",
                                     "Choose a printer with enough height and keep the part flat on the bed.", part_id))
            continue
        dx, dy = pose.translation_mm
        rect = (x0 + dx - allowance, y0 + dy - allowance, x1 + dx + allowance, y1 + dy + allowance)
        if not all(finite_number(v) for v in rect) or not any(_contains(region, rect) for region in bed.usable_rects):
            findings.append(_finding("outside_usable_bed", f"Part {part_id} and its allowance exceed the usable bed.",
                                     "Move or rotate the part inside an unobstructed usable region.", part_id))
            continue
        plate = occupied.setdefault(pose.plate_index, [])
        for other in plate:
            if other.reserved_rect is not None and _overlaps(rect, other.reserved_rect):
                findings.append(_finding("overlap", f"Parts {part_id} and {other.part_id} overlap on plate {pose.plate_index + 1}.",
                                         "Move one part or place it on another plate.", part_id, other.part_id))
        plate.append(replace(pose, rotation_deg=pose.rotation_deg % 360, translation_mm=(dx, dy), reserved_rect=rect))
    for part_id in sorted(parts.keys() - seen):
        findings.append(_finding("missing_part", f"Part {part_id} has no placement.", "Place the part on a plate.", part_id))
    return occupied, findings


def validate_placements(segments: Sequence[SegmentGeometry], bed: Bed, allowance_mm: float,
                        placements: Sequence[PlatePlacement]) -> list[dict]:
    """Check every submitted pose, deriving the reserved bounds from the geometry."""
    _, findings = _validate_layout(segments, bed, allowance_mm, placements)
    return findings


def reposition_plan(plan: ManufacturingPlan, bed: Bed, placements: Sequence[PlatePlacement]) -> tuple[ManufacturingPlan, list[dict]]:
    occupied, findings = _validate_layout(plan.parts, bed, plan.options.allowance_mm, placements)
    if findings:
        return plan, findings
    for plate in occupied.values():
        plate.sort(key=lambda placement: placement.part_id)
    return replace(plan, plates=tuple(_plates(occupied, bed)), placement_method="manual"), []


def _cut_rank(path: CutPath, options: SegmentationOptions) -> tuple:
    cuts = tuple(part.segment.station_range_mm[0] for part in path.parts[1:])
    penalty = sum(min((abs(cut - preferred) for preferred in options.preferred_stations_mm), default=0) for cut in cuts)
    return len(path.parts), penalty, cuts, tuple(part.id for part in path.parts)


def choose_plan(candidates: Sequence[CutPath], bed: Bed, options: SegmentationOptions) -> ManufacturingPlan:
    if not candidates:
        raise ValueError("there is no feasible cut path to pack")
    paths = sorted(candidates, key=lambda path: _cut_rank(path, options))
    if options.priority == "fewest_joints":
        path = paths[0]
        return ManufacturingPlan(path.parts, path.joints, tuple(pack_segments(path.parts, bed, options.allowance_mm)), options)
    if options.priority != "plate_utilization":
        raise ValueError("unknown manufacturing optimization priority")

    packed = [(path, tuple(pack_segments(path.parts, bed, options.allowance_mm))) for path in paths]
    path, plates = min(packed, key=lambda proposal: (
        len(proposal[1]), -min(plate.used_fraction for plate in proposal[1]), _cut_rank(proposal[0], options),
    ))
    return ManufacturingPlan(path.parts, path.joints, plates, options)
