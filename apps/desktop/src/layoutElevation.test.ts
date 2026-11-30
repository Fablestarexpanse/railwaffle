import { describe, expect, it } from "vitest";
import { elevationOnProfile, elevationProfile, gradeChanges, planVerticalEasements } from "./layoutElevation";

const route = [1, 2, 3].map((id) => ({ id, length: 120, from: `${id}A`, to: `${id}B` }));

describe("vertical easements", () => {
  it.each([2, -2])("preserves the tangent lines and endpoint heights at a %s%% bend", (grade) => {
    const profile = elevationProfile(route.slice(0, 2), { start: 10, target: { kind: "grade", value: grade }, locked: { 1: 0 } })!;
    const plan = planVerticalEasements(gradeChanges(profile.pieces), 60, {});
    expect(plan.error).toBeNull();
    expect(plan.curves[0]).toMatchObject({ from: 90, to: 150 });
    const point = (station: number) => elevationOnProfile(profile.pieces, plan.curves, station);
    expect(point(0).elevation).toBe(10);
    expect(point(240).elevation).toBeCloseTo(10 + 1.2 * grade, 10);
    expect(point(90)).toEqual({ elevation: 10, gradePercent: 0 });
    expect(point(120).elevation).toBeCloseTo(10 + 60 * grade / 800, 10);
    expect(point(120).gradePercent).toBeCloseTo(grade / 2, 10);
    expect(point(150).elevation).toBeCloseTo(10 + 0.3 * grade, 10);
    expect(point(150).gradePercent).toBe(grade);
  });

  it("refuses overlapping and oversized curves and accepts touching or omitted curves", () => {
    const profile = elevationProfile(route, { start: 10, target: { kind: "grade", value: 0 }, locked: { 2: 2 } })!;
    const changes = gradeChanges(profile.pieces);
    expect(planVerticalEasements(changes, 121, {}).error).toMatch(/overlap/);
    expect(planVerticalEasements(changes, 241, {}).error).toMatch(/adjoining pieces/);
    expect(planVerticalEasements(changes, 120, {}).error).toBeNull();
    const overrides = { [changes[0].id]: 0, [changes[1].id]: 180 };
    expect(planVerticalEasements(changes, 40, overrides).curves).toMatchObject([{ from: 150, to: 330 }]);
  });
});
