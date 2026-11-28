import { describe, expect, it } from "vitest";
import { boxMatrices, sectorOutline } from "./geometry";

describe("boxMatrices", () => {
  it("places a box centre at z0 + h/2 and scales to its size", () => {
    const [m] = boxMatrices([{ type: "box", x: 10, y: 2, z0: 1, length: 4, width: 6, height: 2, heading: 0, role: "sleeper" }]);
    const e = m.elements;
    expect([e[12], e[13], e[14]]).toEqual([10, 2, 2]);
    expect([e[0], e[5], e[10]]).toEqual([4, 6, 2]);
  });
});

describe("sectorOutline", () => {
  it("starts on the outer radius at the start angle", () => {
    const pts = sectorOutline({ type: "sector", cx: 0, cy: 100, r_in: 90, r_out: 110, start: -Math.PI / 2, sweep: Math.PI / 2, z0: 0, height: 1, role: "base" }, 16);
    expect(pts[0][0]).toBeCloseTo(0);
    expect(pts[0][1]).toBeCloseTo(-110);
    expect(pts.length).toBe(32);
  });
});
