import AxeBuilder from "@axe-core/playwright";
import { expect, test, type Page } from "@playwright/test";
import { clearBrowserTestStudies } from "./helpers";

const browserErrors = new WeakMap<Page, string[]>();

test.beforeEach(async ({ page, request }) => {
  await clearBrowserTestStudies(request);
  const errors: string[] = [];
  browserErrors.set(page, errors);
  page.on("pageerror", (error) => errors.push(error.message));
});

test.afterEach(async ({ page }) => {
  expect(browserErrors.get(page) ?? []).toEqual([]);
});

test("mobile navigation and storage fit the viewport and remain accessible", async ({ page }) => {
  await page.goto("/");
  for (const name of ["Overview", "Tensile data and setup", "Tensile results", "Three-point bending"]) {
    await page.getByRole("button", { name, exact: true }).click();
    const width = await page.evaluate(() => ({
      viewport: document.documentElement.clientWidth,
      content: document.documentElement.scrollWidth,
    }));
    expect(width.content, `horizontal overflow on ${name}: ${JSON.stringify(width)}`).toBeLessThanOrEqual(width.viewport);
    await page.mouse.move(0, 0);
    await page.waitForTimeout(200);
    const results = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
    const serious = results.violations.filter((violation) => ["serious", "critical"].includes(violation.impact ?? ""));
    const summary = serious.map((violation) =>
      `${violation.id} (${violation.nodes.length}): ${violation.nodes.slice(0, 25).map((node) => {
        const contrast = node.any.find((check) => check.id === "color-contrast")?.data as { fgColor?: string; bgColor?: string } | undefined;
        return `${node.target.join(" ")} ${contrast?.fgColor ?? ""}/${contrast?.bgColor ?? ""}`;
      }).join("; ")}${violation.nodes.length > 25 ? "; …" : ""}`,
    );
    expect(summary).toEqual([]);
  }
  await page.getByRole("button", { name: "Open saved study" }).click();
  await expect(page.getByRole("region", { name: "Desktop study storage" })).toBeVisible();
  const width = await page.evaluate(() => ({
    viewport: document.documentElement.clientWidth,
    content: document.documentElement.scrollWidth,
  }));
  expect(width.content).toBeLessThanOrEqual(width.viewport);
  await page.mouse.move(0, 0);
  await page.waitForTimeout(200);
  const storageA11y = await new AxeBuilder({ page }).withTags(["wcag2a", "wcag2aa", "wcag21a", "wcag21aa"]).analyze();
  expect(storageA11y.violations.filter((violation) => ["serious", "critical"].includes(violation.impact ?? "")).map((violation) => violation.id)).toEqual([]);
});

test("narrow flexure results expose trace rows and metric evidence", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  await page.goto("/#/flexure");
  await page.getByRole("button", { name: "Load synthetic example" }).click();
  await page.getByRole("button", { name: "Review inputs" }).click();
  await page.getByRole("button", { name: "Analyze flexure" }).click();
  const result = page.getByRole("region", { name: "Flexure results for SYN-001" });
  await expect(result).toBeVisible({ timeout: 30_000 });
  const peak = result.getByRole("button", { name: "Observed peak · row 6" });
  await peak.focus();
  await page.keyboard.press("Enter");
  await expect(result.locator("#flex-trace-row-6")).toBeFocused();
  const trace = result.getByRole("region", { name: /Normalized trace rows/ });
  await expect(trace).toHaveAttribute("tabindex", "0");
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
  // Keep the full set of columns reachable inside the scrollable region.
  await trace.focus();
  await expect(trace).toBeFocused();
  expect(await trace.evaluate((region) => {
    region.scrollLeft = region.scrollWidth;
    return region.scrollLeft;
  })).toBeGreaterThan(0);
  expect(await page.evaluate(() => document.documentElement.scrollWidth)).toBeLessThanOrEqual(390);
});
