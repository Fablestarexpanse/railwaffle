import { expect, it } from "vitest";
import { matches } from "./PrinterPicker";
const a1mini = { id: "db:bambu-lab-a1-mini", name: "Bambu Lab A1 mini", manufacturer: "Bambu Lab", aliases: [], bed: "180 × 180 × 180 mm", verification: "unverified", source: "database" };
it("matches every query word against manufacturer, name and aliases", () => {
  expect(matches(a1mini, "bambu mini")).toBe(true);
  expect(matches(a1mini, "prusa mini")).toBe(false);
  expect(matches({ ...a1mini, aliases: ["X1C"] }, "x1c")).toBe(true);
});
