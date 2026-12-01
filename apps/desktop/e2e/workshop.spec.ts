import { expect, test } from "@playwright/test";
import fs from "node:fs";
import path from "node:path";
import { Human } from "./human";

const results: object[] = [];
test.afterAll(() => {
  fs.mkdirSync("test-results", { recursive: true });
  fs.writeFileSync(path.join("test-results", "usability.json"), JSON.stringify(results, null, 2));
});

test("beginner: first straight section, inspect, export STL+STEP", async ({ page }) => {
  const h = new Human(page);
  await page.goto("/");
  await h.select(page.getByLabel("Scale"), { label: "HO (NMRA, 1:87.1)" });
  await h.click(page.getByRole("button", { name: "Straight track" }));
  await h.type(page.getByLabel("Length (mm)", { exact: true }), "120");
  await expect(page.getByTestId("sleeper-count")).toHaveText("19");
  await expect(page.getByTestId("status-geometry")).toHaveText("Geometry: valid");
  await h.read(200);
  await h.click(page.getByRole("button", { name: "Export…" }));
  await h.click(page.getByRole("button", { name: "Export now" }));
  await expect(page.getByTestId("export-results")).toContainText("✓ STL saved and verified", { timeout: 60_000 });
  await expect(page.getByTestId("export-results")).toContainText("✓ STEP saved and verified");
  results.push(h.report("beginner-first-straight"));
});

test("experienced: custom radius below recommendation shows reasoned warning and accepts an override", async ({ page }) => {
  const h = new Human(page);
  await page.goto("/");
  await h.click(page.getByRole("button", { name: "Circular curve" }));
  await h.type(page.getByLabel("Radius (mm)"), "300");
  const findings = page.getByTestId("findings");
  await expect(findings).toContainText("OPS-001");
  await expect(findings).toContainText("Why it matters");
  await expect(page.getByTestId("status-operating")).toHaveText("Operating: risk");
  await h.type(page.getByLabel("Override reason for OPS-001"), "Short four-wheel stock only");
  await h.click(page.getByRole("button", { name: "Record override for OPS-001" }));
  await expect(findings).toContainText("Overridden");
  await expect(page.getByTestId("status-operating")).toHaveText("Operating: unverified");
  results.push(h.report("experienced-tight-radius-override"));
});

test("small printer: oversize part is reported and cannot be overridden", async ({ page }) => {
  const h = new Human(page);
  await page.goto("/");
  await h.select(page.getByLabel("Printer", { exact: true }), { label: "Custom printer…" });
  await h.type(page.getByLabel("Bed X"), "100");
  await h.type(page.getByLabel("Bed Y"), "100");
  await h.type(page.getByLabel("Length (mm)", { exact: true }), "200");
  await expect(page.getByTestId("findings")).toContainText("MFG-001");
  await expect(page.getByTestId("status-manufacturing")).toHaveText("Manufacturing: not_ready");
  await expect(page.getByTestId("findings")).toContainText("Cannot be overridden");
  results.push(h.report("small-printer"));
});

test("printer database: find a printer by search and get its bed size without any slicer", async ({ page }) => {
  const h = new Human(page);
  await page.goto("/");
  await h.type(page.getByLabel("Search printers"), "a1 mini");
  await h.select(page.getByLabel("Printer", { exact: true }), { value: "db:bambu-lab-a1-mini" });
  await expect(page.getByTestId("printer-bed")).toHaveText("180 × 180 × 180 mm nominal");
  await h.type(page.getByLabel("Length (mm)", { exact: true }), "240");
  await expect(page.getByTestId("findings")).toContainText("MFG-001");
  results.push(h.report("printer-database-search"));
});

test("user saves their own printer and it is offered next time", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Printer", { exact: true }).selectOption({ label: "Custom printer…" });
  await page.getByLabel("Bed X").fill("400");
  await page.getByLabel("Bed Y").fill("400");
  await page.getByLabel("Name", { exact: true }).fill("Garage big box");
  await page.getByRole("button", { name: "Save as my printer" }).click();
  await expect(page.getByLabel("Printer", { exact: true })).toHaveValue(/^user:/);
  await page.reload();
  await expect(page.getByLabel("Printer", { exact: true }).locator("option", { hasText: "Garage big box" })).toHaveCount(1);
});

test("impossible radius is invalid geometry and export is disabled", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Circular curve" }).click();
  await page.getByLabel("Radius (mm)").fill("10");
  await expect(page.getByTestId("status-geometry")).toHaveText("Geometry: invalid");
  await expect(page.getByRole("button", { name: "Export…" })).toBeDisabled();
});

test("custom scale and measured rail generate without borrowed standards", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Scale").selectOption({ label: "Custom scale and gauge…" });
  await page.getByLabel("Model gauge (mm)").fill("28.7");
  // HO sleepers copied as a starting point are too short for 28.7 mm gauge: the core must say so (GEO-005)
  await expect(page.getByTestId("findings")).toContainText("GEO-005");
  await page.getByLabel("Advanced").check();
  await page.getByLabel("Sleeper length (mm)").fill("50");
  await page.getByLabel("Base width (mm)").fill("40");
  await page.getByLabel("Rail profile").selectOption("custom");
  await page.getByLabel("Rail height (mm)").fill("2.5");
  await page.getByLabel("Head width (mm)").fill("1.2");
  await page.getByLabel("Foot width (mm)").fill("2.4");
  await expect(page.getByTestId("findings")).toContainText("DATA-003");
  await expect(page.getByTestId("status-geometry")).toHaveText("Geometry: valid");
});

test("calibration kit exports verified files and Workshop applies a scoped seat reading", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Calibration kit…" }).click();
  const folder = await page.getByLabel("Export folder").inputValue();
  await page.getByRole("button", { name: "Export now" }).click();
  const r = page.getByTestId("export-results");
  await expect(r).toContainText("unverified until measured", { timeout: 90_000 });
  await expect(r.locator("li").filter({ hasText: "saved and verified" })).toHaveCount(6);
  await expect(r).not.toContainText("✗");
  await page.getByRole("button", { name: "Close", exact: true }).click();

  const worksheet = JSON.parse(fs.readFileSync(path.join(folder, "MEASUREMENTS_TEMPLATE.json"), "utf8"));
  const measured = path.join(folder, "SYNTHETIC-WORKSHOP-TEST.json");
  Object.assign(worksheet, {
    printer: "Bambu Lab A1 mini", nozzle_mm: 0.4, material: "PLA", date: "2026-11-29",
    connector_fit: { coupon_plan_id: "b".repeat(64), assembles_by_hand: false, retains_engagement: null },
    repeatability: { assemblies_attempted: 4, assemblies_successful: 0 },
  });
  Object.assign(worksheet.seat_ladder.find((seat: { delta_mm: number }) => seat.delta_mm === 0.05),
    { inserts_by_hand: true, rotates: false, notes: "Synthetic Workshop test" });
  fs.writeFileSync(measured, JSON.stringify(worksheet));
  await page.getByRole("button", { name: "Calibration results…" }).click();
  let dialog = page.getByRole("dialog", { name: "Calibration results" });
  await dialog.getByLabel("Kit manifest path").fill(path.join(folder, "kit.json"));
  await dialog.getByLabel("Worksheet path").fill(path.join(folder, "MEASUREMENTS_TEMPLATE.json"));
  await dialog.getByRole("button", { name: "Import worksheet" }).click();
  await expect(dialog.getByRole("alert")).toContainText("record the printer and material");
  await dialog.getByLabel("Worksheet path").fill(measured);
  await dialog.getByRole("button", { name: "Import worksheet" }).click();
  await expect(dialog.getByRole("status")).toContainText("Observation saved");
  await expect(dialog.getByLabel("Kit ID")).toHaveValue(worksheet.kit_id);

  await page.reload();
  await page.getByLabel("Printer", { exact: true }).selectOption({ value: "db:bambu-lab-a1-mini" });
  await page.getByRole("button", { name: "Calibration results…" }).click();
  dialog = page.getByRole("dialog", { name: "Calibration results" });
  await dialog.getByLabel("Kit ID").fill(worksheet.kit_id);
  await dialog.getByRole("button", { name: "Find results" }).click();
  await dialog.locator("summary").filter({ hasText: "Bambu Lab A1 mini" }).click();
  await expect(dialog).toContainText("Assembly by hand · No");
  await expect(dialog).toContainText("Successful assemblies · 0 of 4");
  await expect(dialog).toContainText("User-reported");
  await dialog.getByLabel("Material for this design").fill("PETG");
  await dialog.getByRole("button", { name: "Use 0.05 mm gap change" }).click();
  await expect(dialog.getByRole("alert")).toContainText("material must match");
  await dialog.getByLabel("Material for this design").fill("PLA");
  await dialog.getByRole("button", { name: "Use 0.05 mm gap change" }).click();
  await expect(dialog).toBeHidden();
  await expect(page.getByRole("region", { name: "Applied seat reading" })).toContainText("0.025 mm per side");
  await expect(page.getByTestId("findings")).toContainText("CAL-001");
  await page.getByRole("button", { name: "Remove seat calibration" }).click();
  await expect(page.getByTestId("findings")).not.toContainText("CAL-001");
});

test("transition track previews, plans one part and exports verified solids", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Transition curve" }).click();
  await expect(page.getByLabel("End curvature (1/mm)")).not.toHaveValue("");
  await expect(page.getByTestId("status-geometry")).toHaveText("Geometry: valid");
  await page.getByRole("button", { name: "Export…" }).click();
  await page.getByRole("button", { name: "Export now" }).click();
  const files = page.getByTestId("export-results");
  await expect(files).toContainText("STL saved and verified", { timeout: 60_000 });
  await expect(files).toContainText("STEP saved and verified");
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page.getByLabel("Printer", { exact: true }).selectOption({ value: "db:bambu-lab-a1-mini" });
  await page.getByRole("button", { name: "Manufacturing plan", exact: true }).click();
  await page.getByRole("button", { name: "Recalculate", exact: true }).click();
  await expect(page.getByRole("img", { name: "Printer bed layout" }).locator("[data-footprint]")).toHaveCount(1);
});

test("experimental turnout base mirrors the branch and exports a verified kit", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Turnout base", exact: true }).click();
  await page.getByLabel("Scale", { exact: true }).selectOption("nmra-n");
  await page.getByLabel("Printer", { exact: true }).selectOption("db:bambu-lab-a1-mini");
  const panel = page.getByRole("main", { name: "Turnout base workshop" });
  const drawing = panel.getByRole("img", { name: "Turnout base and theoretical gauge lines" });
  await expect(drawing.locator("polyline")).toHaveCount(4);
  const frog = drawing.locator("circle");
  await expect(frog).toHaveAttribute("cy", "-4.5");
  await panel.getByLabel("Hand").selectOption("right");
  await expect(frog).toHaveAttribute("cy", "4.5");
  await panel.getByLabel("Frog number").fill("5");
  await expect(panel.getByText("11.42°")).toBeVisible();
  await panel.getByRole("button", { name: "Export turnout base…" }).click();
  const report = panel.getByTestId("turnout-package");
  await expect(report).toContainText("Verified STL, STEP and the 1:1 rail guide saved", { timeout: 60_000 });
  const folder = await report.locator("code").innerText();
  const manifest = JSON.parse(fs.readFileSync(path.join(folder, "manufacturing.json"), "utf-8"));
  expect(manifest.experimental).toBe(true);
  expect(manifest.geometry).toMatchObject({ scale_id: "nmra-n", hand: "right", frog_number: 5 });
  expect(manifest.files.map((file: { file: string }) => file.file)).toEqual(["turnout-base.step", "turnout-base.stl"]);
  expect(fs.existsSync(path.join(folder, "RAIL_GUIDE.svg"))).toBe(true);
});

test("frog coupon refuses an oversize flangeway and exports the entered dimensions", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Turnout base", exact: true }).click();
  const coupon = page.getByRole("group", { name: "Frog test coupon" });
  const width = coupon.getByLabel("Flangeway width (mm)");
  const exportButton = coupon.getByRole("button", { name: "Export frog coupon…" });
  await expect(width).toHaveAttribute("placeholder", "1.2192");
  await width.fill("1.4");
  await expect(exportButton).toBeDisabled();
  await width.fill("1.18");
  await coupon.getByLabel("Flangeway depth (mm)").fill("0.9");
  await exportButton.click();
  const report = page.getByTestId("frog-package");
  await expect(report).toContainText("Verified frog coupon STL and STEP saved", { timeout: 60_000 });
  const folder = await report.locator("code").innerText();
  const manifest = JSON.parse(fs.readFileSync(path.join(folder, "manufacturing.json"), "utf-8"));
  expect(manifest.geometry).toMatchObject({ scale_id: "nmra-ho", flangeway_mm: 1.18, depth_mm: 0.9 });
  expect(manifest.files).toHaveLength(2);
});

test("guarded frog coupon checks coupled dimensions and reports both routes", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Turnout base", exact: true }).click();
  await page.getByLabel("Scale", { exact: true }).selectOption("nmra-n");
  const coupon = page.getByRole("group", { name: "Frog test coupon" });
  const width = coupon.getByLabel("Flangeway width (mm)");
  await expect(width).toHaveAttribute("placeholder", "0.7112");
  await coupon.getByLabel("Include flared guard rails").check();
  await expect(width).toHaveAttribute("placeholder", "0.75");
  const exportButton = coupon.getByRole("button", { name: "Export frog coupon…" });
  await width.fill("0.7112");
  await exportButton.click();
  await expect(page.getByRole("alert")).toContainText("check gauge and span");
  await width.clear();
  await exportButton.click();
  const report = page.getByTestId("frog-package");
  await expect(report).toContainText("Check gauge 8.2532 mm", { timeout: 60_000 });
  await expect(report).toContainText("Span 7.5032 mm");
  await expect(report).toContainText("Guard gap 0.7468 mm");
  const folder = await report.locator("code").innerText();
  const manifest = JSON.parse(fs.readFileSync(path.join(folder, "manufacturing.json"), "utf-8"));
  expect(manifest.geometry.guards.flare_angle_deg).toBe(8);
});

test("integrated turnout previews the printed frog and exports its rail guide", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Turnout base", exact: true }).click();
  await page.getByLabel("Scale", { exact: true }).selectOption("nmra-n");
  await page.getByLabel("Printer", { exact: true }).selectOption("db:bambu-lab-a1-mini");
  await page.getByLabel("Print frog and guards with base").check();
  const panel = page.getByRole("main", { name: "Turnout base workshop" });
  const drawing = panel.getByRole("img", { name: "Turnout base and theoretical gauge lines" });
  await expect(drawing.locator("polygon")).toHaveCount(13);
  await panel.getByRole("button", { name: "Export integrated turnout…" }).click();
  const receipt = panel.getByTestId("turnout-package");
  await expect(receipt).toContainText("Check gauge 8.2532 mm", { timeout: 60_000 });
  const dir = await receipt.locator("code").innerText();
  const manifest = JSON.parse(fs.readFileSync(path.join(dir, "manufacturing.json"), "utf-8"));
  expect(manifest.kind).toBe("turnout_integrated");
  expect(fs.existsSync(path.join(dir, "RAIL_GUIDE.svg"))).toBe(true);
});

test("commercial measurements persist with source and uncertainty after reloading", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Commercial track…" }).click();
  const modal = page.getByRole("dialog", { name: "Commercial track measurements" });
  await modal.getByLabel("Manufacturer", { exact: true }).fill("Fixture maker");
  await modal.getByLabel("Track family").fill("Bench set");
  await modal.getByLabel("Component name").fill("Straight C100");
  await modal.getByLabel("Part number").fill("C100");
  await modal.getByLabel("Measurement source").fill("Synthetic caliper test");
  await modal.getByLabel("Linear uncertainty (± mm)").fill("0.03");
  await modal.getByLabel("Track gauge (mm)").fill("16.53");
  await modal.getByText("Roadbed, joiner and geometry measurements").click();
  await modal.getByLabel("Joiner width (mm)").fill("2.7");
  await modal.getByRole("button", { name: "Save measured profile" }).click();
  await expect(modal.getByRole("status")).toHaveText("Measured profile saved.");
  await modal.getByRole("button", { name: "Close", exact: true }).click();
  await page.reload();
  await page.getByRole("button", { name: "Commercial track…" }).click();
  await modal.getByLabel("Saved measured profiles").selectOption({ label: "Fixture maker · Bench set · Straight C100 (C100)" });
  await expect(modal.getByText("Synthetic caliper test", { exact: true })).toBeVisible();
  await expect(modal.getByText("± 0.03 mm", { exact: true })).toBeVisible();
  await expect(modal.getByText("16.53 mm", { exact: true })).toBeVisible();
  await expect(modal.getByText("2.7 mm", { exact: true })).toBeVisible();
});

test("measured straight adapter refuses excessive grade and exports both saved ends", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Commercial track…" }).click();
  const modal = page.getByRole("dialog", { name: "Commercial track measurements" });
  await modal.getByLabel("Manufacturer", { exact: true }).fill("Fit test");
  await modal.getByLabel("Track family").fill("Adapter fixtures");
  await modal.getByLabel("Measurement source").fill("Synthetic measurements");
  await modal.getByLabel("Linear uncertainty (± mm)").fill("0.02");
  await modal.getByLabel("Track gauge (mm)").fill("16.5");
  await modal.getByLabel("Rail height (mm)").fill("2.1");
  await modal.getByLabel("Railhead width (mm)").fill("0.85");
  await modal.getByLabel("Rail foot width (mm)").fill("1.6");
  await modal.getByText("Roadbed, joiner and geometry measurements").click();
  for (const [side, height] of [["Low", "5"], ["High", "6"]]) {
    await modal.getByLabel("Component name").fill(side);
    await modal.getByLabel("Connection height from bench to rail top (mm)").fill(height);
    await modal.getByRole("button", { name: "Save measured profile" }).click();
    await expect(modal.getByRole("status")).toHaveText("Measured profile saved.");
  }
  await modal.getByText("Measured straight adapter", { exact: true }).click();
  await modal.getByLabel("Start profile (A)").selectOption({ label: "Fit test · Adapter fixtures · Low" });
  await modal.getByLabel("End profile (B)").selectOption({ label: "Fit test · Adapter fixtures · High" });
  const length = modal.getByLabel("Adapter length (mm)");
  const exportButton = modal.getByRole("button", { name: "Export straight adapter…" });
  await length.fill("50");
  await exportButton.click();
  await expect(modal.getByRole("alert")).toContainText("Peak grade 3% is above the 2% limit");
  await length.fill("100");
  await exportButton.click();
  const receipt = modal.getByTestId("commercial-adapter-package");
  await expect(receipt).toContainText("Rail tops 5.00 mm at A and 6.00 mm at B", { timeout: 60_000 });
  const directory = await receipt.locator("code").innerText();
  const manifest = JSON.parse(fs.readFileSync(path.join(directory, "manufacturing.json"), "utf-8"));
  expect(manifest.geometry.ends.map((end: { component: string }) => end.component)).toEqual(["Low", "High"]);
  expect(manifest.files).toHaveLength(2);
});

test("cant easement snaps from level to banked track and exports flat", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Layout", exact: true }).click();
  await page.getByRole("button", { name: "Place first piece" }).click();
  const layout = page.getByRole("region", { name: "Layout placement" });
  const pieces = layout.getByRole("list", { name: "Placed track pieces" }).getByRole("listitem");
  const snap = layout.getByRole("button", { name: "Snap current piece" });
  await page.getByRole("button", { name: "Transition curve", exact: true }).click();
  await page.getByLabel("End cross-level (mm)").fill("-0.75");
  await snap.click();
  await expect(pieces.nth(1)).toHaveText("Transition · A to 1B");
  await page.getByRole("button", { name: "Export…" }).click();
  await expect(page.getByLabel("Wooden tie jig")).toBeDisabled();
  await page.getByRole("button", { name: "Export now" }).click();
  await expect(page.getByTestId("export-results")).toContainText("STL saved and verified", { timeout: 60_000 });
  await expect(page.getByTestId("export-results")).toContainText("STEP saved and verified");
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page.getByRole("button", { name: "Circular curve", exact: true }).click();
  await page.getByLabel("Angle (°, + left)").fill("15");
  await page.getByLabel("Outer rail lift (mm)").fill("0.75");
  await snap.click();
  await expect(pieces.nth(2)).toHaveText("Circular curve · A to 2B");
  await page.getByRole("button", { name: "Elevation", exact: true }).click();
  await page.getByRole("button", { name: "Check 3D joints" }).click();
  await expect(page.getByText("Frames match", { exact: true })).toHaveCount(2);
});

test("constant cant exports flat and refuses a joint to a level curve", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Circular curve" }).click();
  await page.getByLabel("Angle (°, + left)").fill("15");
  await page.getByRole("button", { name: "Layout", exact: true }).click();
  await page.getByRole("button", { name: "Place first piece" }).click();
  const layout = page.getByRole("region", { name: "Layout placement" });
  const pieces = layout.getByRole("list", { name: "Placed track pieces" }).getByRole("listitem");
  const snap = layout.getByRole("button", { name: "Snap current piece" });
  await page.getByLabel("Outer rail lift (mm)").fill("0.75");
  await snap.click();
  await expect(layout.getByRole("alert")).toContainText("cant is discontinuous");
  await expect(pieces).toHaveCount(1);
  await page.getByRole("button", { name: "Remove last piece" }).click();
  await page.getByRole("button", { name: "Place first piece" }).click();
  await snap.click();
  await expect(pieces).toHaveCount(2);
  await page.getByRole("button", { name: "Elevation", exact: true }).click();
  await page.getByRole("button", { name: "Check 3D joints" }).click();
  await expect(page.getByRole("table", { name: "3D joint results" })).toContainText("Frames match");

  await page.getByRole("button", { name: "Export…" }).click();
  await expect(page.getByLabel("Wooden tie jig")).toBeDisabled();
  await page.getByRole("button", { name: "Export now" }).click();
  const files = page.getByTestId("export-results");
  await expect(files).toContainText("STL saved and verified", { timeout: 60_000 });
  await expect(files).toContainText("STEP saved and verified");
});

test("S-curve preset exports and snaps between equal-radius curves in opposite directions", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Circular curve" }).click();
  await page.getByRole("button", { name: "Layout", exact: true }).click();
  await page.getByRole("button", { name: "Place first piece" }).click();
  const layout = page.getByRole("region", { name: "Layout placement" });
  const pieces = layout.getByRole("list", { name: "Placed track pieces" }).getByRole("listitem");
  const snap = layout.getByRole("button", { name: "Snap current piece" });

  await page.getByRole("button", { name: "S-curve", exact: true }).click({ timeout: 8_000 });
  const start = Number(await page.getByLabel("Start curvature (1/mm)").inputValue());
  const end = Number(await page.getByLabel("End curvature (1/mm)").inputValue());
  expect(start).toBeCloseTo(1 / 457.2, 10);
  expect(end).toBeCloseTo(-start, 10);
  await page.getByLabel("Length (mm)", { exact: true }).fill("150");
  await snap.click();
  await expect(pieces.nth(1)).toHaveText("S-curve · A to 1B");
  await page.getByRole("button", { name: "Export…" }).click();
  await page.getByRole("button", { name: "Export now" }).click();
  const files = page.getByTestId("export-results");
  await expect(files).toContainText("STL saved and verified", { timeout: 60_000 });
  await expect(files).toContainText("STEP saved and verified");
  await page.getByRole("button", { name: "Close", exact: true }).click();

  await page.getByRole("button", { name: "Circular curve" }).click();
  await page.getByLabel("Angle (°, + left)").fill("-30");
  await snap.click();
  await expect(pieces.nth(2)).toHaveText("Circular curve · A to 2B");
  const lines = await layout.getByRole("img", { name: "Track layout plan" }).locator("polyline").evaluateAll((elements) =>
    elements.map((line) => line.getAttribute("points")!.split(" ").map((pair) => pair.split(",").map(Number))));
  for (let i = 1; i < lines.length; i++) {
    expect(lines[i][0][0]).toBeCloseTo(lines[i - 1].at(-1)![0], 8);
    expect(lines[i][0][1]).toBeCloseTo(lines[i - 1].at(-1)![1], 8);
  }
});

test("layout snaps a straight, transition and curve and preserves the plan after a refusal", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Layout", exact: true }).click();
  await page.getByRole("button", { name: "Place first piece" }).click();
  const layout = page.getByRole("region", { name: "Layout placement" });
  const snap = layout.getByRole("button", { name: "Snap current piece" });
  const pieces = layout.getByRole("list", { name: "Placed track pieces" }).getByRole("listitem");

  await page.getByRole("button", { name: "Circular curve" }).click();
  await snap.click();
  await expect(layout.getByRole("alert")).toContainText("use a matching transition");
  await expect(pieces).toHaveCount(1);

  await page.getByRole("button", { name: "Transition curve" }).click();
  await snap.click();
  await expect(pieces.nth(1)).toHaveText("Transition · A to 1B");
  await page.getByRole("button", { name: "Circular curve" }).click();
  await snap.click();
  await expect(pieces.nth(2)).toHaveText("Circular curve · A to 2B");

  const plan = layout.getByRole("img", { name: "Track layout plan" });
  const lines = await plan.locator("polyline").evaluateAll((elements) => elements.map((line) =>
    line.getAttribute("points")!.split(" ").map((pair) => pair.split(",").map(Number))));
  expect(lines).toHaveLength(3);
  expect(lines[1][0][0]).toBeCloseTo(120, 8);
  expect(lines[1][0][1]).toBeCloseTo(0, 8);
  expect(lines[2][0][0]).toBeCloseTo(lines[1].at(-1)![0], 8);
  expect(lines[2][0][1]).toBeCloseTo(lines[1].at(-1)![1], 8);
  expect(lines[2].at(-1)![1]).toBeLessThan(lines[2][0][1]);

  await page.getByRole("button", { name: "Top", exact: true }).click();
  await page.getByRole("button", { name: "Layout", exact: true }).click();
  await expect(pieces).toHaveCount(3);
  await layout.getByRole("button", { name: "Remove last piece" }).click();
  await expect(layout.getByLabel("Open end")).toHaveValue("2:B");
  await expect(pieces).toHaveCount(2);
});

test("elevation meets a route target with adjustable piece grades and operating limit", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Layout", exact: true }).click();
  await page.getByRole("button", { name: "Place first piece" }).click();
  await page.getByLabel("Length (mm)", { exact: true }).fill("180");
  await page.getByRole("button", { name: "Snap current piece" }).click();
  await expect(page.getByRole("list", { name: "Placed track pieces" }).getByRole("listitem")).toHaveCount(2);
  await page.getByRole("button", { name: "Elevation", exact: true }).click();
  const elevation = page.getByRole("region", { name: "Elevation planning" });
  await elevation.getByLabel("Start elevation (mm)").fill("10");
  await elevation.getByLabel("Target elevation (mm)").fill("16");
  await expect(elevation.getByRole("status")).toHaveText("End elevation 16.00 mm. Rise 6.00 mm.");
  const rows = elevation.getByRole("table", { name: "Piece elevations" }).getByRole("row");
  await expect(rows.nth(1).getByRole("cell").nth(3)).toHaveText("2.00");
  await expect(rows.nth(2).getByRole("cell").nth(3)).toHaveText("2.00");

  await elevation.getByLabel("Piece 1 locked grade (%)").fill("1");
  await expect(rows.nth(2).getByRole("cell").nth(3)).toHaveText("2.67");
  await expect(elevation.getByRole("alert")).toHaveText("Above 2% on piece 2.");
  await elevation.getByLabel("Warn above (%)").fill("3");
  await expect(elevation.getByRole("alert")).toHaveCount(0);
  await elevation.getByLabel("Piece 2 locked grade (%)").fill("2");
  await expect(elevation.getByRole("alert")).toContainText("miss the target elevation");

  await elevation.getByLabel("Piece 1 locked grade (%)").clear();
  await elevation.getByLabel("Piece 2 locked grade (%)").clear();
  await elevation.getByLabel("Set by").selectOption("grade");
  await elevation.getByLabel("Route grade (%)").fill("-2");
  await expect(elevation.getByRole("status")).toHaveText("End elevation 4.00 mm. Rise -6.00 mm.");
  await expect(elevation.getByRole("img", { name: "Side profile of track elevations" })).toBeVisible();
});

test("elevation exports verified flat grade supports for the selected laid straight", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Printer", { exact: true }).selectOption("db:bambu-lab-a1-mini");
  await page.getByRole("button", { name: "Layout", exact: true }).click();
  await page.getByRole("button", { name: "Place first piece" }).click();
  await page.getByRole("button", { name: "Elevation", exact: true }).click();
  const elevation = page.getByRole("region", { name: "Elevation planning" });
  await elevation.getByLabel("Start elevation (mm)").fill("10");
  await elevation.getByLabel("Target elevation (mm)").fill("12.4");
  const panel = elevation.getByRole("group", { name: "Printable grade supports" });
  await panel.getByLabel("Benchwork elevation (mm)").fill("0");
  await panel.getByLabel("Support count").fill("3");
  await panel.getByLabel("Support length (mm)").fill("12");
  await panel.getByRole("button", { name: "Export grade supports…" }).click();
  const output = page.getByTestId("grade-support-package");
  await expect(output).toContainText("3 supports for 1A → 1B saved and verified");
  const folder = await output.locator("code").innerText();
  const manifest = JSON.parse(fs.readFileSync(path.join(folder, "manufacturing.json"), "utf-8"));
  expect(manifest.rail_elevations_mm).toEqual([10, 12.4]);
  expect(manifest.parts).toHaveLength(3);
  expect(manifest.files).toHaveLength(6);
  expect(manifest.files.every((file: { verification: { checks: { flat_support: boolean } } }) => file.verification.checks.flat_support)).toBe(true);
});

test("curve grade supports export flat parts and report the installed tilt", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Circular curve" }).click();
  await page.getByRole("button", { name: "Layout", exact: true }).click();
  await page.getByRole("button", { name: "Place first piece" }).click();
  await page.getByRole("button", { name: "Elevation", exact: true }).click();
  const elevation = page.getByRole("region", { name: "Elevation planning" });
  await elevation.getByLabel("Start elevation (mm)").fill("10");
  await elevation.getByLabel("Target elevation (mm)").fill("12.4");
  const panel = elevation.getByRole("group", { name: "Printable grade supports" });
  await panel.getByLabel("Benchwork elevation (mm)").fill("0");
  await panel.getByLabel("Support count").fill("3");
  await panel.getByLabel("Support length (mm)").fill("12");
  await panel.getByRole("button", { name: "Export grade supports…" }).click();
  const output = page.getByTestId("grade-support-package");
  await expect(output).toContainText("3 supports for 1A → 1B saved and verified");
  await expect(output).toContainText("Installed curve end grades");
  await expect(output).toContainText("Maximum rail cross-level");
  const folder = await output.locator("code").innerText();
  const manifest = JSON.parse(fs.readFileSync(path.join(folder, "manufacturing.json"), "utf-8"));
  expect(manifest.rail_elevations_mm).toEqual([10, 12.4]);
  expect(manifest.parts).toHaveLength(3);
  expect(manifest.files).toHaveLength(6);
  expect(manifest.curve_mount.max_crosslevel_mm).toBeGreaterThan(0);
  expect(manifest.files.every((file: { verification: { checks: { flat_support: boolean } } }) => file.verification.checks.flat_support)).toBe(true);
});

test("vertical easement smooths the grade change and keeps the endpoint heights", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Layout", exact: true }).click();
  await page.getByRole("button", { name: "Place first piece" }).click();
  await page.getByRole("button", { name: "Snap current piece" }).click();
  await expect(page.getByRole("list", { name: "Placed track pieces" }).getByRole("listitem")).toHaveCount(2);
  await page.getByRole("button", { name: "Snap current piece" }).click();
  await expect(page.getByRole("list", { name: "Placed track pieces" }).getByRole("listitem")).toHaveCount(3);
  await page.getByRole("button", { name: "Elevation", exact: true }).click();
  const elevation = page.getByRole("region", { name: "Elevation planning" });
  await elevation.getByLabel("Start elevation (mm)").fill("10");
  await elevation.getByLabel("Set by").selectOption("grade");
  await elevation.getByLabel("Route grade (%)").fill("2");
  await elevation.getByLabel("Piece 1 locked grade (%)").fill("0");
  const spatialCheck = elevation.getByRole("button", { name: "Check 3D joints" });
  const spatialRows = elevation.getByRole("table", { name: "3D joint results" }).getByRole("row");
  await spatialCheck.click();
  await expect(spatialRows.nth(1)).toContainText("grades are discontinuous");
  await expect(spatialRows.nth(2)).toContainText("Frames match");
  await elevation.getByRole("checkbox", { name: "Smooth grade changes" }).check();
  const defaultLength = elevation.getByLabel("Default easement length (mm)");
  await defaultLength.fill("245");
  await expect(elevation.getByRole("alert")).toContainText("must fit in the adjoining pieces");
  await defaultLength.fill("60");
  const joint = elevation.getByRole("table", { name: "Vertical easement joints" });
  await expect(joint).toContainText("90.00–150.00");
  const rows = elevation.getByRole("table", { name: "Piece elevations" }).getByRole("row");
  await expect(rows.nth(1).getByRole("cell").nth(2)).toHaveText("10.15");
  await expect(rows.nth(2).getByRole("cell").nth(1)).toHaveText("10.15");
  await expect(elevation.getByRole("status")).toContainText("End elevation 14.80 mm");
  await expect(elevation.getByRole("img", { name: "Side profile of track elevations" }).locator(".elevation-curve")).toHaveCount(1);
  await expect(spatialRows).toHaveCount(0);
  await spatialCheck.click();
  await expect(spatialRows.nth(1)).toContainText("10.15");
  await expect(spatialRows.nth(1)).toContainText("1.00 → 1.00");
  await expect(spatialRows.nth(1)).toContainText("Frames match");
  const supports = elevation.getByRole("group", { name: "Printable grade supports" });
  await expect(supports.getByLabel("Track piece").locator("option")).toHaveCount(1);
  await expect(supports.getByLabel("Track piece")).toHaveValue("3");
  const printable = elevation.getByRole("group", { name: "Printable vertical transition" });
  await printable.getByLabel("Benchwork elevation (mm)").fill("0");
  await printable.getByRole("button", { name: "Export vertical transition" }).click();
  const exportedTransition = page.getByTestId("vertical-transition-package");
  await expect(exportedTransition).toContainText("saved and verified as STL and STEP");
  const transitionFolder = await exportedTransition.locator("code").innerText();
  const transition = JSON.parse(fs.readFileSync(path.join(transitionFolder, "manufacturing.json"), "utf-8"));
  expect(transition.station_range_mm).toEqual([90, 150]);
  expect(transition.rail_end_mm).toBeCloseTo(10.6, 10);
  expect(transition.files).toHaveLength(2);
  expect(transition.files.every((file: { verification: { checks: { flat_support: boolean } } }) => file.verification.checks.flat_support)).toBe(true);
  await joint.getByRole("spinbutton").fill("0");
  await expect(joint).toContainText("Sharp joint");
  await expect(rows.nth(1).getByRole("cell").nth(2)).toHaveText("10.00");
  await expect(supports.getByLabel("Track piece").locator("option")).toHaveCount(3);
});

test("wooden tie jig export is optional and writes verified STL and STEP", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Export…" }).click();
  const dialog = page.getByRole("dialog", { name: "Export track" });
  const toggle = dialog.getByRole("checkbox", { name: "Wooden tie jig" });
  const clearance = dialog.getByLabel("Pocket clearance per side (mm)");
  await expect(toggle).not.toBeChecked();
  await toggle.check();
  await expect(clearance).toHaveValue("0.30");
  await toggle.uncheck();
  await expect(clearance).toBeHidden();
  await toggle.check();
  const stock = dialog.getByRole("group", { name: "Measured wood tie dimensions" });
  await expect(stock.getByLabel("Thickness (mm)")).not.toHaveValue("");
  await stock.getByLabel("Length (mm)", { exact: true }).fill("28.4");
  await stock.getByLabel("Width (mm)", { exact: true }).fill("2.2");
  await stock.getByLabel("Thickness (mm)").fill("1.7");
  await clearance.fill("0.40");
  const options = dialog.getByRole("group", { name: "Jig options" });
  const ports = options.getByRole("checkbox", { name: "Push-out ports" });
  const marks = options.getByRole("checkbox", { name: "Centerline groove" });
  const walls = options.getByRole("checkbox", { name: "Check minimum wall thickness" });
  await expect(ports).toBeChecked();
  await ports.uncheck();
  await expect(options.getByLabel("Port diameter (mm)")).toBeHidden();
  await ports.check();
  await options.getByLabel("Port diameter (mm)").fill("1.2");
  await marks.uncheck();
  await expect(options.getByLabel("Groove depth (mm)")).toBeHidden();
  await marks.check();
  await options.getByLabel("Groove width (mm)").fill("1.1");
  await options.getByLabel("Groove depth (mm)").fill("0.35");
  await walls.uncheck();
  await expect(options.getByLabel("Minimum wall (mm)")).toBeHidden();
  await walls.check();
  await options.getByLabel("Minimum wall (mm)").fill("0.45");
  await options.getByLabel("Floor thickness (mm)").fill("1.4");
  await options.getByLabel("Pocket depth (mm)").fill("0.65");
  await dialog.getByRole("button", { name: "Export now" }).click();
  const results = dialog.getByTestId("export-results");
  await expect(results).toContainText(/STL saved and verified: .*rw_tie_jig_.*\.stl/);
  await expect(results).toContainText(/STEP saved and verified: .*rw_tie_jig_.*\.step/);
});

test("fully printed straight exports integral rails and returns to hybrid on a curve", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Manufacturing mode").selectOption("fully_printed");
  await expect(page.getByText("Printed rails · part of the solid")).toBeVisible();
  await expect(page.getByTestId("findings")).toContainText("PRINT-001");
  await page.getByRole("button", { name: "Export…" }).click();
  await page.getByRole("button", { name: "Export now" }).click();
  await expect(page.getByTestId("export-results")).toContainText("STL saved and verified", { timeout: 60_000 });
  await expect(page.getByTestId("export-results")).toContainText("STEP saved and verified");
  await page.getByRole("button", { name: "Close", exact: true }).click();
  await page.getByRole("button", { name: "Circular curve" }).click();
  await expect(page.getByLabel("Manufacturing mode")).toHaveValue("hybrid_metal_rail");
  await expect(page.getByText("Metal rails · preview only")).toBeVisible();
});

test("sleeper details are optional and show printer-specific nozzle feedback", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Printer", { exact: true }).selectOption({ value: "db:bambu-lab-a1-mini" });
  await expect(page.getByLabel("Tie plates")).not.toBeChecked();
  await page.getByLabel("Tie plates").check();
  await page.getByLabel("Fasteners").selectOption("spike");
  await page.getByLabel("Detail size (mm)").fill("0.25");
  await expect(page.getByTestId("findings")).toContainText("MFG-005");
  await page.getByLabel("Fasteners").selectOption("clip");
  await expect(page.getByTestId("findings")).toContainText("clip blocks");
  await page.getByLabel("Tie plates").uncheck();
  await page.getByLabel("Fasteners").selectOption("none");
  await expect(page.getByLabel("Detail size (mm)")).toHaveCount(0);
  await expect(page.getByTestId("findings")).not.toContainText("MFG-005");
});

test("dragging track end changes length and bends a plain straight", async ({ page }) => {
  await page.goto("/");
  await expect(page.getByLabel("Length (mm)", { exact: true })).toHaveValue("120");
  await page.getByRole("button", { name: "Edit shape" }).click();
  const end = page.getByRole("button", { name: "Drag end B" });
  async function dragTo(x: number, y: number) {
    const screen = await end.evaluate((element, target) => {
      const handle = element as SVGCircleElement;
      const transform = handle.getScreenCTM()!;
      const start = new DOMPoint(handle.cx.baseVal.value, handle.cy.baseVal.value).matrixTransform(transform);
      const finish = new DOMPoint(target[0], -target[1]).matrixTransform(transform);
      return { from: [start.x, start.y], to: [finish.x, finish.y] };
    }, [x, y]);
    await page.mouse.move(screen.from[0], screen.from[1]);
    await page.mouse.down();
    await page.mouse.move(screen.to[0], screen.to[1], { steps: 7 });
    await page.mouse.up();
  }
  await dragTo(145, 0);
  await expect.poll(async () => Number(await page.getByLabel("Length (mm)", { exact: true }).inputValue())).toBeCloseTo(145, 0);
  await expect.poll(async () => Number(await end.getAttribute("cx"))).toBeCloseTo(145, 0);
  await dragTo(120, 26);
  await expect(page.getByLabel("Radius (mm)", { exact: true })).toBeVisible();
  await expect(page.getByTestId("status-geometry")).toHaveText("Geometry: valid");
});

test("choose concrete, irregular ties, a joiner and base holes and export", async ({ page }) => {
  await page.goto("/");
  await page.getByLabel("Tie style").selectOption("concrete");
  await page.getByLabel("Irregular spacing").check();
  await page.getByLabel("Slightly skewed ties").check();
  await page.getByLabel("Pattern seed").fill("7");
  await page.getByLabel("End joiner").selectOption("both");
  await page.getByLabel("Joiner style").selectOption("dovetail");
  await expect(page.getByText("Lower the tab into the socket. Lift to release.")).toBeVisible();
  await page.getByLabel("Mounting holes").check();
  await expect(page.getByLabel("Hole diameter (mm)")).toBeVisible();
  await page.getByLabel("Ties between pairs").fill("4");
  await page.getByLabel("Number of pairs").fill("99");
  await expect(page.getByTestId("findings")).toContainText("GEO-012");
  await page.getByLabel("Number of pairs").fill("2");
  await expect(page.getByTestId("status-geometry")).toHaveText("Geometry: valid", { timeout: 30_000 });
  await page.getByRole("button", { name: "Export…" }).click();
  await page.getByRole("button", { name: "Export now" }).click();
  await expect(page.getByTestId("export-results")).toContainText("STEP saved and verified", { timeout: 50_000 });
  await expect(page.getByTestId("export-results")).toContainText("STL saved and verified");
});
