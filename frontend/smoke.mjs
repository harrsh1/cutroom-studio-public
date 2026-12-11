// Run against the actual, local deployment. No data is seeded or published.
import { chromium } from "playwright-core";
import path from "node:path";
import assert from "node:assert/strict";
process.loadEnvFile(path.resolve("../.env"));
if (process.env.ENVIRONMENT !== "local")
  throw Error("This smoke test is restricted to the local studio");
const browser = await chromium.launch({
  executablePath: process.env.CHROME_BINARY,
  headless: true,
});
const page = await browser.newPage({ viewport: { width: 1440, height: 1000 } });
const errors = [];
page.on("pageerror", (e) => errors.push(e.name));
try {
  await page.goto(process.env.ORIGIN);
  await page.getByLabel("Username").fill(process.env.ADMIN_USERNAME);
  await page.getByLabel("Password").fill(process.env.ADMIN_PASSWORD);
  await page.getByRole("button", { name: "Enter studio" }).click();
  await page.getByRole("heading", { name: "Studio overview" }).waitFor();
  const links = await page
    .locator("nav a")
    .evaluateAll((nodes) =>
      nodes.map((n) => ({ hash: n.hash, text: n.textContent })),
    );
  assert.equal(links.length, 15);
  for (const link of links) {
    await page.locator(`nav a[href="${link.hash}"]`).click();
    await page
      .getByRole("heading", {
        level: 1,
        name: link.hash === "#overview" ? "Studio overview" : link.text,
        exact: true,
      })
      .waitFor();
  }
  await page.locator('nav a[href="#overview"]').click();
  await page.screenshot({ path: "../.runtime/studio-overview.png" });
  await page.setViewportSize({ width: 390, height: 844 });
  await page.getByRole("button", { name: "Navigation" }).click();
  await page.locator('nav a[href="#accounts"]').click();
  assert.equal(
    await page.evaluate(
      () => document.documentElement.scrollWidth <= innerWidth,
    ),
    true,
  );
  assert.deepEqual(errors, []);
  console.log(
    "Browser smoke passed: login, all 15 pages, mobile navigation, no page exceptions.",
  );
} finally {
  await browser.close();
}
