import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";
import { createHash } from "node:crypto";
import { readFileSync } from "node:fs";
import { join } from "node:path";

async function openManufacturing(page: Page, generator?: string) {
  await page.goto("/");
  if (generator) await page.getByRole("button", { name: generator, exact: true }).click();
  await page.getByLabel("Printer", { exact: true }).selectOption("db:bambu-lab-a1-mini");
  await page.getByLabel("Length (mm)", { exact: true }).fill("300");
  await expect(page.getByTestId("findings")).toContainText("MFG-001");
  await expect(page.getByRole("button", { name: "Export…", exact: true })).toBeEnabled();
  await page.getByRole("button", { name: "Manufacturing plan", exact: true }).click();
}

async function recalculate(page: Page) {
  await page.getByRole("button", { name: "Recalculate" }).click();
  await expect(page.getByRole("button", { name: "Recalculate" })).toBeEnabled({ timeout: 60_000 });
}

async function readPackage(page: Page, button: string) {
  await page.getByRole("button", { name: button, exact: true }).click();
  await page.getByRole("button", { name: "Export now" }).click();
  const results = page.getByTestId("export-results");
  await expect(results).toContainText("saved and verified", { timeout: 75_000 });
  const folder = await page.getByTestId("manufacturing-package-dir").innerText();
  const manifest = JSON.parse(readFileSync(join(folder, "manufacturing.json"), "utf-8"));
  expect(manifest.files).toHaveLength(4);
  for (const entry of manifest.files) {
    expect(entry.verification.ok).toBe(true);
    expect(createHash("sha256").update(readFileSync(join(folder, entry.file))).digest("hex")).toBe(entry.sha256);
  }
  expect(createHash("sha256").update(readFileSync(join(folder, "ASSEMBLY.md"))).digest("hex")).toBe(manifest.assembly_sha256);
  await page.getByRole("button", { name: "Close", exact: true }).click();
  return manifest;
}

test("A1 mini plans an oversize straight and keeps the last valid layout after a protected cut", async ({ page }) => {
  await openManufacturing(page);
  await recalculate(page);
  const parts = page.getByTestId("assembly-part");
  await expect(parts).toHaveCount(2);
  const bed = page.getByRole("img", { name: "Printer bed layout" });
  await expect(bed.locator("[data-bed=nominal]")).toHaveAttribute("points", /180/);
  await expect(bed.locator("[data-bed=usable]")).toHaveCount(1);
  await expect(bed.locator("[data-bed=exclusion]")).toHaveCount(0);
  await page.getByLabel("Cut mode").selectOption("manual");
  await page.getByLabel("Cut stations (mm)").fill("150");
  await expect(page.getByRole("button", { name: "Export plan…" })).toBeDisabled();
  await recalculate(page);
  await expect(parts.nth(0)).toContainText("0–150");
  await page.getByLabel("Protected intervals (mm)").fill("140–160");
  await recalculate(page);
  await expect(page.getByTestId("manufacturing-findings")).toContainText("invalid_cut");
  await expect(parts).toHaveCount(2);
  await expect(page.getByRole("button", { name: "Export plan…" })).toBeDisabled();
  await expect(page.getByRole("button", { name: "Export…", exact: true })).toBeEnabled();
});

test("manual plan verifies a coupon, accepts a move, refuses overlap, and exports the accepted plates", async ({ page }) => {
  await openManufacturing(page);
  await page.getByLabel("Cut mode").selectOption("manual");
  await page.getByLabel("Cut stations (mm)").fill("150");
  await page.getByLabel("Connector style").selectOption("top_slot");
  for (const [label, value] of [["Tongue width (mm)", "5"], ["Tongue length (mm)", "1"],
    ["Connector height (mm)", "0.9"], ["Connector clearance (mm)", "0.4"]]) {
    await page.getByLabel(label, { exact: true }).fill(value);
  }
  await expect(page.getByText("Experimental dimensions · unverified until measured")).toBeVisible();
  await recalculate(page);
  const parts = page.getByTestId("assembly-part");
  await expect(parts).toHaveCount(2);
  const partIds = await parts.evaluateAll((items) => items.map((item) => item.getAttribute("data-part-id")));
  const bed = page.getByRole("img", { name: "Printer bed layout" });
  await expect(bed.locator("[data-footprint]")).toHaveCount(2);
  const x = await page.getByLabel("X (mm)", { exact: true }).inputValue();
  const y = await page.getByLabel("Y (mm)", { exact: true }).inputValue();
  const angle = await page.getByLabel("Rotation (°)", { exact: true }).inputValue();
  await page.getByLabel("Part", { exact: true }).selectOption(partIds[1]!);
  await page.getByLabel("X (mm)", { exact: true }).fill(x);
  await page.getByLabel("Y (mm)", { exact: true }).fill(y);
  await page.getByLabel("Rotation (°)", { exact: true }).fill(angle);
  await page.getByRole("button", { name: "Apply placement" }).click();
  await expect(page.getByTestId("manufacturing-findings")).toContainText("overlap", { timeout: 60_000 });
  await expect(bed.locator("[data-footprint]")).toHaveCount(2);
  await expect(page.getByRole("button", { name: "Export plan…" })).toBeDisabled();
  const target = page.getByLabel("Move to plate", { exact: true });
  await target.selectOption({ value: "1" });
  await expect(target).toHaveValue("1");
  await page.getByRole("button", { name: "Apply placement" }).click();
  await expect(page.getByLabel("Plate", { exact: true })).toHaveValue("1", { timeout: 60_000 });
  await expect(bed.locator("[data-footprint]")).toHaveCount(1);
  const written = await readPackage(page, "Export plan…");
  expect(written.parts.map((part: { id: string }) => part.id)).toEqual(partIds);
  expect(written.plates[1].placements[0].part_id).toBe(partIds[1]);
  expect(written.calibration.kind).toBe("user_experimental");
  const coupon = await readPackage(page, "Export connector coupon…");
  expect(coupon.kind).toBe("connector_coupon");
});

test("Workshop cuts an oversize transition and exports matching flat connector parts", async ({ page }) => {
  await openManufacturing(page, "Transition curve");
  await page.getByLabel("Cut mode").selectOption("manual");
  await page.getByLabel("Cut stations (mm)").fill("150");
  await page.getByLabel("Connector style").selectOption("top_slot");
  for (const [label, value] of [["Tongue width (mm)", "5"], ["Tongue length (mm)", "1"],
    ["Connector height (mm)", "0.9"], ["Connector clearance (mm)", "0.4"]]) {
    await page.getByLabel(label, { exact: true }).fill(value);
  }
  await recalculate(page);
  await expect(page.getByTestId("assembly-part")).toHaveCount(2);
  const written = await readPackage(page, "Export plan…");
  expect(written.parts.map((part: { station_range_mm: number[] }) => part.station_range_mm)).toEqual([[0, 150], [150, 300]]);
  expect(written.files.every((file: { verification: { checks: { flat_support: boolean } } }) => file.verification.checks.flat_support)).toBe(true);
});

test("copying a printer keeps its exclusions and changes only the user profile", async ({ page, request }) => {
  const reply = await request.post(`http://127.0.0.1:${process.env.RW_TEST_RPC_PORT ?? 8765}/rpc`, {
    data: { id: "seed", method: "printer.save_user", params: { entry: {
      manufacturer: "Test printers", model: "Bed with exclusion", process: "fdm", nozzle_mm_default: 0.4,
      bed: { shape: "rect", x_mm: 180, y_mm: 180, max_z_mm: 180,
        excluded_regions: [[[0, 0], [25, 0], [25, 20], [0, 20]]] },
    } } },
  });
  expect((await reply.json()).ok).toBe(true);
  await page.goto("/");
  const printer = page.getByLabel("Printer", { exact: true });
  await printer.selectOption("user:user-test-printers-bed-with-exclusion");
  await page.getByRole("button", { name: "Edit a copy…" }).click();
  await page.getByLabel("Copy name").fill("Bed with exclusion copy");
  await page.getByLabel("Copy margin (mm)").fill("7");
  await page.getByRole("button", { name: "Save printer copy" }).click();
  await expect(printer).toHaveValue("user:user-my-printers-bed-with-exclusion-copy");
  await expect(printer.locator("option[value='user:user-test-printers-bed-with-exclusion']")).toHaveCount(1);
  await page.getByRole("button", { name: "Manufacturing plan", exact: true }).click();
  await recalculate(page);
  const bed = page.getByRole("img", { name: "Printer bed layout" });
  await expect(bed.locator("[data-bed=exclusion]")).toHaveAttribute("width", "39");
  await expect(bed.locator("[data-bed=usable][x='7']")).toHaveCount(1);
});
