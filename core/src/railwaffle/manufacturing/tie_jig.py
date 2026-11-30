"""Open pockets for transferring handlaid wooden ties to the roadbed."""

import math
from dataclasses import dataclass, replace

from railwaffle.cad.build import to_build123d
from railwaffle.cad.primitives import Bore, Box, PolygonPrism
from railwaffle.cad.print_bounds import rotated_bounds
from railwaffle.geometry.path import Arc, Line, Pose, offset_point
from railwaffle.geometry.transition import Transition
from railwaffle.manufacturing import printers

_FLOOR_MM = 1.2
_MARGIN_MM = 2.0
_CUT_OVERRUN_MM = 0.01
_MARK_CHORD_TOL_MM = 0.005


@dataclass(frozen=True)
class TieJigOptions:
    port_diameter_mm: float | None = None
    mark_width_mm: float | None = None
    mark_depth_mm: float = 0.3
    floor_mm: float = _FLOOR_MM
    pocket_depth_mm: float | None = None
    minimum_wall_mm: float | None = None

    @classmethod
    def read(cls, raw: dict | None):
        if raw is None:
            return cls()
        if not isinstance(raw, dict) or raw.keys() - cls.__dataclass_fields__.keys():
            raise ValueError("tie_jig_options must be an object containing known jig options")
        optional = {"port_diameter_mm", "mark_width_mm", "pocket_depth_mm", "minimum_wall_mm"}
        values = {}
        for key, value in raw.items():
            if value is None and key in optional:
                continue
            if type(value) not in (int, float) or not math.isfinite(value) or value < 0 or (value == 0 and key != "minimum_wall_mm"):
                raise ValueError(f"tie jig {key} must be {'nonnegative' if key == 'minimum_wall_mm' else 'positive'} and finite")
            values[key] = float(value)
        return cls(**values)


def _require_pocket_walls(pockets: list[Box], minimum: float) -> None:
    from manifold3d import CrossSection, OpType

    # Expanding each pocket by half the required gap turns a thin wall into an overlap.
    # A small tolerance allows a wall exactly at the requested thickness.
    offset = max(0, (minimum - 1e-5) / 2)
    regions = [CrossSection.square((pocket.length, pocket.width), center=True).offset(offset, circular_segments=128)
               .rotate(math.degrees(pocket.heading)).translate((pocket.x, pocket.y)) for pocket in pockets]
    union = CrossSection.batch_boolean(regions, OpType.Add)
    if len(union.decompose()) != len(regions):
        raise ValueError(f"Tie jig walls between pockets are thinner than {minimum:g} mm. Reduce tie width or clearance, or increase spacing or radius.")


def _centerline_outline(centerline: dict, width: float, extension: float):
    half_width = width / 2
    if centerline["kind"] == "transition":
        path = Transition.from_centerline(centerline)
        outline = path.outline(half_width, _MARK_CHORD_TOL_MM)
        middle = len(outline) // 2
        right, left = outline[:middle], outline[middle:][::-1]
    else:
        if centerline["kind"] == "curve":
            path = Arc(centerline["radius_mm"], centerline["angle_rad"])
            steps = max(1, math.ceil(abs(path.angle) * math.sqrt((path.radius + half_width) / (8 * _MARK_CHORD_TOL_MM))))
        else:
            path = Line(centerline["length_mm"])
            steps = 1
        samples = [path.pose_at(path.length * (i / steps)) for i in range(steps + 1)]
        right = tuple(offset_point(pose, -half_width) for pose in samples)
        left = tuple(offset_point(pose, half_width) for pose in samples)

    # On a wrapping arc the end tangents can cross each other inside the tray.
    if isinstance(path, Arc) and abs(path.angle) > math.pi:
        return (*right, *reversed(left))
    start, end = path.pose_at(0), path.pose_at(path.length)
    start = Pose(start.x - extension * math.cos(start.heading), start.y - extension * math.sin(start.heading), start.heading)
    end = Pose(end.x + extension * math.cos(end.heading), end.y + extension * math.sin(end.heading), end.heading)
    return (offset_point(start, -half_width), *right, offset_point(end, -half_width),
            offset_point(end, half_width), *reversed(left), offset_point(start, half_width))


def _centerline_cuts(model: dict, tray: Box, pockets: list[Box], options: TieJigOptions):
    from build123d import Compound

    depth = options.mark_depth_mm
    outline = _centerline_outline(model["centerline"], options.mark_width_mm, math.hypot(tray.length, tray.width))
    groove = PolygonPrism(outline, tray.height - depth, depth + _CUT_OVERRUN_MM, "centerline_groove")
    # Recess the groove into each pocket floor without undercutting the separators.
    floor_groove = replace(groove, z0=options.floor_mm - depth)
    pocket_mask = Compound(children=[to_build123d([replace(pocket, z0=floor_groove.z0, height=groove.height)])
                                     for pocket in pockets])
    inset_cuts = to_build123d([floor_groove]).intersect(pocket_mask)
    return [to_build123d([groove]), *(inset_cuts or [])]


def build_tie_jig(model: dict, stock: tuple[float, float, float], clearance: float, printer: dict | None,
                  options: TieJigOptions):
    sleepers = model["sleepers"]
    tie_length, tie_width, thickness = stock
    if not 0 <= clearance < sleepers["spacing_mm"] / 2:
        raise ValueError("tie jig clearance must be nonnegative and less than half the tie spacing")
    floor = options.floor_mm
    depth = thickness / 2 if options.pocket_depth_mm is None else options.pocket_depth_mm
    if depth >= thickness:
        raise ValueError("Tie jig pocket depth must leave some wood above the tray for transfer tape")
    height = floor + depth
    minimum = options.minimum_wall_mm
    if minimum is None:
        minimum = printer["nozzle_mm"] if printer is not None else 0.4
    if options.port_diameter_mm is not None:
        if options.port_diameter_mm >= min(tie_width, tie_length):
            raise ValueError("Push-out port diameter must be smaller than both wood tie dimensions")
        if (min(tie_width, tie_length) + 2 * clearance - options.port_diameter_mm) / 2 < minimum:
            raise ValueError(f"Push-out ports must leave at least {minimum:g} mm to the edge of each pocket. Use a smaller diameter.")
    if options.mark_width_mm is not None and (options.mark_width_mm > 2 or options.mark_depth_mm >= floor):
        raise ValueError("The centerline groove must be at most 2 mm wide and shallower than the tray floor")
    poses = sleepers["poses"]
    skew = sleepers.get("skew_rad", [0.0] * len(poses))
    pockets = [Box(x, y, floor, tie_width + 2 * clearance, tie_length + 2 * clearance,
                   depth + _CUT_OVERRUN_MM, heading + turn, "tie_pocket")
               for (x, y, heading), turn in zip(poses, skew, strict=True)]
    bounds = rotated_bounds(pockets, 0)
    x0, y0 = (coordinate - _MARGIN_MM for coordinate in bounds.min_mm[:2])
    x1, y1 = (coordinate + _MARGIN_MM for coordinate in bounds.max_mm[:2])
    if printer is not None:
        fit = printers.fit([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], height, printer)
        if not fit["fits"]:
            raise ValueError("Tie jig does not fit the selected printer. " + fit["reason"])

    tray = Box((x0 + x1) / 2, (y0 + y1) / 2, 0, x1 - x0, y1 - y0, height, 0, "tie_jig")
    blank = to_build123d([tray])
    solid = blank.cut(*(to_build123d([pocket]) for pocket in pockets)).clean()
    removed = depth * sum(pocket.length * pocket.width for pocket in pockets)
    if not math.isclose(blank.volume - solid.volume, removed, rel_tol=1e-7, abs_tol=1e-7):
        raise ValueError("Tie jig pockets overlap. Reduce clearance or tie width, or increase tie spacing or radius.")
    if minimum > 0:
        _require_pocket_walls(pockets, minimum)
    extra_cuts = []
    if options.port_diameter_mm is not None:
        extra_cuts.extend(to_build123d([Bore(x, y, options.port_diameter_mm / 2, -_CUT_OVERRUN_MM,
                                            floor + 2 * _CUT_OVERRUN_MM)]) for x, y, _ in poses)
    if options.mark_width_mm is not None:
        extra_cuts.extend(_centerline_cuts(model, tray, pockets, options))
    if extra_cuts:
        solid = solid.cut(*extra_cuts).clean()
    return solid, {"min": [x0, y0, 0], "max": [x1, y1, height], "size": [x1 - x0, y1 - y0, height]}
