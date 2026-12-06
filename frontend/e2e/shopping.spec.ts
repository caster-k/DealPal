import { expect, test } from "@playwright/test";

// Browser fixtures never enter the server database and never contact retailers.
// Actual ingestion/search and robots enforcement are exercised by backend tests.
const result = {
  query: "powerbank", interpreted: { category: "power_bank" },
  total: 1, page: 1, page_size: 12, data_mode: "live", warnings: [], alternatives: [],
  results: [{
    id: "browser-fixture", title: "Test Power Bank 20000mAh", brand: "Test Brand",
    family: null, model_number: null, category: "power_bank", condition: "unknown",
    is_demo: false, specs: { capacity_mah: 20000, output_watts: 20 },
    lowest_price: 3500, lowest_listed_price: 3500, match: "possible", match_notes: [],
    offers: [{
      id: "fixture-offer", retailer: "Test retailer (browser fixture)",
      source_url: "https://example.invalid/test-powerbank", image_url: null,
      price: 3500, currency: "NPR", availability: "in_stock", warranty: null,
      quality: "incomplete", checked_at: "2026-11-16T00:00:00Z", freshness: "recent", is_demo: false,
    }],
  }],
};

test("homepage shows DealPal branding without seed details or automatic lookups", async ({ page }) => {
  const apiRequests: string[] = [];
  page.on("request", (request) => {
    if (request.url().includes("/api/v1/")) apiRequests.push(request.url());
  });
  await page.goto("/");
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Search a product.");
  await expect(page.locator(".site-header .wordmark")).toHaveText("DealPal");
  await expect(page.locator(".site-header .brand-mark")).toBeVisible();
  await expect(page.getByText("Retailer seeds")).toHaveCount(0);
  await expect(page.getByRole("link", { name: "Hukut", exact: true })).toHaveCount(0);
  await expect(page.locator("body")).not.toContainText(/sastodeals/i);
  await page.waitForLoadState("networkidle");
  expect(apiRequests).toEqual([]);
  await expect(page.locator(".site-header .brand-mark")).toHaveJSProperty("naturalWidth", 64);
});

test("a submitted search shows price, specifications and the retailer link", async ({ page }) => {
  let lookups = 0;
  await page.route("**/api/v1/search/live", async (route) => {
    expect(route.request().postDataJSON()).toEqual({ query: "powerbank" });
    lookups++;
    await route.fulfill({ json: { status: "completed", cache_hit: false, message: "Fixture check complete", sources: [] } });
  });
  await page.route("**/api/v1/products/search?*", (route) => route.fulfill({ json: result }));
  await page.goto("/");
  expect(lookups).toBe(0);
  await page.getByRole("textbox", { name: "Search electronics" }).fill("powerbank");
  await page.getByRole("button", { name: "Search", exact: true }).click();
  await expect(page.getByRole("heading", { name: "1 matching configurations" })).toBeVisible();
  await expect(page.getByText("NPR 3,500").first()).toBeVisible();
  await expect(page.locator(".spec-tags")).toContainText("20000");
  await expect(page.getByRole("link", { name: "Visit Test retailer (browser fixture)", exact: true })).toHaveAttribute("href", "https://example.invalid/test-powerbank");
  await page.getByLabel("Sort by price").selectOption("price_desc");
  await expect(page).toHaveURL(/sort=price_desc/);
  expect(lookups).toBe(1);
});

test("blocked retailers produce an honest empty state", async ({ page }) => {
  await page.route("**/api/v1/search/live", (route) => route.fulfill({ json: {
    status: "completed", cache_hit: false, message: "Checks finished", sources: [{
      id: "test", name: "Test retailer", status: "unavailable", imported: 0,
      message: "Access unavailable; no price could be verified.",
    }],
  } }));
  await page.route("**/api/v1/products/search?*", (route) => route.fulfill({ json: { ...result, results: [], total: 0 } }));
  await page.goto("/search?q=powerbank");
  await expect(page.getByText(/Access unavailable/)).toBeVisible();
  await expect(page.getByRole("heading", { name: "No matching products yet" })).toBeVisible();
  await expect(page.getByText("NPR 0")).toHaveCount(0);
});

test("the public proxy denies administrative collection", async ({ request }) => {
  const response = await request.post("/api/v1/admin/scraping-jobs", { data: { source: "hukut" } });
  expect(response.status()).toBe(404);
});
