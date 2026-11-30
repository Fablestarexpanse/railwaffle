"""A grounded adapter for compatible measured metal rail interfaces."""

from dataclasses import dataclass

from railwaffle.cad.print_bounds import Bounds
from railwaffle.manufacturing.connectors import finite_number


_RAIL_FIELDS = {
    "gauge_mm": "track gauge", "rail_height_mm": "rail height", "rail_head_width_mm": "railhead width",
    "rail_foot_width_mm": "rail foot width",
}


@dataclass(frozen=True)
class CommercialAdapter:
    length_mm: float
    width_mm: float
    seat_end_heights_mm: tuple[float, float]
    centre_offset_mm: float
    seat_gap_mm: float
    shoulder_height_mm: float
    shoulder_width_mm: float
    joiner_relief_mm: float
    joiner_depth_mm: float

    requires_flat = True

    def seat(self, x: float) -> float:
        t = x / self.length_mm
        start, end = self.seat_end_heights_mm
        return start + (end - start) * t**2 * (3 - 2*t)

    def _slope(self, x: float) -> float:
        t = x / self.length_mm
        start, end = self.seat_end_heights_mm
        return 6 * (end - start) * t * (1 - t) / self.length_mm

    @property
    def expected_bounds(self) -> Bounds:
        end = self.length_mm
        relief = self.joiner_relief_mm
        top = max(max(self.seat_end_heights_mm) - self.joiner_depth_mm,
                  max(self.seat(relief), self.seat(end - relief)) + self.shoulder_height_mm)
        return Bounds((0.0, -self.width_mm / 2, 0.0), (end, self.width_mm / 2, top))

    def solid(self):
        from build123d import Edge, Face, Wire, extrude

        def strip(start, end, ymin, width, offset):
            run = (end - start) / 3
            a, b = self.seat(start) + offset, self.seat(end) + offset
            top = Edge.make_bezier((end, ymin, b), (end - run, ymin, b - run * self._slope(end)),
                                   (start + run, ymin, a + run * self._slope(start)), (start, ymin, a))
            base_start, base_end = (start, ymin, 0), (end, ymin, 0)
            side = Wire([Edge.make_line(base_start, base_end), Edge.make_line(base_end, top.start_point()),
                         top, Edge.make_line(top.end_point(), base_start)])
            return extrude(Face(side), amount=width, dir=(0, 1, 0))

        first, last = self.joiner_relief_mm, self.length_mm - self.joiner_relief_mm
        y = -self.width_mm / 2
        main = strip(first, last, y, self.width_mm, 0)
        ends = [strip(lo, hi, y, self.width_mm, -self.joiner_depth_mm)
                for lo, hi in ((0, first), (last, self.length_mm))]
        shoulders = [
            strip(first, last, side * self.centre_offset_mm + face - self.shoulder_width_mm / 2,
                  self.shoulder_width_mm, self.shoulder_height_mm)
            for side in (-1, 1)
            for face in (-(self.seat_gap_mm + self.shoulder_width_mm) / 2,
                         (self.seat_gap_mm + self.shoulder_width_mm) / 2)
        ]
        shape = main.fuse(*ends, *shoulders).clean()
        if len(shape.solids()) != 1 or not shape.is_valid:
            raise ValueError("Adapter did not form one printable solid")
        return shape


def build_adapter(start: dict, end: dict, defaults: dict, *, length_mm: float, max_grade_percent: float,
                  seat_clearance_mm: float, joiner_relief_mm: float, joiner_depth_mm: float) -> tuple[CommercialAdapter, dict]:
    options = (length_mm, max_grade_percent, seat_clearance_mm, joiner_relief_mm, joiner_depth_mm)
    if not all(finite_number(value) for value in options) or min(length_mm, max_grade_percent, joiner_relief_mm, joiner_depth_mm) <= 0:
        raise ValueError("Adapter dimensions and grade limit must be finite. Use positive length and joiner relief dimensions.")
    if seat_clearance_mm < 0:
        raise ValueError("Rail seat clearance must be zero or greater")
    if length_mm <= 2 * joiner_relief_mm:
        raise ValueError("Leave room for the rail seats between the two joiner recesses")
    ends = (start, end)
    dim = tuple(profile["dimensions"] for profile in ends)
    for name, values in zip(("A", "B"), dim, strict=True):
        missing = [label for key, label in (*_RAIL_FIELDS.items(), ("connection_height_mm", "rail-top connection height"))
                   if key not in values]
        if missing:
            raise ValueError(f"End {name} needs measured {', '.join(missing)}")
    rail = {}
    for key, label in _RAIL_FIELDS.items():
        low = max(v[key] - record["uncertainty_mm"] for record, v in zip(ends, dim, strict=True))
        high = min(v[key] + record["uncertainty_mm"] for record, v in zip(ends, dim, strict=True))
        if low > high:
            raise ValueError(f"The measured {label} ranges do not overlap")
        # Keep any matched setting within the interval, preferably near both readings.
        rail[key] = max(low, min(high, (dim[0][key] + dim[1][key]) / 2))
    top = tuple(values["connection_height_mm"] for values in dim)
    seat = tuple(z - rail["rail_height_mm"] for z in top)
    if min(seat) - joiner_depth_mm < 0.8:
        raise ValueError("Joiner relief leaves less than 0.8 mm of base thickness. Check rail-top height or reduce relief depth.")
    grade = 150 * abs(top[1] - top[0]) / length_mm
    if grade > max_grade_percent:
        raise ValueError(f"Peak grade {grade:g}% is above the {max_grade_percent:g}% limit. Increase adapter length.")
    centres = (rail["gauge_mm"] + rail["rail_head_width_mm"]) / 2
    gap = rail["rail_foot_width_mm"] + 2*seat_clearance_mm
    shoulder_width = defaults["shoulder_width_mm"]
    if 2 * centres <= gap + 2*shoulder_width:
        raise ValueError("The two rail seats and their shoulders overlap")
    width = max(2*centres + gap + 2*shoulder_width, *(values.get("roadbed_width_mm", 0) for values in dim))
    shape = CommercialAdapter(length_mm, width, seat, centres, gap, defaults["shoulder_height_mm"],
                              shoulder_width, joiner_relief_mm, joiner_depth_mm)
    return shape, {
        **rail, "ends": list(ends), "rail_top_end_heights_mm": list(top), "length_mm": length_mm,
        "body_width_mm": width, "peak_grade_percent": grade, "max_grade_percent": max_grade_percent,
        "seat_clearance_mm": seat_clearance_mm, "seat_gap_mm": gap,
        "joiner_relief_mm": joiner_relief_mm, "joiner_depth_mm": joiner_depth_mm,
    }
