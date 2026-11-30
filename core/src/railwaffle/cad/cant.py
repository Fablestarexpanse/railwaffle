"""Grounded circular track with rigidly rolled metal-rail seats."""

import math
from dataclasses import dataclass

from railwaffle.cad.primitives import Box, sleeper_groups, track_base
from railwaffle.cad.print_bounds import convex_hull, rotated_bounds
from railwaffle.geometry.path import Pose, offset_point


@dataclass(frozen=True)
class Cant:
    roll_rad: float
    pivot_z: float

    def point(self, pose: Pose, along: float, across: float, z: float) -> tuple[float, float, float]:
        cosine, sine = math.cos(self.roll_rad), math.sin(self.roll_rad)
        lateral = across * cosine - (z - self.pivot_z) * sine
        x, y = offset_point(pose, lateral)
        return (x + along * math.cos(pose.heading), y + along * math.sin(pose.heading),
                self.pivot_z + across * sine + (z - self.pivot_z) * cosine)

    def up(self, heading: float) -> tuple[float, float, float]:
        sine = math.sin(self.roll_rad)
        return sine * math.sin(heading), -sine * math.cos(heading), math.cos(self.roll_rad)


class CantedCurve:
    def __init__(self, model: dict):
        path, params = model["centerline"], model["params"]
        self.cant = Cant(model["cant"]["roll_rad"], model["z"]["rail_top"])
        self.base = track_base(path["length_mm"], params["base_width_mm"], params["base_thickness_mm"],
                               path["radius_mm"], path["angle_rad"])
        self.groups = tuple(sleeper_groups(model))
        self.poses = tuple(Pose(*pose) for pose in model["sleepers"]["poses"])

    def _base_top(self, radius: float) -> float:
        base, cant = self.base, self.cant
        across = math.copysign(1, base.sweep) * ((base.r_in + base.r_out) / 2 - radius)
        return (cant.pivot_z + (base.height - cant.pivot_z) / math.cos(cant.roll_rad)
                + across * math.tan(cant.roll_rad))

    def _profile(self, pose: Pose, box: Box, along: float):
        d = -(box.x - pose.x) * math.sin(pose.heading) + (box.y - pose.y) * math.cos(pose.heading)
        left, right = d + box.width / 2, d - box.width / 2
        high = [self.cant.point(pose, along, across, box.z0 + box.height) for across in (left, right)]
        if box.z0 == 0:
            low = [(x, y, 0.0) for x, y, _ in reversed(high)]
        else:
            low = [self.cant.point(pose, along, across, box.z0) for across in (right, left)]
            # Keep the inclined contact faces but trim any wall that would lean
            # out past its bottom edge. At a rail seat this removes material
            # from the obstructing cheek, preserving clearance for the rolled foot.
            nx, ny = -math.sin(pose.heading), math.cos(pose.heading)
            slope = math.tan(self.cant.roll_rad)
            for index, (x, y, z) in enumerate(high):
                bx, by, _ = low[1 - index]
                delta = (bx - x) * nx + (by - y) * ny
                if (index == 0 and delta < 0) or (index == 1 and delta > 0):
                    high[index] = (bx, by, z + slope * delta)
        return high + low

    def dimensions(self, footprint: list) -> tuple[dict, list]:
        base = self.base
        base_heights = [self._base_top(radius) for radius in (base.r_in, base.r_out)]
        corners = [point for pose, group in zip(self.poses, self.groups, strict=True)
                   for box in group for along in (-box.length / 2, box.length / 2)
                   for point in self._profile(pose, box, along)]
        if min(base_heights) <= 0 or any(z < 0 for _, _, z in corners):
            raise ValueError("Cant brings part of the printable geometry to or below the bed")
        outline = convex_hull([*footprint, *((x, y) for x, y, _ in corners)])
        bounds = rotated_bounds((base,), 0)
        xs, ys, zs = zip(*corners)
        low = [min(min(xs), bounds.min_mm[0]), min(min(ys), bounds.min_mm[1]), 0.0]
        high = [max(max(xs), bounds.max_mm[0]), max(max(ys), bounds.max_mm[1]), max(max(zs), *base_heights)]
        return {"min": low, "max": high, "size": [hi - lo for lo, hi in zip(low, high, strict=True)]}, outline

    def solid(self):
        from build123d import Axis, Face, Wire, extrude, revolve

        base = self.base
        angle = min(base.start, base.start + base.sweep)
        radii = (base.r_in, base.r_out)
        section = [(radius, 0.0) for radius in radii] + [
            (radius, self._base_top(radius)) for radius in reversed(radii)]
        vertices = [(base.cx + r * math.cos(angle), base.cy + r * math.sin(angle), z) for r, z in section]
        floor = revolve(Face(Wire.make_polygon(vertices)), axis=Axis((base.cx, base.cy, 0), (0, 0, 1)),
                        revolution_arc=math.degrees(abs(base.sweep)))
        details = []
        for pose, group in zip(self.poses, self.groups, strict=True):
            direction = math.cos(pose.heading), math.sin(pose.heading), 0
            for box in group:
                wire = Wire.make_polygon(self._profile(pose, box, -box.length / 2))
                details.append(extrude(Face(wire), amount=box.length, dir=direction))
        solid = floor.fuse(*details).clean()
        if len(solid.solids()) != 1 or not solid.is_valid or solid.volume <= 0:
            raise ValueError("Canted track did not form one valid solid")
        return solid
