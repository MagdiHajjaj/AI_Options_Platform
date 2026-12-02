import { test, expect } from "@playwright/test";

test("all nine strategies calculate and comparison snapshots retain inputs", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await expect(page.locator("#calculation-status")).toHaveText("Calculated");
  await expect(page.locator("#metrics")).toContainText("$200.00");
  await expect(page.locator("#metrics")).toContainText("$300.00");
  await page.getByRole("button", { name: "Save for comparison" }).click();
  await page.getByLabel("Leg 1 premium", { exact: true }).fill("1.5");
  await expect(
    page.getByRole("button", { name: "Save for comparison" }),
  ).toBeDisabled();
  await page.getByRole("button", { name: "Analyze strategy" }).click();
  await expect(page.locator("#calculation-status")).toHaveText("Calculated");
  await expect(page.locator("#metrics")).toContainText("$150.00");
  await expect(page.locator("#comparisons")).toContainText("$200.00");
  const kinds = [
    "long_call",
    "long_put",
    "covered_call",
    "cash_secured_put",
    "bull_call_spread",
    "bear_put_spread",
    "straddle",
    "strangle",
  ];
  for (const kind of kinds) {
    await page.locator("#strategy-select").selectOption(kind);
    await expect(page.locator("#calculation-status")).toHaveText("Calculated");
    await expect(page.locator("#strategy-error")).toBeHidden();
  }
  await page.getByRole("button", { name: "Save for comparison" }).click();
  await expect(page.locator("#comparisons tbody tr")).toHaveCount(2);
  await page.getByRole("button", { name: "Remove Iron Condor" }).click();
  await expect(page.locator("#comparisons tbody tr")).toHaveCount(1);
  expect(errors).toEqual([]);
});

test("scenario controls, invalid collateral, and chart accessibility", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.locator("#calculation-status")).toHaveText("Calculated");
  await page.getByLabel("Days elapsed", { exact: true }).fill("45");
  await expect(page.locator("#scenario-summary")).toContainText("0 days");
  await expect(
    page.getByRole("img", { name: /Expiration payoff/ }),
  ).toBeVisible();
  await page.locator("#strategy-select").selectOption("cash_secured_put");
  await expect(page.locator("#calculation-status")).toHaveText("Calculated");
  await page.getByLabel("Available cash").fill("10");
  await page.getByRole("button", { name: "Analyze strategy" }).click();
  await expect(page.locator("#strategy-error")).toContainText(
    "cash for strike collateral",
  );
  await expect(
    page.getByRole("button", { name: "Save for comparison" }),
  ).toBeDisabled();
});

test("pricing, Greeks and IV work through the UI", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Pricing lab", exact: true }).click();
  await page.getByRole("button", { name: "Calculate price & Greeks" }).click();
  await expect(page.locator("#pricing-result")).toContainText("$10.45");
  await expect(page.locator("#pricing-result")).toContainText("0.63683");
  await page.getByRole("button", { name: "Solve implied volatility" }).click();
  await expect(page.locator("#iv-result")).toContainText("20.0000%");
  await page
    .locator("#pricing-form select[name=style]")
    .selectOption("american");
  await page.locator("#pricing-form select[name=type]").selectOption("put");
  await page.getByRole("button", { name: "Calculate price & Greeks" }).click();
  await expect(page.locator("#pricing-result")).toContainText("binomial crr");
  await expect(page.locator("#pricing-result")).toContainText("$6.09");
});

test("market data shows sample flags, filters and errors", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Market data", exact: true }).click();
  await page.getByRole("button", { name: "Load chain" }).click();
  await expect(page.locator("#market-result tbody tr")).toHaveCount(12);
  await expect(page.locator("#market-result")).toContainText(
    "SYNTHETIC SAMPLE",
  );
  await expect(page.locator("#market-result")).toContainText("missing bid");
  await page.getByLabel("Expiration (optional)").fill("2027-01-15");
  await page.getByRole("button", { name: "Load chain" }).click();
  await expect(page.locator("#market-result tbody tr")).toHaveCount(6);
  await page.locator("#market-form input[name=symbol]").fill("UNKNOWN");
  await page.getByRole("button", { name: "Load chain" }).click();
  await expect(page.locator("#market-result")).toContainText(
    "Symbol not found",
  );
});

test("desktop and mobile layouts stay within viewport", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1050 });
  await page.goto("/");
  await expect(page.locator("#calculation-status")).toHaveText("Calculated");
  await page.screenshot({
    path: "test-results/dashboard-desktop.png",
    fullPage: true,
  });
  for (const width of [390, 768]) {
    await page.setViewportSize({ width, height: 844 });
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
    ).toBe(true);
    await expect(
      page.getByRole("button", { name: "Analyze strategy" }),
    ).toBeVisible();
  }
  await page.setViewportSize({ width: 390, height: 844 });
  await page.screenshot({
    path: "test-results/dashboard-mobile.png",
    fullPage: true,
  });
});

test("API outage has a recovery path", async ({ page }) => {
  await page.route("**/api/v1/strategies/templates", (route) => route.abort());
  await page.goto("/");
  await expect(page.locator("#startup-error")).toContainText(
    "Cannot reach the API",
  );
  await page.unroute("**/api/v1/strategies/templates");
  await page.getByRole("button", { name: "Retry connection" }).click();
  await expect(page.locator("#calculation-status")).toHaveText("Calculated");
});

test("Alpaca source is explicit and never labeled as live exchange data", async ({
  page,
}) => {
  await page.goto("/");
  const sample = await (
    await page.request.get("/api/v1/options/chains/DEMO")
  ).json();
  await page.route(
    "**/api/v1/options/chains/AAPL?provider=alpaca",
    async (route) => {
      await route.fulfill({
        json: {
          ...sample,
          symbol: "AAPL",
          source: "alpaca_indicative",
          feed: "indicative",
          is_sample: false,
          expiration_from: "2026-12-02",
          expiration_to: "2027-01-16",
          retrieved_at: "2026-12-02T16:00:00Z",
          warnings: ["Indicative quotes, not live OPRA exchange quotes."],
        },
      });
    },
  );
  await page.getByRole("button", { name: "Market data", exact: true }).click();
  await page.getByLabel("Data source").selectOption("alpaca");
  await expect(page.locator("#market-form input[name=symbol]")).toHaveValue(
    "AAPL",
  );
  await page.getByRole("button", { name: "Load chain" }).click();
  await expect(page.locator("#market-result")).toContainText(
    "ALPACA INDICATIVE · NOT LIVE OPRA",
  );
  await expect(page.locator("#market-result")).toContainText(
    "Expiration scope: 2026-12-02 to 2027-01-16",
  );
  await expect(page.locator("#market-result tbody tr")).toHaveCount(12);
  await page.getByLabel("Data source").selectOption("fixture");
  await expect(page.locator("#market-form input[name=symbol]")).toHaveValue(
    "DEMO",
  );
  await expect(page.locator("#market-result")).not.toContainText(
    "ALPACA INDICATIVE",
  );
});
