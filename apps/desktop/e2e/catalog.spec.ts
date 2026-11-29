import { expect, test } from "@playwright/test";

test("save, attach verified files, and reopen an earlier production revision", async ({ page }) => {
  const catalog = page.getByRole("button", { name: "Asset catalog", exact: true });
  await page.goto("/");
  await expect(page.getByTestId("status-geometry")).toHaveText("Geometry: valid");
  await catalog.click();
  await page.getByLabel("Asset name").fill("HO catalog yard lead");
  await page.getByRole("button", { name: "Save new asset" }).click();
  await expect(page.getByTestId("catalog-length")).toHaveText("120 mm");
  await page.getByLabel("Search assets").fill("no such asset");
  await expect(page.getByText("No matching assets.")).toBeVisible();
  await page.getByLabel("Search assets").fill("HO");
  await page.getByLabel("Filter by track type").selectOption("curve");
  await expect(page.getByText("No matching assets.")).toBeVisible();
  await page.getByLabel("Filter by track type").selectOption("straight");
  await expect(page.getByRole("button", { name: /HO catalog yard lead/ })).toBeVisible();

  await page.getByLabel("Printer", { exact: true }).selectOption("db:bambu-lab-a1-mini");
  await page.getByRole("button", { name: "Manufacturing plan", exact: true }).click();
  await page.getByRole("button", { name: "Recalculate" }).click();
  const attach = page.getByRole("button", { name: "Attach geometry to catalog" });
  await expect(attach).toBeEnabled({ timeout: 60_000 });
  await attach.click();
  await expect(page.getByText("Verified geometry saved to the catalog.")).toBeVisible({ timeout: 60_000 });
  await catalog.click();
  await page.getByRole("button", { name: "Use for production" }).click();
  await expect(page.getByTestId("catalog-production")).toHaveText("Production revision");

  await page.getByLabel("Length (mm)", { exact: true }).fill("150");
  await page.getByRole("button", { name: "Save current design as revision" }).click();
  await expect(page.getByTestId("catalog-length")).toHaveText("150 mm");
  await page.reload();
  await catalog.click();
  await page.getByRole("button", { name: /HO catalog yard lead/ }).click();
  await expect(page.getByTestId("catalog-length")).toHaveText("150 mm");
  await page.getByLabel("Saved revision", { exact: true }).selectOption({ value: "1" });
  await expect(page.getByTestId("catalog-length")).toHaveText("120 mm");
  await expect(page.getByTestId("catalog-production")).toHaveText("Production revision");
  await expect(page.getByText("STL + STEP")).toBeVisible();
});
