const { chromium } = require("playwright");
const fs = require("fs");
const path = require("path");

const out = path.resolve(__dirname, "../../../docs/portfolio/screenshots");
fs.mkdirSync(out, { recursive: true });

const pages = [
  ["overview", "/"],
  ["forecasts", "/forecasts"],
  ["registry", "/registry"],
  ["monitoring", "/monitoring"],
  ["pipelines", "/pipelines"],
  ["data", "/data"],
  ["inventory", "/inventory"],
  ["deployments", "/deployments"],
];

(async () => {
  const browser = await chromium.launch();
  const page = await browser.newPage({ viewport: { width: 1280, height: 800 } });
  await page.goto("http://127.0.0.1:3022/login", { waitUntil: "networkidle" });
  await page.getByRole("button", { name: "Enter the read-only demonstration" }).waitFor();
  await page.screenshot({ path: path.join(out, "login.png") });
  await page.getByRole("button", { name: "Enter the read-only demonstration" }).click();
  await page.getByText("Read-only demonstration.").waitFor();
  for (const [name, route] of pages) {
    await page.goto("http://127.0.0.1:3022" + route, { waitUntil: "networkidle" });
    await page.screenshot({ path: path.join(out, name + ".png") });
  }
  await page.goto("http://127.0.0.1:3022/experiments", { waitUntil: "networkidle" });
  const options = page.locator("select option");
  const count = await options.count();
  if (count > 1) {
    const value = await options.nth(1).getAttribute("value");
    if (value) {
      const runs = page.waitForResponse(
        (response) => response.url().includes("/runs") && response.status() === 200,
      );
      await page.locator("select").selectOption(value);
      await runs;
    }
  }
  await page.screenshot({ path: path.join(out, "experiments.png") });
  await browser.close();
  process.stdout.write("captured " + (pages.length + 2) + "\n");
})().catch((error) => {
  process.stderr.write(String(error) + "\n");
  process.exit(1);
});
