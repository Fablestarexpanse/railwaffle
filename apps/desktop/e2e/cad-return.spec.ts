import { expect, test } from "@playwright/test";
import { execFileSync } from "node:child_process";
import { join, resolve } from "node:path";

test("send a catalog STEP and receive an edited revision from the Workshop", async ({ page, request }) => {
  const endpoint = `http://127.0.0.1:${process.env.RW_TEST_RPC_PORT ?? 8765}/rpc`;
  async function rpc(method: string, params: object = {}) {
    const response = await request.post(endpoint, { data: { id: "cad", method, params } });
    const body = await response.json();
    expect(body.ok, JSON.stringify(body.error)).toBe(true);
    return body.result;
  }
  const params = { kind: "straight", scale_id: "nmra-ho", length_mm: 60 };
  const printer = { id: "db:bambu-lab-a1-mini" };
  const saved = await rpc("catalog.save_track", { params, name: "Edited CAD straight" });
  const plan = await rpc("manufacturing.plan", { params, printer, options: {} });
  await rpc("catalog.attach_geometry", { asset_id: saved.asset_id, revision: 1, printer, options: {},
    plan_id: plan.plan_id, formats: ["step"] });
  const { project_root } = await rpc("meta.version");

  await page.goto("/");
  await page.getByRole("button", { name: "Asset catalog", exact: true }).click();
  await page.getByRole("button", { name: /Edited CAD straight/ }).click();
  await page.getByRole("button", { name: "STEP exchange", exact: true }).click();
  await page.getByRole("button", { name: "Export STEP for SolidCraft" }).click();
  const handoff = page.getByTestId("cad-handoff");
  await expect(handoff).toBeVisible();
  const target = join(project_root, "edited-cad-fixture.step");
  const envPath = process.platform === "win32" ? "Scripts/python.exe" : "bin/python";
  execFileSync(resolve("../../core/.venv", envPath), ["-c",
    "import sys; from build123d import Box, Pos, import_step, export_step; " +
    "export_step(import_step(sys.argv[1]) - Pos(7,0,1.2)*Box(1,4,.4), sys.argv[2])",
    await handoff.innerText(), target]);
  await page.getByLabel("Returned STEP path").fill(target);
  await page.getByRole("button", { name: "Review returned STEP" }).click();
  await expect(page.getByTestId("cad-review")).toContainText("Connection zones match the original.", { timeout: 45_000 });
  await page.getByRole("button", { name: "Save returned revision" }).click();
  await expect(page.getByTestId("catalog-cad-origin")).toContainText("External STEP from revision 1", { timeout: 45_000 });
  await page.getByText("CAD validation report", { exact: true }).click();
  await expect(page.getByText("Connection zones match the original.", { exact: true })).toBeVisible();
  await expect(page.getByRole("button", { name: "Edit saved design" })).toHaveCount(0);
  await page.getByRole("button", { name: "Use for production" }).click();
  await expect(page.getByTestId("catalog-production")).toHaveText("Production revision");
  await page.getByLabel("Saved revision", { exact: true }).selectOption({ value: "1" });
  await expect(page.getByTestId("catalog-length")).toHaveText("60 mm");
  await expect(page.getByRole("button", { name: "Edit saved design" })).toBeVisible();
});
