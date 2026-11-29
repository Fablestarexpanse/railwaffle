"""Plan-level track paths. Units: mm, radians. Start at origin heading +X; + angle/offset = left."""
import math
from dataclasses import dataclass
from typing import NamedTuple


class Pose(NamedTuple):
    x: float
    y: float
    heading: float


def offset_point(pose: Pose, d: float) -> tuple[float, float]:
    return (pose.x - d * math.sin(pose.heading), pose.y + d * math.cos(pose.heading))


def sleeper_end_allowance(width: float, length: float, radius: float | None) -> float:
    """Arc length to reserve for a sleeper between radial end faces."""
    return width if radius is None else width * radius / (radius - length / 2)


def sagitta_from_chord(radius: float, chord: float) -> float:
    return radius - math.sqrt(radius * radius - (chord / 2) ** 2)


def radius_from_chord_sagitta(chord: float, sagitta: float) -> float:
    return chord * chord / (8 * sagitta) + sagitta / 2


@dataclass(frozen=True)
class Line:
    length: float
    curvature: float = 0.0

    def pose_at(self, s: float) -> Pose:
        return Pose(s, 0.0, 0.0)

    def offset_length(self, d: float) -> float:
        return self.length

    def offset_valid(self, max_abs_d: float, margin: float) -> bool:
        return True

    @property
    def chord(self) -> float:
        return self.length

    sagitta = 0.0
    tangent_length = 0.0


@dataclass(frozen=True)
class Arc:
    radius: float
    angle: float  # signed radians, + = left

    @property
    def sign(self) -> float:
        return 1.0 if self.angle >= 0 else -1.0

    @property
    def length(self) -> float:
        return self.radius * abs(self.angle)

    @property
    def curvature(self) -> float:
        return self.sign / self.radius

    def pose_at(self, s: float) -> Pose:
        t = s / self.radius
        return Pose(self.radius * math.sin(t), self.sign * self.radius * (1 - math.cos(t)), self.sign * t)

    def offset_length(self, d: float) -> float:
        return (self.radius - self.sign * d) * abs(self.angle)

    def offset_valid(self, max_abs_d: float, margin: float) -> bool:
        return self.radius - max_abs_d > margin

    @property
    def chord(self) -> float:
        return 2 * self.radius * math.sin(abs(self.angle) / 2)

    @property
    def sagitta(self) -> float:
        return self.radius * (1 - math.cos(abs(self.angle) / 2))

    @property
    def tangent_length(self) -> float:
        return self.radius * math.tan(abs(self.angle) / 2)
