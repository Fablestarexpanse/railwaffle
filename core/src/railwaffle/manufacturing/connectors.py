"""Flat tongue and open-top slot in the local end frames of the track."""

import hashlib
import math
from dataclasses import dataclass, replace
from typing import TYPE_CHECKING

from railwaffle.cad.build import to_build123d
from railwaffle.cad.primitives import AnnularSector, Bore, Box, PolygonPrism
from railwaffle.cad.print_bounds import Bounds, Primitive, rotated_bounds
from railwaffle.manufacturing.bed import Bed, Placement
from railwaffle.manufacturing.segments import Endpoint, Segment, slice_track

if TYPE_CHECKING:
    from build123d import Shape

_OVERRUN_MM = 0.01
_EPSILON_MM = 1e-6
MIN_JOINER_CLEARANCE_MM = 0.30
DEFAULT_JOINER_CLEARANCE_MM = 0.40


@dataclass(frozen=True)
class ConnectorProvenance:
    kind: str
    printer_id: str | None = None
    nozzle_mm: float | None = None
    material: str | None = None
    measurement_ref: str | None = None


@dataclass(frozen=True)
class ConnectorSpec:
    style: str = "none"
    tongue_width_mm: float | None = None
    tongue_length_mm: float | None = None
    height_mm: float | None = None
    clearance_mm: float | None = None
    provenance: ConnectorProvenance | None = None


@dataclass(frozen=True)
class EndConnector:
    endpoint_id: str
    role: str
    geometry: Box | PolygonPrism


@dataclass(frozen=True)
class PrintableGeometry:
    positives: tuple[Primitive, ...]
    slots: tuple[Box | Bore | PolygonPrism, ...]
    expected_bounds: Bounds
    requires_flat: bool = False

    def solid(self) -> "Shape":
        part = to_build123d(self.positives)
        if len(part.solids()) != 1 or not part.is_valid or part.volume <= 0:
            raise ValueError("connector did not fuse to one valid solid")
        for cutter in self.slots:
            cut = part - to_build123d([cutter])
            if cut is None or len(cut.solids()) != 1 or not cut.is_valid or not 0 < cut.volume < part.volume:
                raise ValueError("cut must remove material without detaching or invalidating the base")
            part = cut
        return part


@dataclass(frozen=True)
class SegmentGeometry:
    id: str
    segment: Segment
    geometry: PrintableGeometry
    ends: tuple[EndConnector, ...]
    placement: Placement | None = None


def finite_number(value: object) -> bool:
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)


def _dimensions(spec: ConnectorSpec) -> tuple[float, float, float, float]:
    values = (spec.tongue_width_mm, spec.tongue_length_mm, spec.height_mm, spec.clearance_mm)
    if not all(finite_number(value) for value in values):
        raise ValueError("connector width, length, height, and clearance must be finite numbers")
    width, length, height, clearance = (float(value) for value in values)
    if min(width, length, height) <= 0:
        raise ValueError("connector dimensions must be positive")
    if clearance < MIN_JOINER_CLEARANCE_MM:
        raise ValueError("connector clearance must be at least 0.30 mm per side and at the back")
    return width, length, height, clearance


def validate_connector(spec: ConnectorSpec, bed: Bed | None = None, material: str | None = None) -> None:
    if spec.style == "none":
        return
    if spec.style != "top_slot":
        raise ValueError("connector style must be none or top_slot")
    _dimensions(spec)
    provenance = spec.provenance
    if provenance is None or provenance.kind not in ("user_experimental", "measured"):
        raise ValueError("enter experimental dimensions or provide a measured connector calibration")
    if provenance.kind == "measured":
        details = (provenance.printer_id, provenance.material, provenance.measurement_ref)
        if not all(isinstance(value, str) and value.strip() for value in details) or not (
            finite_number(provenance.nozzle_mm) and provenance.nozzle_mm > 0
        ):
            raise ValueError("measured calibration requires a printer, nozzle, material, and measurement reference")
        if bed is not None and (bed.printer_id, bed.nozzle_mm, material) != (
            provenance.printer_id, provenance.nozzle_mm, provenance.material,
        ):
            raise ValueError("measured calibration does not match the selected printer, nozzle, and material")


def _end_box(endpoint: Endpoint, start: float, end: float, width: float, z: float, height: float, role: str) -> Box:
    x, y, _ = endpoint.position
    heading = 0.0 if role == "slot" else math.atan2(endpoint.tangent[1], endpoint.tangent[0])
    center = (start + end) / 2
    return Box(x + center * math.cos(heading), y + center * math.sin(heading), z, end - start, width, height, heading, role)


def _check_lateral_support(base: Primitive, width: float, reach: float, end: Endpoint, *, incoming: bool) -> None:
    if isinstance(base, AnnularSector):
        radius = abs(base.cy)
        clearance = min(radius - width / 2 - base.r_in, base.r_out - math.hypot(radius + width / 2, reach))
    elif isinstance(base, PolygonPrism):
        from manifold3d import CrossSection

        start, stop = (0.0, reach) if incoming else (-reach, 0.0)
        # Check the connector's inboard portion with a small lateral margin.
        box = _end_box(end, start, stop, width + 2 * _OVERRUN_MM, 0, base.height,
                       "slot" if incoming else "tongue")
        rectangle = (CrossSection.square((box.length, box.width), center=True)
                     .rotate(math.degrees(box.heading)).translate((box.x, box.y)))
        if (rectangle - CrossSection([base.points])).area() <= _EPSILON_MM:
            return
        clearance = 0.0
    else:
        clearance = (base.width - width) / 2
    if clearance <= _EPSILON_MM:
        raise ValueError("connector exceeds the base width or would cut through a side wall")


def apply_connectors(segment: Segment, spec: ConnectorSpec, joins: tuple[bool, bool]) -> SegmentGeometry:
    """Apply an incoming slot and outgoing tongue to the requested internal ends."""
    positives = segment.primitives
    slots: tuple[Box | Bore, ...] = segment.holes
    ends = []
    part_id = segment.id
    if spec.style != "none" and any(joins):
        validate_connector(spec)
        width, length, height, clearance = _dimensions(spec)
        base = positives[0]
        if height > base.height:
            raise ValueError("connector height exceeds base thickness")
        incoming, outgoing = joins
        first, last = segment.endpoints
        if incoming:
            slot_depth = length + clearance
            _check_lateral_support(base, width + 2 * clearance, slot_depth, first, incoming=True)
            first_sleeper = next(p for p in positives if p.role in ("sleeper", "concrete_tie", "skew_tie"))
            if slot_depth + _EPSILON_MM >= rotated_bounds([first_sleeper], 0).min_mm[0]:
                raise ValueError("slot reaches the first sleeper; use a shorter connector or another cut")
            slot = _end_box(first, -_OVERRUN_MM, slot_depth, width + 2 * clearance,
                            -_OVERRUN_MM, base.height + 2 * _OVERRUN_MM, "slot")
            if isinstance(base, PolygonPrism) or (isinstance(base, AnnularSector) and abs(base.sweep) > math.pi):
                for sleeper in (part for part in positives if part.role in ("sleeper", "concrete_tie", "skew_tie")):
                    lo, hi = (bounds := rotated_bounds([sleeper], 0)).min_mm, bounds.max_mm
                    if lo[0] <= slot_depth and hi[0] >= -_OVERRUN_MM and lo[1] <= slot.width / 2 and hi[1] >= -slot.width / 2:
                        raise ValueError("slot can intersect a returning sleeper on the curve; choose another cut")
            slots = (*slots, slot)
            ends.append(EndConnector(first.id, "slot", slot))
        if outgoing:
            overlap = min(length / 2, 1.0)
            _check_lateral_support(base, width, overlap, last, incoming=False)
            tongue = _end_box(last, -overlap, length, width, 0, height, "tongue")
            positives = (*positives, tongue)
            ends.append(EndConnector(last.id, "tongue", tongue))
        digest = f"{segment.id}:top_slot/1:{incoming}:{outgoing}:{width}:{length}:{height}:{clearance}"
        part_id = hashlib.sha256(digest.encode()).hexdigest()[:16]
    return SegmentGeometry(part_id, segment, PrintableGeometry(positives, slots, rotated_bounds(positives, 0)), tuple(ends))


def fastened_track(model: dict) -> SegmentGeometry:
    segment, = slice_track(model, ())
    joiner = model.get("end_joiner")
    if joiner is None:
        part = apply_connectors(segment, ConnectorSpec(), (False, False))
    elif joiner.get("style") == "dovetail":
        return _dovetail(segment, joiner)
    else:
        spec = ConnectorSpec("top_slot", joiner["tongue_width_mm"], joiner["tongue_length_mm"],
                             joiner["height_mm"], joiner["clearance_mm"], ConnectorProvenance("user_experimental"))
        mode = joiner["mode"]
        part = apply_connectors(segment, spec, (mode in ("both", "socket"), mode in ("both", "tongue")))
    return replace(part, geometry=replace(part.geometry, requires_flat=True))


def _symmetric_outline(stations: tuple[tuple[float, float], ...]) -> tuple[tuple[float, float], ...]:
    return tuple((x, -width) for x, width in stations) + tuple(reversed(stations))


def dovetail_socket_offset(width: float, neck: float, length: float, clearance: float) -> tuple[float, float]:
    """Convert perpendicular flank clearance to a transverse XY offset."""
    slope = (width - neck) / (2 * length)
    return slope, clearance * math.hypot(1, slope)


def _dovetail(segment: Segment, joiner: dict) -> SegmentGeometry:
    length = joiner["tongue_length_mm"]
    height = joiner["height_mm"]
    tip = joiner["tongue_width_mm"] / 2
    neck = joiner["neck_width_mm"] / 2
    clearance = joiner["clearance_mm"]
    positives = segment.primitives
    slots = segment.holes
    ends = []
    first, last = segment.endpoints
    if joiner["mode"] in ("both", "socket"):
        # Open through the base so the tab can drop in vertically and both
        # parts print with their profile walls vertical.
        slope, offset = dovetail_socket_offset(2 * tip, 2 * neck, length, clearance)
        outline = _symmetric_outline(((-_OVERRUN_MM, neck + offset - slope * _OVERRUN_MM),
                                      (length + clearance, tip + offset + slope * clearance)))
        socket = PolygonPrism(outline, -_OVERRUN_MM, height + 2 * _OVERRUN_MM, "slot")
        slots = (*slots, socket)
        ends.append(EndConnector(first.id, "slot", socket))
    if joiner["mode"] in ("both", "tongue"):
        x = last.position[0]
        outline = _symmetric_outline(((x - min(1, x / 2), neck), (x, neck), (x + length, tip)))
        tongue = PolygonPrism(outline, 0.0, height, "tongue")
        positives = (*positives, tongue)
        ends.append(EndConnector(last.id, "tongue", tongue))
    return SegmentGeometry(segment.id, segment, PrintableGeometry(positives, slots, rotated_bounds(positives, 0), True),
                           tuple(ends))


def build_connector_coupon(spec: ConnectorSpec) -> dict[str, PrintableGeometry]:
    """Build two flat mating specimens using the selected production dimensions."""
    validate_connector(spec)
    if spec.style != "top_slot":
        raise ValueError("select top_slot to generate a connector coupon")
    width, length, height, clearance = _dimensions(spec)
    depth = length + clearance + 5
    coupon_width = width + 2 * clearance + 10
    thickness = height + 1
    tongue = Box(length / 4, 0, 0, length * 1.5, width, height, 0, "tongue")
    tongue_base = Box(-depth / 2, 0, 0, depth, coupon_width, thickness, 0, "base")
    slot_base = Box(depth / 2, 0, 0, depth, coupon_width, thickness, 0, "base")
    slot = Box((length + clearance - _OVERRUN_MM) / 2, 0, -_OVERRUN_MM,
               length + clearance + _OVERRUN_MM, width + 2 * clearance, thickness + 2 * _OVERRUN_MM, 0, "slot")
    return {
        "tongue": PrintableGeometry((tongue_base, tongue), (), rotated_bounds([tongue_base, tongue], 0)),
        "socket": PrintableGeometry((slot_base,), (slot,), rotated_bounds([slot_base], 0)),
    }
