import { expect, it } from "vitest";
import { mm } from "./geometry";
it("formats millimetres to two decimals with unit", () => { expect(mm(705.20914)).toBe("705.21 mm"); });
