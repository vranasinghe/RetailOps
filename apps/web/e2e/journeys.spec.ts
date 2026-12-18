import { mkdir } from "node:fs/promises";
import path from "node:path";

import { expect, test } from "@playwright/test";

const destinations = [
  "Overview",
  "Demand Forecasts",
  "Inventory Intelligence",
  "Business Impact",
  "Data Management",
  "ML Pipelines",
  "Experiments",
  "Model Registry",
  "Monitoring",
  "Deployments",
  "Settings",
];

test("keyboard sign-in reaches every destination", async ({ page }, testInfo) => {
  const width = testInfo.project.use.viewport?.width ?? 1280;
  const shots = testInfo.outputDir;
  await mkdir(shots, { recursive: true });

  await page.goto("/login");
  await expect(page.locator("form")).toHaveAttribute("data-hydrated", "yes");
  await page.getByLabel("Username").pressSequentially("ada");
  await page.getByLabel("Password").pressSequentially("administrator-pass");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
  await page.screenshot({ path: path.join(shots, `phase08-overview-${width}.png`), fullPage: true });

  for (const label of destinations) {
    if (width < 768) {
      await page.getByRole("button", { name: "Open navigation" }).click();
    }
    await page.getByRole("link", { name: label }).click();
    await expect(page.getByRole("heading", { name: label, exact: true })).toBeVisible();
    const text = await page.locator("body").innerText();
    expect(text).not.toContain("99.9%");
    expect(text.toLowerCase()).not.toContain("accuracy score");
    const overflow = await page.evaluate(
      () => document.documentElement.scrollWidth <= document.documentElement.clientWidth + 1,
    );
    expect(overflow).toBe(true);
  }

  if (width < 768) await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("link", { name: "Demand Forecasts" }).click();
  await page.getByLabel("Job id").fill("missing-job");
  await page.getByRole("button", { name: "Load job" }).click();
  await expect(page.getByText("not_found: forecast job not found")).toBeVisible();
  await page.screenshot({ path: path.join(shots, `phase08-forecasts-${width}.png`), fullPage: true });

  if (width < 768) await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("link", { name: "Inventory Intelligence" }).click();
  const lookup = page.locator("form").first();
  await lookup.getByLabel("Item").fill("missing-item");
  await lookup.getByLabel("Store").fill("missing-store");
  await lookup.getByRole("button", { name: "Look up" }).click();
  await expect(page.getByText("No inventory row. The quantity is not filled in.")).toBeVisible();

  if (width < 768) await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("link", { name: "Data Management" }).click();
  await expect(page.getByText("Synthetic dataset. This is not the M5 file.")).toBeVisible();
  if (width >= 768) {
    await page.screenshot({ path: path.join(shots, "phase08-data-1280.png"), fullPage: true });
  }

  if (width < 768) await page.getByRole("button", { name: "Open navigation" }).click();
  await page.getByRole("link", { name: "Monitoring" }).click();
  await expect(page.getByText("actual sales for this forecast are not available")).toBeVisible();
  if (width < 768) {
    await page.screenshot({ path: path.join(shots, "phase08-monitoring-390.png"), fullPage: true });
  }
});
