import { expect, test } from "@playwright/test";

test("review the simulated cost trade-off", async ({ page }) => {
  await page.goto("/login");
  await expect(page.locator("form")).toHaveAttribute("data-hydrated", "yes");
  await page.getByLabel("Username").fill("ada");
  await page.getByLabel("Password").fill("administrator-pass");
  await page.keyboard.press("Enter");
  await expect(page.getByRole("heading", { name: "Overview" })).toBeVisible();
  if ((page.viewportSize()?.width ?? 1280) < 768) {
    await page.getByRole("button", { name: "Open navigation" }).click();
  }
  await page.getByRole("link", { name: "Business Impact" }).click();
  await expect(page.getByText(/No observed ROI/)).toBeVisible();
  await page.getByLabel(/Compare cost optimization/).selectOption("Probabilistic");
  const surge = page.getByRole("button", { name: /Demand surge/ });
  await expect(surge).toContainText("-2.0%");
  await surge.click();
  await expect(page.getByRole("heading", { name: /Demand surge/ })).toBeVisible();
  expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth)).toBe(true);
});
