import math

from railwaffle.cad.primitives import Bore, Box, PolygonPrism

STL_BACKEND = "manifold"  # D-11: set to the value EXP-001 measured; change only with a new decision entry
ARC_CHORD_TOL_MM = 0.01


def _b123d_prim(p):
    from build123d import Box as BBox, Cylinder, Edge, Face, Plane, Pos, Rot, Wire, extrude
    if isinstance(p, Bore):
        return Pos(p.x, p.y, p.z0 + p.height / 2) * Cylinder(p.radius, p.height)
    if isinstance(p, Box):
        return Pos(p.x, p.y, p.z0 + p.height / 2) * Rot(0, 0, math.degrees(p.heading)) * BBox(p.length, p.width, p.height)
    if isinstance(p, PolygonPrism):
        wire = Wire.make_polygon([(x, y, p.z0) for x, y in p.points], close=True)
        return extrude(Face(wire), amount=p.height, dir=(0, 0, 1))
    a0, a1 = sorted((math.degrees(p.start), math.degrees(p.start + p.sweep)))
    outer = Edge.make_circle(p.r_out, Plane.XY, start_angle=a0, end_angle=a1)
    inner = Edge.make_circle(p.r_in, Plane.XY, start_angle=a0, end_angle=a1)
    caps = [Edge.make_line(inner.position_at(0), outer.position_at(0)),
            Edge.make_line(outer.position_at(1), inner.position_at(1))]
    face = Face(Wire([outer, caps[1], inner, caps[0]]))
    return Pos(p.cx, p.cy, p.z0) * extrude(face, amount=p.height)


def to_build123d(prims):
    # One n-ary fuse: folding with `+` re-fuses a growing solid each time (38 s vs 0.7 s, same volume).
    solids = [_b123d_prim(p) for p in prims]
    return solids[0].fuse(*solids[1:]).clean()


def _manifold_prim(p):
    from manifold3d import CrossSection, Manifold
    if isinstance(p, Box):
        return (Manifold.cube([p.length, p.width, p.height], center=True)
                .rotate([0, 0, math.degrees(p.heading)])
                .translate([p.x, p.y, p.z0 + p.height / 2]))
    if isinstance(p, PolygonPrism):
        return Manifold.extrude(CrossSection([list(p.points)]), p.height).translate([0, 0, p.z0])
    step = 2 * math.acos(1 - ARC_CHORD_TOL_MM / p.r_out)
    n = max(2, math.ceil(abs(p.sweep) / step) + 1)
    ts = [p.start + p.sweep * i / (n - 1) for i in range(n)]
    pts = [(p.r_out * math.cos(t), p.r_out * math.sin(t)) for t in ts]
    pts += [(p.r_in * math.cos(t), p.r_in * math.sin(t)) for t in reversed(ts)]
    if p.sweep < 0:
        pts.reverse()  # keep the polygon counter-clockwise
    return Manifold.extrude(CrossSection([pts]), p.height).translate([p.cx, p.cy, p.z0])


def to_manifold(prims):
    from manifold3d import Manifold, OpType
    return Manifold.batch_boolean([_manifold_prim(p) for p in prims], OpType.Add)
