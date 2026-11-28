# Conventions

- Right-handed. +X = start tangent of a track piece, +Y = left of travel, +Z = up. Z = 0 is the print-bed face (underside of the base).
- Track starts at origin, heading +X. Positive curve angle = left (counter-clockwise seen from +Z). Curve centre for a left curve at (0, +R).
- Centerline is a 2D path at plan level; solids are derived from it, never the reverse.
- Gauge lines = centerline offset ±G/2, G = the selected rule set's nominal model gauge. Gauge measurement depth below rail top is an open research task (RT-003); in M1 the gauge line is the inner edge of the rail head.
- Rail-top datum `z_rail_top = base_thickness + sleeper_thickness + rail_height` (hybrid mode, rail foot sitting on sleeper top).
- Endpoint = {position[x,y,z], tangent unit vector, curvature κ (1/mm, + = left), rail_top_z}. Endpoint 0 faces −X (outward), endpoint 1 faces outward along travel.
- Sleeper stations by arc length: `s_i = s0 + i·p`, `s0 = (L − (n−1)·p)/2` (centred), `n = floor((L − w_end)/p) + 1`, where `w_end` is the sleeper width on straights and is widened on curves so no sleeper corner crosses a joint face (Task 7).
- Numerical tolerance for geometry tests: 1e-6 mm for analytic results; 0.01 mm for values compared against published 2-decimal references; 0.05 mm for reopened mesh bounding boxes.
