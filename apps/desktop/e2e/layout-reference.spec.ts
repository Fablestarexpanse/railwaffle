import { expect, test } from "@playwright/test";

function twoPagePdf() {
  const objects = [
    "<< /Type /Catalog /Pages 2 0 R >>",
    "<< /Type /Pages /Count 2 /Kids [3 0 R 4 0 R] >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 200 100] >>",
    "<< /Type /Page /Parent 2 0 R /MediaBox [0 0 100 200] >>",
  ];
  let data = "%PDF-1.4\n";
  const offsets = objects.map((object, index) => {
    const offset = data.length;
    data += `${index + 1} 0 obj\n${object}\nendobj\n`;
    return `${String(offset).padStart(10, "0")} 00000 n \n`;
  });
  return Buffer.from(`${data}xref\n0 5\n0000000000 65535 f \n${offsets.join("")}trailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n${data.length}\n%%EOF\n`);
}

test("a scalable reference-only layout saves and reopens at the same placement", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Layout", exact: true }).click();
  const layout = page.getByRole("region", { name: "Layout placement" });
  const image = layout.getByTestId("layout-reference-image");
  const details = layout.getByText(/^Reference image(?: ·|$)/);

  await details.click();
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 300">
    <rect width="900" height="300" fill="white"/><path d="M0 150H900" stroke="black" stroke-width="10"/>
    <!-- ${"a".repeat(800_000)} -->
  </svg>`;
  const transfer = await page.evaluateHandle((content) => {
    const transfer = new DataTransfer();
    transfer.items.add(new File([content], "yard.svg", { type: "image/svg+xml" }));
    return transfer;
  }, svg);
  await layout.dispatchEvent("dragover", { dataTransfer: transfer });
  await layout.dispatchEvent("drop", { dataTransfer: transfer });
  await transfer.dispose();
  await expect(image).toHaveAttribute("opacity", "0.35");
  await layout.getByLabel("Image width (mm)").fill("450");
  await layout.getByLabel("Image left X (mm)").fill("-20");
  await layout.getByLabel("Image top Y (mm)").fill("80");
  await layout.getByLabel("Source opacity").fill("42");
  await expect(image).toHaveAttribute("height", "150");
  await expect(image).toHaveAttribute("opacity", "0.42");
  await layout.getByLabel("Layout name").fill("Reference-only yard");
  await layout.getByRole("button", { name: "Save layout", exact: true }).click();
  await expect(layout.getByText("Saved Reference-only yard.")).toBeVisible();

  await page.reload();
  await page.getByRole("button", { name: "Layout", exact: true }).click();
  await layout.getByLabel("Saved layout").selectOption({ label: "Reference-only yard" });
  await layout.getByRole("button", { name: "Open layout", exact: true }).click();
  await expect(image).toHaveAttribute("width", "450");
  await expect(image).toHaveAttribute("height", "150");
  await expect(image).toHaveAttribute("x", "-20");
  await expect(image).toHaveAttribute("y", "-80");
  await expect(image).toHaveAttribute("opacity", "0.42");

  await details.click();
  await layout.getByRole("button", { name: "Place first piece" }).click();
  const tracks = layout.getByRole("img", { name: "Track layout plan" }).locator("polyline");
  await expect(tracks).toHaveCount(1);
  await layout.getByLabel("Reference view").selectOption("original");
  await expect(image).toHaveAttribute("opacity", "1");
  await expect(tracks).toHaveCount(0);
  await layout.getByLabel("Reference view").selectOption("converted");
  await expect(image).toHaveCount(0);
  await expect(tracks).toHaveCount(1);
});

test("PDF pages render separately and the selected page persists", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Layout", exact: true }).click();
  const layout = page.getByRole("region", { name: "Layout placement" });
  const image = layout.getByTestId("layout-reference-image");
  await layout.getByText("Reference image", { exact: true }).click();
  await layout.getByLabel("Reference file").setInputFiles({ name: "pages.pdf", mimeType: "application/pdf", buffer: twoPagePdf() });
  await expect(image).toHaveAttribute("height", "150");
  await layout.getByLabel("Reference page or frame").selectOption("2");
  await expect(image).toHaveAttribute("height", "600");
  await layout.getByLabel("Layout name").fill("PDF page two");
  await layout.getByRole("button", { name: "Save layout", exact: true }).click();
  await expect(layout.getByText("Saved PDF page two.")).toBeVisible();
  await page.reload();
  await page.getByRole("button", { name: "Layout", exact: true }).click();
  await layout.getByLabel("Saved layout").selectOption({ label: "PDF page two" });
  await layout.getByRole("button", { name: "Open layout", exact: true }).click();
  await expect(image).toHaveAttribute("height", "600");
  await layout.getByText("Reference image · pages.pdf", { exact: true }).click();
  await expect(layout.getByLabel("Reference page or frame")).toHaveValue("2");
});

test("two image points set a known physical distance that survives layout reload", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Layout", exact: true }).click();
  const layout = page.getByRole("region", { name: "Layout placement" });
  const image = layout.getByTestId("layout-reference-image");
  const marks = layout.getByTestId("layout-calibration-marks");
  await layout.getByText("Reference image", { exact: true }).click();
  const svg = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 900 300"><path d="M0 150H900" stroke="black"/></svg>';
  await layout.getByLabel("Reference file").setInputFiles({ name: "Calibration yard.svg", mimeType: "image/svg+xml", buffer: Buffer.from(svg) });
  await expect(image).toBeVisible();
  await layout.getByRole("button", { name: "Calibrate image", exact: true }).click();
  await expect(image).toHaveAttribute("opacity", "1");
  const box = (await image.boundingBox())!;
  await page.mouse.click(box.x + box.width / 4, box.y + box.height / 2);
  await expect(marks.locator("circle")).toHaveCount(1);
  const firstX = Number(await marks.locator("circle").getAttribute("cx"));
  const firstY = Number(await marks.locator("circle").getAttribute("cy"));
  await page.mouse.click(box.x + box.width * 3 / 4, box.y + box.height / 2);
  const apply = layout.getByRole("button", { name: "Apply calibration" });
  await expect(apply).toBeDisabled();
  await layout.getByLabel("Distance unit").selectOption("in");
  await layout.getByLabel("Known distance").fill("10");
  await apply.click();
  await expect(layout.getByText("Calibrated distance 254 mm")).toBeVisible();
  await expect(image).toHaveAttribute("opacity", "0.35");
  const line = marks.locator("line");
  const endpoint = (side: number) => line.evaluate((element, n) => (['x', 'y'].map(axis => Number(element.getAttribute(`${axis}${n}`)))), side);
  const [a, b] = await Promise.all([endpoint(1), endpoint(2)]);
  expect(a[0]).toBeCloseTo(firstX, 8);
  expect(a[1]).toBeCloseTo(firstY, 8);
  expect(Math.hypot(a[0] - b[0], a[1] - b[1])).toBeCloseTo(254, 8);
  await layout.getByLabel("Layout name").fill("Calibrated yard");
  await layout.getByRole("button", { name: "Save layout", exact: true }).click();
  await expect(layout.getByText("Saved Calibrated yard.")).toBeVisible();

  await page.reload();
  await page.getByRole("button", { name: "Layout", exact: true }).click();
  await layout.getByLabel("Saved layout").selectOption({ label: "Calibrated yard" });
  await layout.getByRole("button", { name: "Open layout", exact: true }).click();
  await expect(marks.locator("circle").first()).toBeVisible();
  expect(await endpoint(1)).toEqual(a);
  expect(await endpoint(2)).toEqual(b);
  await layout.getByText("Reference image · Calibration yard.svg", { exact: true }).click();
  await expect(layout.getByText("Calibrated distance 254 mm")).toBeVisible();
  await layout.getByLabel("Image width (mm)").fill("600");
  await expect(marks).toHaveCount(0);
  await expect(layout.getByRole("button", { name: "Calibrate image", exact: true })).toBeEnabled();
});
