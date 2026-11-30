"""Grounded track with rolled metal-rail seats."""

import math
from dataclasses import dataclass

from railwaffle.cad.build import ARC_CHORD_TOL_MM
from railwaffle.cad.primitives import Box, sleeper_groups, track_base
from railwaffle.cad.print_bounds import convex_hull, rotated_bounds
from railwaffle.geometry.path import Pose, offset_point
from railwaffle.geometry.transition import Transition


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


@dataclass(frozen=True)
class CantProfile:
    start_sine: float
    end_sine: float
    length: float
    pivot_z: float

    def at(self, station: float) -> Cant:
        u = station / self.length
        blend = u * u * (3 - 2 * u)
        sine = self.start_sine * (1 - blend) + self.end_sine * blend
        return Cant(math.asin(sine), self.pivot_z)

    def gauge_line_length(self, path: Transition, distance: float) -> float:
        # Arc-length derivative of the railhead line after rolling about the
        # centerline. Simpson integration is over the normalized station.
        def speed(i):
            u = i / 64
            roll = self.at(path.length * u).roll_rad
            rate = (self.end_sine - self.start_sine) * 6 * u * (1 - u) / (path.length * math.cos(roll))
            curvature = path.curvature_at(path.length * u)
            return math.hypot(1 - curvature * distance * math.cos(roll), distance * rate)

        weighted = speed(0) + speed(64) + math.fsum((4 if i % 2 else 2) * speed(i) for i in range(1, 64))
        return path.length * weighted / (3 * 64)


class BankedTrack:
    def __init__(self, model: dict):
        path, params, cant = model["centerline"], model["params"], model["cant"]
        roll = cant.get("roll_rad", 0.0)
        self.profile = CantProfile(math.sin(cant.get("start_roll_rad", roll)), math.sin(cant.get("end_roll_rad", roll)),
                                   path["length_mm"], model["z"]["rail_top"])
        self.base_thickness = params["base_thickness_mm"]
        self.half_width = params["base_width_mm"] / 2
        self.transition = Transition.from_centerline(path) if path["kind"] == "transition" else None
        self.base = None if self.transition else track_base(
            path["length_mm"], params["base_width_mm"], self.base_thickness, path["radius_mm"], path["angle_rad"],
        )
        self.groups = tuple(sleeper_groups(model))
        self.poses = tuple(Pose(*pose) for pose in model["sleepers"]["poses"])
        self.cants = tuple(self.profile.at(s) for s in model["sleepers"]["stations_mm"])

    def _base_top(self, across: float, cant: Cant) -> float:
        return (cant.pivot_z + (self.base_thickness - cant.pivot_z) / math.cos(cant.roll_rad)
                + across * math.tan(cant.roll_rad))

    def _transition_sections(self):
        path = self.transition
        half_width = self.half_width
        peak = path.peak_curvature
        xy_bound = path.length * (half_width * abs(path.end_curvature - path.start_curvature)
                                  + (1 + half_width * peak) * peak * path.length)
        count = max(24, math.ceil(path.length / 4), math.ceil(math.sqrt(xy_bound / (8 * ARC_CHORD_TOL_MM))))
        sections = []
        for i in range(count + 1):
            station = path.length * (i / count)
            pose, cant = path.pose_at(station), self.profile.at(station)
            edges = [(*offset_point(pose, d), self._base_top(d, cant)) for d in (-half_width, half_width)]
            sections.append([*edges, *((x, y, 0) for x, y, _ in reversed(edges))])
        return sections

    def _profile(self, pose: Pose, box: Box, along: float, cant: Cant):
        d = -(box.x - pose.x) * math.sin(pose.heading) + (box.y - pose.y) * math.cos(pose.heading)
        left, right = d + box.width / 2, d - box.width / 2
        high = [cant.point(pose, along, across, box.z0 + box.height) for across in (left, right)]
        if box.z0 == 0:
            low = [(x, y, 0.0) for x, y, _ in reversed(high)]
        else:
            low = [cant.point(pose, along, across, box.z0) for across in (right, left)]
            # Keep the inclined contact faces but trim any wall that would lean
            # out past its bottom edge. At a rail seat this removes material
            # from the obstructing cheek, preserving clearance for the rolled foot.
            nx, ny = -math.sin(pose.heading), math.cos(pose.heading)
            slope = math.tan(cant.roll_rad)
            for index, (x, y, z) in enumerate(high):
                bx, by, _ = low[1 - index]
                delta = (bx - x) * nx + (by - y) * ny
                if (index == 0 and delta < 0) or (index == 1 and delta > 0):
                    high[index] = (bx, by, z + slope * delta)
        return high + low

    def dimensions(self, footprint: list) -> tuple[dict, list]:
        corners = [point for pose, group, cant in zip(self.poses, self.groups, self.cants, strict=True)
                   for box in group for along in (-box.length / 2, box.length / 2)
                   for point in self._profile(pose, box, along, cant)]
        if self.transition:
            end = self.transition.pose_at(self.transition.length)
            if any(x < -1e-8 or (x - end.x) * math.cos(end.heading) + (y - end.y) * math.sin(end.heading) > 1e-8
                   for x, y, _ in corners):
                raise ValueError("A canted sleeper crosses a joint face")
            base_points = [point for section in self._transition_sections() for point in section[:2]]
            base_heights = [z for _, _, z in base_points]
            footprint = [*footprint, *((x, y) for x, y, _ in base_points)]
        else:
            base_heights = [self._base_top(d, self.profile.at(0)) for d in (-self.half_width, self.half_width)]
            bounds = rotated_bounds((self.base,), 0)
            base_points = [(*point[:2], 0.0) for point in (bounds.min_mm, bounds.max_mm)]
        if min(base_heights) <= 0 or any(z < 0 for _, _, z in corners):
            raise ValueError("Cant brings part of the printable geometry to or below the bed")
        outline = convex_hull([*footprint, *((x, y) for x, y, _ in corners)])
        xs, ys, zs = zip(*corners, *base_points)
        low = [min(xs), min(ys), 0.0]
        high = [max(xs), max(ys), max(max(zs), *base_heights)]
        return {"min": low, "max": high, "size": [hi - lo for lo, hi in zip(low, high, strict=True)]}, outline

    def _floor(self):
        from build123d import Axis, Face, Solid, Wire, revolve

        if self.transition:
            return Solid.make_loft([Wire.make_polygon(section) for section in self._transition_sections()], ruled=True)
        base = self.base
        angle = min(base.start, base.start + base.sweep)
        radii = (base.r_in, base.r_out)
        sign = math.copysign(1, base.sweep)
        cant = self.profile.at(0)
        section = [(radius, 0.0) for radius in radii] + [
            (radius, self._base_top(sign * ((base.r_in + base.r_out) / 2 - radius), cant))
            for radius in reversed(radii)]
        vertices = [(base.cx + r * math.cos(angle), base.cy + r * math.sin(angle), z) for r, z in section]
        return revolve(Face(Wire.make_polygon(vertices)), axis=Axis((base.cx, base.cy, 0), (0, 0, 1)),
                       revolution_arc=math.degrees(abs(base.sweep)))

    def solid(self):
        from build123d import Face, Wire, extrude

        floor = self._floor()
        details = []
        for pose, group, cant in zip(self.poses, self.groups, self.cants, strict=True):
            direction = math.cos(pose.heading), math.sin(pose.heading), 0
            for box in group:
                wire = Wire.make_polygon(self._profile(pose, box, -box.length / 2, cant))
                details.append(extrude(Face(wire), amount=box.length, dir=direction))
        solid = floor.fuse(*details).clean()
        if len(solid.solids()) != 1 or not solid.is_valid or solid.volume <= 0:
            raise ValueError("Canted track did not form one valid solid")
        return solid
