"""Open pockets for transferring handlaid wooden ties to the roadbed."""

import math

from railwaffle.cad.build import to_build123d
from railwaffle.cad.primitives import Box
from railwaffle.cad.print_bounds import rotated_bounds
from railwaffle.manufacturing import printers

_FLOOR_MM = 1.2
_MARGIN_MM = 2.0


def build_tie_jig(model: dict, stock: tuple[float, float, float], clearance: float, printer: dict | None):
    sleepers = model["sleepers"]
    tie_length, tie_width, thickness = stock
    if not 0 <= clearance < sleepers["spacing_mm"] / 2:
        raise ValueError("tie jig clearance must be nonnegative and less than half the tie spacing")
    depth = thickness / 2
    height = _FLOOR_MM + depth
    poses = sleepers["poses"]
    skew = sleepers.get("skew_rad", [0.0] * len(poses))
    pockets = [Box(x, y, _FLOOR_MM, tie_width + 2 * clearance, tie_length + 2 * clearance,
                   depth + 0.01, heading + turn, "tie_pocket")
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
    return solid, {"min": [x0, y0, 0], "max": [x1, y1, height], "size": [x1 - x0, y1 - y0, height]}
