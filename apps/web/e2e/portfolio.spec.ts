import { expect, test } from "@playwright/test";
import path from "node:path";

test("inspect synthetic forecasts without a live champion", async ({page}, info) => {
  const capture = async (name: string) => {
    await page.evaluate(() => document.fonts.ready.then(() => true));
    expect(await page.evaluate(() => document.documentElement.scrollWidth <= innerWidth + 1)).toBe(true);
    if (process.env.RETAILOPS_CAPTURE === "1") {
      await page.screenshot({ path: path.resolve(__dirname, "../../../docs/portfolio/screenshots", name + "-" + info.project.name + ".png"), fullPage: true });
    }
  };
  await page.goto("/login");
  await expect(page.locator("form")).toHaveAttribute("data-hydrated","yes");
  await page.getByLabel("Username").fill("ada");
  await page.getByLabel("Password").fill("administrator-pass");
  await page.keyboard.press("Enter");
  await page.getByRole("link",{name:"Sales replay"}).click();
  await expect(page.locator(".recharts-surface").first()).toBeVisible();
  await page.getByLabel("Replay product").selectOption("FOODS_1_003");
  await page.getByLabel("Replay store").selectOption("TX_1");
  await page.getByLabel("Replay horizon").selectOption("28");
  await expect(page.getByText(/28 days ·/)).toBeVisible();
  await capture("replay");
  await page.getByText("Daily units and interval bounds").click();
  await expect(page.getByRole("row")).toHaveCount(57);
  await page.goto("/impact");
  await expect(page.getByRole("heading", {name:"Business Impact"})).toBeVisible();
  await capture("impact");
});
