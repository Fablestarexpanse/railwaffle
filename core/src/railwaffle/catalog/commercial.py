"""Validate user-supplied measurements of an individual commercial track piece."""

import math


LINEAR_DIMENSIONS = frozenset({
    "gauge_mm", "rail_height_mm", "rail_head_width_mm", "rail_foot_width_mm",
    "roadbed_width_mm", "roadbed_height_mm", "tie_spacing_mm", "joiner_width_mm",
    "joiner_height_mm", "joiner_length_mm", "connection_height_mm", "curve_radius_mm", "length_mm",
})
ANGLE = "turnout_angle_deg"


def _text(value: str, label: str) -> str:
    if not isinstance(value, str) or not value.strip():
        raise ValueError(f"Enter a {label}")
    return value.strip()


def _number(value: float, label: str, *, zero: bool = False) -> float:
    if type(value) not in (int, float) or not math.isfinite(value) or value < 0 or (value == 0 and not zero):
        raise ValueError(f"{label} must be {'nonnegative' if zero else 'positive'} and finite")
    return float(value) or 0.0


def measured_profile(*, manufacturer: str, family: str, component: str, scale_id: str, source: str,
                     uncertainty_mm: float, dimensions: dict, uncertainty_deg: float | None = None,
                     sku: str | None = None) -> dict:
    if not isinstance(dimensions, dict) or "gauge_mm" not in dimensions:
        raise ValueError("Record a measured track gauge")
    if dimensions.keys() - (LINEAR_DIMENSIONS | {ANGLE}):
        raise ValueError("The profile contains an unknown measurement")
    normalized = {key: _number(value, key, zero=key in ("roadbed_height_mm", "connection_height_mm"))
                  for key, value in dimensions.items() if key != ANGLE}
    if ANGLE in dimensions:
        angle = dimensions[ANGLE]
        if type(angle) not in (int, float) or not math.isfinite(angle) or not 0 < abs(angle) <= 90:
            raise ValueError("Turnout angle must be nonzero and between -90 and 90 degrees")
        normalized[ANGLE] = float(angle)
        uncertainty_deg = _number(uncertainty_deg, "Angular uncertainty")
    elif uncertainty_deg is not None:
        raise ValueError("Enter a turnout angle with its angular uncertainty")
    return {
        "manufacturer": _text(manufacturer, "manufacturer"),
        "family": _text(family, "track family"),
        "component": _text(component, "component name"),
        "scale_id": scale_id,
        "source": _text(source, "measurement source"),
        "sku": _text(sku, "part number") if sku is not None else None,
        "uncertainty_mm": _number(uncertainty_mm, "Linear uncertainty"),
        "uncertainty_deg": uncertainty_deg,
        "dimensions": normalized,
    }
