import { test, expect } from "@playwright/test";

test("compare defined-risk strategies, change priorities and reopen the saved snapshot", async ({
  page,
}) => {
  await page.goto("/");
  await page.locator("#account-nav").click();
  await page
    .locator("#account-form input[name=email]")
    .fill(`compare-${Date.now()}@example.com`);
  await page
    .locator("#account-form input[name=password]")
    .fill("demo-password-only");
  await page
    .getByRole("button", { name: "Create account", exact: true })
    .click();
  await expect(page.locator("#account-content")).toBeVisible();
  await page.locator('[data-tab="ai-research"]').click();
  await page.route("**/api/v1/ai/parse", (route) =>
    route.fulfill({
      json: {
        symbol: "AAPL",
        current_price: null,
        outlook: "moderately_bullish",
        horizon_days: 45,
        horizon_mode: "within",
        available_capital: 5000,
        max_loss: 300,
        priority: "lower_loss",
        risk_preference: "conservative",
        objective: "Compare Apple positions",
        target_price: null,
        expected_move_pct: null,
      },
    }),
  );
  await page
    .getByLabel("Market expectations")
    .fill("Apple up moderately within 45 days, $5000 available, $300 risk.");
  await page
    .getByRole("button", { name: "Extract parameters with AI" })
    .click();
  const field = (name: string) =>
    page.locator(`#ai-build-form [name="${name}"]`);
  await expect(field("symbol")).toHaveValue("AAPL");
  await expect(field("priority")).toHaveValue("lower_loss");
  await expect(field("risk_preference")).toHaveValue("conservative");
  await expect(field("available_capital")).toHaveValue("5000");
  await expect(field("max_loss")).toHaveValue("300");
  await expect(field("current_price")).toHaveValue("");
  await expect(field("quote_mode")).toHaveValue("fresh");
  await field("quote_mode").selectOption("snapshot");
  await page.route(
    "**/api/v1/ai/build",
    async (route) => {
      const body = route.request().postDataJSON();
      expect(body.quote_mode).toBe("snapshot");
      expect(body.intent.symbol).toBe("AAPL");
      await route.fulfill({
        status: 422,
        json: { detail: "Snapshot request received" },
      });
    },
    { times: 1 },
  );
  await page
    .getByRole("button", { name: "Build & compare strategies" })
    .click();
  await expect(page.locator("#ai-status")).toHaveText(
    "Snapshot request received",
  );
  await page.locator("#ai-demo").click();
  await expect(field("quote_mode")).toHaveValue("fresh");
  await expect(page.locator("#scenario-preview")).toContainText("4.39%");
  await field("target_price").fill("106");
  await field("expected_move_pct").fill("5");
  await expect(field("target_price")).toHaveValue("");
  await field("priority").selectOption("scenario_profit");
  await field("risk_preference").selectOption("aggressive");
  const build = page.getByRole("button", {
    name: "Build & compare strategies",
  });
  await build.click();
  const summary = page.locator(".comparison-summary");
  await expect(summary).toContainText("Higher scenario profit priority");
  await expect(summary).toContainText("$105.00");
  await expect(summary).toContainText("Aggressive preference");
  await expect(page.locator(".comparison-families article")).toHaveCount(1);
  await expect(page.locator("#match-1")).toContainText("Maximum modeled size");
  await page.locator("#match-1 summary").first().click();
  await expect(page.locator("#match-1 table")).toContainText(
    "Downside protection",
  );
  await field("available_capital").fill("1");
  await build.click();
  await expect(page.getByText("No eligible positions")).toBeVisible();
  await page.locator("#account-nav").click();
  await expect(page.locator("[data-view-history]")).toHaveCount(2);
  await page.locator("[data-view-history]").last().click();
  await expect(field("available_capital")).toHaveValue("5000");
  await expect(summary).toContainText("$105.00");
  await expect(page.locator("#match-1")).toBeVisible();
  await page.setViewportSize({ width: 390, height: 844 });
  await expect(page.locator(".comparison-families")).toBeVisible();
  expect(
    await page
      .locator("#ai-results")
      .evaluate((e) => e.scrollWidth - e.clientWidth),
  ).toBeLessThanOrEqual(1);
  await page.locator("#ai-demo").click();
  await field("horizon_days").fill("80");
  await field("max_loss").fill("600");
  await field("priority").selectOption("lower_loss");
  await build.click();
  await expect(page.locator(".comparison-families article")).toHaveCount(3);
  await expect(page.locator("#match-1 h2")).toContainText("Bull put spread");
  await field("priority").selectOption("scenario_profit");
  await build.click();
  await expect(page.locator("#match-1 h2")).toContainText("Bull call spread");
  await expect(page.locator("#ai-results a[href='#match-10']")).toHaveCount(1);
});

test("legacy research opens without reranking or making a build request", async ({
  page,
}) => {
  await page.route("**/api/v1/auth/me", (route) =>
    route.fulfill({ json: { id: 1, email: "test@example.org" } }),
  );
  await page.route("**/api/v1/research", (route) =>
    route.fulfill({
      json: [
        {
          id: 5,
          created_at: 1760000000,
          result: {
            intent: { symbol: "DEMO", outlook: "bullish", max_loss: 350 },
            spot: 100,
            spot_source: "synthetic reference",
            expiration: "2027-01-15",
            days: 45,
            is_sample: true,
            warnings: ["Saved legacy comparison"],
            candidates: [],
          },
        },
      ],
    }),
  );
  const builds: string[] = [];
  page.on("request", (req) => {
    if (req.url().endsWith("/ai/build")) builds.push(req.url());
  });
  await page.goto("/");
  await page.locator("#account-nav").click();
  await page.locator("[data-view-history]").click();
  await expect(page.locator("#ai-results")).toContainText(
    "Saved legacy comparison",
  );
  await expect(page.locator("#ai-results")).toContainText("$350.00");
  expect(builds).toEqual([]);
});
