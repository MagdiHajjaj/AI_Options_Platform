import { test, expect } from "@playwright/test";

test("what-if view starts simply and chart hover explains profit and loss", async ({
  page,
}) => {
  await page.goto("/");
  await page
    .getByRole("button", { name: "Strategy workspace", exact: true })
    .click();
  await expect(page.locator("#calculation-status")).toHaveText("Calculated");
  await expect(page.locator('#scenario-form input[type="range"]')).toHaveCount(
    0,
  );
  await expect(page.locator("#before-expiry-controls")).toBeHidden();
  await expect(page.locator(".what-if-value")).toHaveText("$500.00 loss");
  await page.getByLabel("Test stock price", { exact: true }).fill("110");
  await expect(page.locator(".what-if-value")).toHaveText("$500.00 profit");
  const svg = page.locator("#payoff-chart svg");
  await svg.scrollIntoViewIfNeeded();
  const coordinates = await svg.evaluate((element) => {
    const chart = element as SVGSVGElement;
    const x =
      78 +
      (110 / Number(chart.dataset.maxX)) *
        (chart.viewBox.baseVal.width - 78 - 25);
    const point = new DOMPoint(x, 100).matrixTransform(chart.getScreenCTM()!);
    return { x: point.x, y: point.y };
  });
  await page.mouse.move(coordinates.x, coordinates.y);
  await expect(page.locator(".chart-tooltip")).toContainText(
    "Stock price $110.00",
  );
  await expect(page.locator(".chart-tooltip")).toContainText("$500.00 profit");
  await svg.focus();
  await svg.press("Home");
  await expect(page.locator(".chart-tooltip")).toContainText("$500.00 loss");
  await svg.press("Escape");
  await expect(page.locator(".chart-tooltip")).toBeHidden();
  await page.locator("#scenario-mode").selectOption("before");
  await expect(page.locator("#before-expiry-controls")).toBeVisible();
  await page.getByLabel("Days remaining", { exact: true }).fill("10");
  await expect(page.locator("#scenario-summary")).toContainText(
    "10 days remaining",
  );
  await expect(page.locator(".scenario-path")).toHaveCount(1);
  await page.locator("#scenario-mode").selectOption("expiry");
  await expect(page.locator(".what-if-value")).toHaveText("$500.00 profit");
  await expect(page.locator(".scenario-path")).toHaveCount(0);
});

test.beforeEach(async ({ page }) => {
  await page.route("**/options/underlying/AAPL", (route) =>
    route.fulfill({
      json: {
        symbol: "AAPL",
        price: 100,
        as_of: "2026-12-01T15:00:00Z",
        source: "alpaca_iex",
        is_stale: true,
      },
    }),
  );
});

test("stock price drives opposite call and put moneyness", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Explore sample chain" }).click();
  await expect(page.locator(".underlying-price")).toContainText("$100.00");
  await expect(page.locator("#chain-heading")).toContainText(
    "Synthetic reference",
  );
  const rows = page.locator(".chain-table .contract-row");
  await expect(rows).toHaveCount(3);
  for (const side of ["Call", "Put"]) {
    await page.getByRole("button", { name: side, exact: true }).click();
    for (const row of await rows.all()) {
      const strike = Number(
        (await row.locator("th").innerText()).replace(/ITM|OTM|ATM|[$,]/g, ""),
      );
      const expected =
        strike === 100
          ? "ATM"
          : (side === "Call" ? strike < 100 : strike > 100)
            ? "ITM"
            : "OTM";
      await expect(row.locator(".moneyness")).toHaveText(expected);
    }
  }
  await expect(page.locator(".spot-marker")).toContainText("$100.00");
  await page.screenshot({
    path: "test-results/chain-dark-desktop.png",
    fullPage: true,
  });
  await page.getByRole("button", { name: "Reverse strike sort" }).click();
  await expect(page.locator("th[aria-sort]")).toHaveAttribute(
    "aria-sort",
    "ascending",
  );
  await page.route("**/options/underlying/DEMO", (route) =>
    route.fulfill({ status: 503, json: { detail: "Unavailable" } }),
  );
  await page.getByRole("button", { name: "Find options" }).click();
  await expect(page.locator(".underlying-price")).toContainText("Unavailable");
  await expect(
    page.locator(".moneyness.itm, .moneyness.otm, .moneyness.atm"),
  ).toHaveCount(0);
  await expect(page.locator(".moneyness.neutral")).toHaveCount(3);
});

test("ticker autocomplete supports company names, keyboard selection and fallback", async ({
  page,
}) => {
  await page.route("**/options/symbols?q=*", (route) =>
    route.fulfill({
      json: [{ symbol: "DEMO", name: "Synthetic sample chain" }],
    }),
  );
  await page.goto("/");
  const input = page.getByRole("combobox", { name: "Stock or ETF symbol" });
  await input.fill("Synthetic");
  await expect(
    page.getByRole("option", { name: "DEMO Synthetic sample chain" }),
  ).toBeVisible();
  await input.press("ArrowDown");
  await input.press("Enter");
  await expect(input).toHaveValue("DEMO");
  await expect(page.locator("#market-result .contract-row")).toHaveCount(3);
  await expect(input).toHaveAttribute("aria-expanded", "false");
  await page.unroute("**/options/symbols?q=*");
  await page.route("**/options/symbols?q=*", (route) =>
    route.fulfill({ status: 503, json: { detail: "Unavailable" } }),
  );
  await input.fill("DEMO");
  await expect(
    page.locator("#market-form .symbol-search-status"),
  ).toContainText("Suggestions unavailable");
  await input.press("Enter");
  await expect(page.locator("#market-result .contract-row")).toHaveCount(3);
});

test("strategy symbol selection loads available expirations", async ({
  page,
}) => {
  await page.route("**/options/symbols?q=*", (route) =>
    route.fulfill({ json: [{ symbol: "AAPL", name: "Apple Inc." }] }),
  );
  await page.route("**/options/expirations/AAPL?provider=alpaca", (route) =>
    route.fulfill({ json: ["2027-01-15", "2027-02-19"] }),
  );
  await page.goto("/");
  await page
    .getByRole("button", { name: "Strategy workspace", exact: true })
    .click();
  await expect(page.locator("#calculation-status")).toHaveText("Calculated");
  const input = page.getByRole("combobox", { name: "Strategy symbol" });
  await input.fill("Apple");
  await page
    .locator("#strategy-symbol-suggestions")
    .getByRole("option")
    .click();
  const expiry = page.locator('#strategy-form select[name="expiration"]');
  await expect(input).toHaveValue("AAPL");
  await expect(expiry).toBeEnabled();
  await expect(expiry.locator("option")).toHaveCount(2);
  await expiry.selectOption("2027-02-19");
  const submitted = page.waitForRequest(
    (request) =>
      request.url().endsWith("/strategies/simulate") &&
      request.method() === "POST",
  );
  await page.getByRole("button", { name: "Analyze strategy" }).click();
  const body = (await submitted).postDataJSON();
  expect(body.strategy.legs[0].contract.underlying).toBe("AAPL");
  expect(body.strategy.legs[0].contract.expiration).toBe("2027-02-19");
  await expect(page.locator("#calculation-status")).toHaveText("Calculated");
});

test("all eleven strategies calculate and comparison snapshots retain inputs", async ({
  page,
}) => {
  const errors: string[] = [];
  page.on("pageerror", (error) => errors.push(error.message));
  await page.goto("/");
  await page
    .getByRole("button", { name: "Strategy workspace", exact: true })
    .click();
  await expect(page.locator("#calculation-status")).toHaveText("Calculated");
  await expect(page.locator("#strategy-select")).toHaveValue("long_call");
  await expect(page.locator("#metrics")).toContainText("Unlimited");
  await expect(page.locator("#metrics")).toContainText("$500.00");
  await page.locator("#strategy-select").selectOption("iron_condor");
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
    "bull_put_spread",
    "bear_call_spread",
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
  await page
    .getByRole("button", { name: "Strategy workspace", exact: true })
    .click();
  await expect(page.locator("#calculation-status")).toHaveText("Calculated");
  await page.locator("#scenario-mode").selectOption("before");
  await page.getByLabel("Days remaining", { exact: true }).fill("0");
  await expect(page.locator("#scenario-summary")).toContainText(
    "at expiration",
  );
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
  await page
    .getByRole("button", { name: "Strategy workspace", exact: true })
    .click();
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

test("symbol search discovers expirations and pairs calls with puts", async ({
  page,
}) => {
  await page.goto("/");
  await expect(page.locator("#market-expiration")).toBeHidden();
  await page.getByRole("button", { name: "Explore sample chain" }).click();
  await expect(page.locator("#market-result .contract-row")).toHaveCount(3);
  await expect(page.locator("#chain-heading")).toContainText(
    "Synthetic sample",
  );
  await expect(page.locator("#market-expiration option")).toHaveCount(2);
  await page.locator("#market-expiration").selectOption("2027-02-19");
  await expect(page.locator("#chain-heading")).toContainText("Feb 19, 2027");
  await page.locator(".quote-button").first().click();
  await expect(page.locator("#contract-detail")).toContainText("Quote time");
  await page.getByRole("button", { name: "Close contract details" }).click();
  await expect(page.locator("#contract-detail")).toBeHidden();
  await page.route("**/options/expirations/UNKNOWN?provider=alpaca", (route) =>
    route.fulfill({
      status: 404,
      json: { detail: "No supported options found for this symbol." },
    }),
  );
  await page.getByLabel("Stock or ETF symbol").fill("UNKNOWN");
  await page.getByRole("button", { name: "Find options" }).click();
  await expect(page.getByRole("alert")).toContainText("No supported options");
  await expect(page.getByRole("button", { name: "Try again" })).toBeVisible();
});

test("ask details prefill the strategy workspace", async ({ page }) => {
  await page.goto("/");
  await expect(page.locator("#calculation-status")).toHaveText("Calculated");
  await page.getByRole("button", { name: "Explore sample chain" }).click();
  await page.getByRole("button", { name: "call 100 ask details" }).click();
  await page
    .getByRole("button", { name: "Use ask in strategy workspace" })
    .click();

  await expect(page.locator("#strategy-select")).toHaveValue("long_call");
  await expect(page.locator("#calculation-status")).toHaveText("Calculated");
  await expect(page.locator('#strategy-form input[name="symbol"]')).toHaveValue(
    "DEMO",
  );
  await expect(
    page.locator('#strategy-form select[name="expiration"]'),
  ).toHaveValue("2027-01-15");
  await expect(page.getByLabel("Leg 1 strike")).toHaveValue("100");
  await expect(page.getByLabel("Leg 1 premium")).toHaveValue("5.4");
  await expect(page.getByLabel("Test stock price")).toHaveValue("100");
});

test("desktop and mobile layouts stay within viewport", async ({ page }) => {
  await page.setViewportSize({ width: 1440, height: 1050 });
  await page.goto("/");
  await page
    .getByRole("button", { name: "Strategy workspace", exact: true })
    .click();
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
  await page
    .getByRole("button", { name: "Strategy workspace", exact: true })
    .click();
  await expect(page.locator("#startup-error")).toContainText(
    "Cannot reach the API",
  );
  await page.unroute("**/api/v1/strategies/templates");
  await page.getByRole("button", { name: "Retry connection" }).click();
  await expect(page.locator("#calculation-status")).toHaveText("Calculated");
});

test("Alpaca is the default and listed dates drive quote requests", async ({
  page,
}) => {
  const sample = await (
    await page.request.get("/api/v1/options/chains/DEMO")
  ).json();
  await page.route("**/options/expirations/AAPL?provider=alpaca", (route) =>
    route.fulfill({ json: ["2027-01-15", "2028-01-21"] }),
  );
  await page.route(
    "**/options/chains/AAPL?provider=alpaca&expiration=*",
    (route) =>
      route.fulfill({
        json: {
          ...sample,
          symbol: "AAPL",
          source: "alpaca_indicative",
          feed: "indicative",
          is_sample: false,
          quotes: sample.quotes.filter(
            (q: { contract: { expiration: string } }) =>
              q.contract.expiration === "2027-01-15",
          ),
        },
      }),
  );
  await page.goto("/");
  await page.getByRole("button", { name: "Find options" }).click();
  await expect(page.locator("#chain-heading")).toContainText(
    "Alpaca indicative",
  );
  await expect(page.locator("#market-expiration")).toHaveValue("2027-01-15");
  await expect(page.locator("#market-expiration option")).toHaveCount(2);
  await expect(page.locator("#market-result .contract-row")).toHaveCount(3);
  const request = page.waitForRequest(
    "**/options/chains/AAPL?provider=alpaca&expiration=2028-01-21",
  );
  await page.locator("#market-expiration").selectOption("2028-01-21");
  await request;
  await expect(page.locator("#chain-heading")).toContainText(
    "Alpaca indicative",
  );
  for (const width of [390, 768, 1440]) {
    await page.setViewportSize({ width, height: 900 });
    expect(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= innerWidth,
      ),
    ).toBe(true);
  }
});

test("older symbol responses cannot replace an edited search", async ({
  page,
}) => {
  let release!: () => void;
  const wait = new Promise<void>((resolve) => {
    release = resolve;
  });
  await page.route(
    "**/options/expirations/AAPL?provider=alpaca",
    async (route) => {
      await wait;
      await route.fulfill({ json: ["2027-01-15"] });
    },
  );
  await page.goto("/");
  const requested = page.waitForRequest(
    "**/options/expirations/AAPL?provider=alpaca",
  );
  await page.getByRole("button", { name: "Find options" }).click();
  await requested;
  await page.getByLabel("Stock or ETF symbol").fill("MSFT");
  release();
  await expect(page.locator("#market-result")).toContainText(
    "Press Find options",
  );
  await expect(page.locator("#market-controls")).toBeHidden();
});
