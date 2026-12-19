import "./style.css";
import { api, type Simulation, type Strategy, type Template } from "./api";
import { aiMarkup, initAI, showWorkspaceDNA, explainWorkspaceDNA } from "./features/ai";
import { initPricing } from "./features/pricing";
import { initMarket, type AskStrategyPrefill } from "./features/market";
import { initSymbolSearch } from "./features/symbol-search";
import { $, formNumber } from "./ui";
import { chart, initChartHover, escapeHtml as esc, money } from "./chart";

let templates: Template[] = [];
let strategy: Strategy;
type Snapshot = {
  result: Simulation;
  strategy: Strategy;
  assumptions: Record<string, number>;
};
let latest: Snapshot | null = null;
let generation = 0;
let strategyDatesReady = false;
let disposeStrategySymbols = () => {};
let strategyWorkspaceReady = false;
let pendingAskPrefill: AskStrategyPrefill | null = null;
let timer: ReturnType<typeof setTimeout>;
let comparisons: { label: string; snapshot: Snapshot }[] = [];

$("#app").innerHTML = `
  <header class="topbar"><a class="skip-link" href="#content">Skip to content</a><a class="brand" href="/" aria-label="Options Lab home"><span class="brand-icon">∿</span> Options<span>Lab</span></a>
    <nav aria-label="Main navigation"><button class="nav-button active" data-tab="market" aria-current="page">Options chain</button><button class="nav-button" data-tab="workspace">Strategy workspace</button><button class="nav-button" data-tab="pricing">Pricing lab</button><button class="nav-button" data-tab="ai-research">AI builder</button><button class="nav-button" id="account-nav" data-tab="account">Sign in</button></nav>
    <span class="badge">Research mode</span></header>
  <main id="content">
    <section id="workspace" class="tab-panel" hidden>
      <div class="page-heading"><div><h1>Strategy workspace</h1><p class="subtitle">Build a position and compare potential outcomes.</p></div><span class="sample-label">Synthetic DEMO data</span></div>
      <div id="startup-error" class="error" role="alert" hidden></div>
      <div class="workspace-grid">
        <aside class="panel builder"><div class="panel-heading"><h2>Strategy builder</h2><span class="muted">11 strategies</span></div>
          <label>Strategy<select id="strategy-select" disabled><option>Loading strategies…</option></select></label>
          <form id="strategy-form"><div id="leg-editor"></div><button class="primary full" type="submit" id="analyze-button" disabled>Analyze strategy</button></form>
          <p class="small muted">Premiums are editable entry assumptions, not live quotes. Values include position size and entry fees.</p>
        </aside>
        <div class="results-column">
          <div id="strategy-error" class="error" role="alert" hidden></div>
          <div class="metrics" id="metrics"><div class="metric"><span>Results</span><strong>Loading…</strong></div></div>
          <section class="panel chart-panel"><div class="panel-heading"><h2>What if the stock price changes?</h2><span id="calculation-status" role="status">Waiting for API</span></div>
            <form id="scenario-form" class="what-if-controls">
              <div class="what-if-row"><label>When?<select id="scenario-mode" name="mode"><option value="expiry">At expiration</option><option value="before">Before expiration</option></select></label><label>Test stock price ($)<input aria-label="Test stock price" name="spot" type="number" min="0.01" step="any" value="100" required></label></div>
              <input name="days" type="hidden" value="45">
              <fieldset id="before-expiry-controls" hidden disabled><legend>Before-expiration assumptions</legend><div class="what-if-row"><label>Days remaining<input aria-label="Days remaining" name="remaining" type="number" min="0" max="45" step="1" value="45" required><span class="input-help">0 means expiration day.</span></label><label>Expected volatility (%)<input aria-label="Expected volatility" name="volatility" type="number" min="0" max="500" step="any" value="20" required><span class="input-help">How much the stock may move, not its direction.</span></label></div><details><summary>Advanced assumptions</summary><div class="what-if-row"><label>Interest rate (%)<input name="rate" type="number" min="-100" max="100" step=".1" value="5" required></label><label>Dividend yield (%)<input name="dividend" type="number" min="0" max="100" step=".1" value="0" required></label></div></details></fieldset>
            </form>
            <div class="scenario-summary" id="scenario-summary" aria-live="polite"></div>
            <div class="legend"><span class="legend-expiry">Profit / loss at expiration</span><span class="legend-scenario" id="scenario-legend" hidden>Estimated before expiration</span></div>
            <div id="payoff-chart" class="chart-container"></div>
            <p class="small muted chart-axis-help">Across: stock price · Up/down: total position profit or loss, including entry costs.</p>
            <div id="break-evens" class="break-evens">Break-even prices will appear here.</div>
            <details><summary>Model assumptions & chart data</summary><div id="assumptions"></div><div class="table-wrap" id="chart-data"></div></details>
          </section>
          <section class="panel"><div class="panel-heading"><h2>Strategy DNA</h2><div class="dna-actions"><button id="workspace-dna-button" type="button" disabled>View profile</button><button id="workspace-dna-ai" type="button" disabled>AI explanation</button></div></div><p class="small muted">Risk profile at the selected stock price and full position horizon. AI explanation requires an account and API key.</p><label>Portfolio value (USD, optional)<input id="workspace-portfolio-value" type="number" min="0.01" max="1000000000000" step="any" placeholder="Enter to estimate concentration"></label><div id="workspace-dna" aria-live="polite"></div><p id="workspace-dna-summary" aria-live="polite"></p></section>
          <section class="panel"><div class="panel-heading"><div><p class="eyebrow">SIDE BY SIDE</p><h2>Compare strategies</h2></div><button id="save-comparison" disabled>Save for comparison</button></div>
            <p class="muted small">Save up to four snapshots. Each preserves its own inputs; comparisons are for this session.</p><div id="comparisons"><p class="empty">Your saved strategies will appear here.</p></div>
          </section>
        </div>
      </div>
    </section>
    <section id="pricing" class="tab-panel" hidden>
      <div class="page-heading"><div><h1>Pricing lab</h1><p class="subtitle">European Black–Scholes and American early-exercise pricing, in one place.</p></div></div>
      <div class="lab-grid"><section class="panel"><h2>Contract & assumptions</h2><form id="pricing-form" class="form-grid">
        <label>Exercise style<select name="style"><option value="european">European</option><option value="american">American</option></select></label>
        <label>Option type<select name="type"><option value="call">Call</option><option value="put">Put</option></select></label>
        <label>Stock price<input name="spot" type="number" min=".000001" step="any" value="100" required></label>
        <label>Strike price<input name="strike" type="number" min=".000001" step="any" value="100" required></label>
        <label>Valuation time (local)<input name="valuation" type="datetime-local" value="2026-12-01T16:00" required></label>
        <label>Days until expiry<input name="days" type="number" min="0" max="10950" step="any" value="365" required></label>
        <label>Volatility (%)<input name="volatility" type="number" min="0" max="500" step="any" value="20" required></label>
        <label>Interest rate (%)<input name="rate" type="number" min="-100" max="100" step="any" value="5" required></label>
        <label>Dividend yield (%)<input name="dividend" type="number" min="0" max="100" step="any" value="0" required></label>
        <label>Tree steps<input name="steps" type="number" min="50" max="2000" value="1000" required></label>
        <label>Contract multiplier<input name="multiplier" type="number" min="1" max="1000000" value="100" required></label>
        <label>Market price for IV (per share)<input name="market_price" type="number" min="0" step="any" value="10.4505835722" required></label>
        <button class="primary" type="submit">Calculate price & Greeks</button><button id="solve-iv" type="button">Solve implied volatility</button>
      </form></section><section class="panel"><h2>Model results</h2><div id="pricing-result" aria-live="polite"><p class="empty">Enter assumptions and calculate a model value.</p></div><div id="iv-result" aria-live="polite"></div></section></div>
    </section>
    <section id="market" class="tab-panel">
      <div class="page-heading"><div><p class="eyebrow">Market research</p><h1>Options chain</h1><p class="subtitle">Search a symbol. Explore its available contracts.</p></div><span class="feed-label">Alpaca &middot; Indicative feed</span></div>
      <div class="market-search"><form id="market-form" class="market-form"><label>Stock or ETF symbol<input name="symbol" value="AAPL" placeholder="e.g. AAPL" maxlength="16" autocomplete="off" spellcheck="false" required></label><button class="primary" type="submit">Find options</button></form></div>
      <div id="market-controls" hidden><div id="chain-heading"></div><div class="chain-toolbar"><div class="option-type-tabs" role="group" aria-label="Option type"><button type="button" data-option-type="call" aria-pressed="true">Call</button><button type="button" data-option-type="put" aria-pressed="false">Put</button></div><label class="expiry-control"><span class="sr-only">Expiration</span><select id="market-expiration"></select></label><button type="button" id="chain-strategy">Strategy builder &rarr;</button></div></div>
      <div id="market-result" aria-live="polite"><div class="chain-empty"><h2>Find your next contract</h2><p>Enter a ticker to load its nearest listed expiration.<br>Browse calls or puts, ordered by strike.</p><button id="try-demo" type="button">Explore sample chain</button></div></div>
      <p class="market-note">USD prices per share. Standard contracts represent 100 shares.</p>
    </section>
    ${aiMarkup}
    <footer>Options Lab · Local research workspace <span>Model values are estimates. No trading or order execution.</span></footer>
  </main>`;

document.querySelectorAll<HTMLButtonElement>("[data-tab]").forEach((button) =>
  button.addEventListener("click", () => {
    document
      .querySelectorAll<HTMLElement>(".tab-panel")
      .forEach((panel) => (panel.hidden = panel.id !== button.dataset.tab));
    document.querySelectorAll("[data-tab]").forEach((item) => {
      item.classList.toggle("active", item === button);
      if (item === button) item.setAttribute("aria-current", "page");
      else item.removeAttribute("aria-current");
    });
    window.dispatchEvent(new Event("resize"));
  }),
);

async function legEditor() {
  disposeStrategySymbols();
  strategyDatesReady = false;
  $("#leg-editor").innerHTML = `
    <div class="form-grid compact"><label>Symbol<input name="symbol" value="${esc(strategy.legs[0].contract.underlying)}" autocomplete="off" required></label><label>Expiration<select name="expiration" required disabled><option value="">Loading dates...</option></select></label></div><p id="strategy-dates-status" class="small muted" role="status"></p>
    <label>Exercise style<select name="style"><option value="american" ${strategy.legs[0].contract.exercise_style === "american" ? "selected" : ""}>American</option><option value="european">European</option></select></label>
    <div class="legs">${strategy.legs
      .map(
        (
          leg,
          i,
        ) => `<fieldset><legend><span class="side ${leg.side}">${leg.side.toUpperCase()}</span> ${leg.contract.option_type.toUpperCase()}</legend>
      <div class="form-grid leg-fields"><label>Strike<input aria-label="Leg ${i + 1} strike" name="strike-${i}" type="number" min=".000001" step="any" value="${leg.contract.strike}" required></label><label>Premium<input aria-label="Leg ${i + 1} premium" name="premium-${i}" type="number" min="0" step="any" value="${leg.premium}" required></label><label>Contracts<input aria-label="Leg ${i + 1} contracts" name="quantity-${i}" type="number" min="1" max="1000" step="1" value="${leg.quantity}" required></label></div></fieldset>`,
      )
      .join("")}</div>
    <div class="form-grid compact"><label>Multiplier<input name="multiplier" type="number" min="1" max="1000000" value="${strategy.legs[0].contract.multiplier}" required></label><label>Fee / contract<input name="fee" type="number" min="0" step="any" value="${strategy.fee_per_contract || 0}" required></label></div>
    ${strategy.kind === "covered_call" ? `<div class="form-grid compact"><label>Shares held<input name="shares" type="number" min="0" step="1" value="${strategy.stock_shares}" required></label><label>Stock entry price<input name="stock_entry" type="number" min=".01" step="any" value="${strategy.stock_entry_price}" required></label><label>Stock entry fee<input name="stock_fee" type="number" min="0" step="any" value="${strategy.stock_fee || 0}" required></label></div>` : ""}
    ${strategy.kind === "cash_secured_put" ? `<label>Available cash<input name="cash" type="number" min="0" step="any" value="${strategy.cash_available}" required></label>` : ""}`;
  const form = $<HTMLFormElement>("#strategy-form");
  const input = $<HTMLInputElement>('#strategy-form input[name="symbol"]');
  const expiry = $<HTMLSelectElement>(
    '#strategy-form select[name="expiration"]',
  );
  const status = $("#strategy-dates-status");
  let request = 0;
  let debounce: ReturnType<typeof setTimeout>;
  const syncDays = () => {
    if (!expiry.value) return;
    const today = new Date().toISOString().slice(0, 10);
    const days = Math.max(
      0,
      Math.round((Date.parse(expiry.value) - Date.parse(today)) / 86400000),
    );
    $<HTMLInputElement>('#scenario-form input[name="days"]').value =
      String(days);
    $<HTMLInputElement>('#scenario-form input[name="remaining"]').value =
      String(days);
    scenarioInputs();
  };
  async function loadDates(initial = false) {
    clearTimeout(debounce);
    const id = ++request;
    const symbol = input.value.trim().toUpperCase();
    strategyDatesReady = false;
    expiry.disabled = true;
    expiry.innerHTML = '<option value="">Loading dates...</option>';
    $("#analyze-button").setAttribute("disabled", "");
    status.textContent = "Finding available expirations...";
    try {
      if (!/^[A-Z0-9.^-]{1,16}$/.test(symbol))
        throw new Error("Select a symbol suggestion or enter a valid ticker.");
      const dates = await api<string[]>(
        `/options/expirations/${encodeURIComponent(symbol)}?provider=${symbol === "DEMO" ? "fixture" : "alpaca"}`,
      );
      if (id !== request || !input.isConnected) return;
      if (!dates.length)
        throw new Error("No available expirations for this symbol.");
      input.value = symbol;
      expiry.innerHTML = dates
        .map((date) => `<option value="${esc(date)}">${esc(date)}</option>`)
        .join("");
      if (initial && dates.includes(strategy.legs[0].contract.expiration))
        expiry.value = strategy.legs[0].contract.expiration;
      expiry.disabled = false;
      strategyDatesReady = true;
      $("#analyze-button").removeAttribute("disabled");
      status.textContent =
        symbol === "DEMO"
          ? "Synthetic sample expirations"
          : "Available expirations from Alpaca";
      if (!initial || symbol !== "DEMO") syncDays();
    } catch (error) {
      if (id !== request || !input.isConnected) return;
      expiry.innerHTML = '<option value="">No dates loaded</option>';
      status.innerHTML = `${esc(error instanceof Error ? error.message : error)} <button type="button" id="retry-strategy-dates">Retry dates</button>`;
      $("#retry-strategy-dates").addEventListener(
        "click",
        () => void loadDates(),
      );
    }
  }
  const dispose = initSymbolSearch(input, form, {
    id: "strategy-symbol-suggestions",
    label: "Strategy symbol",
    onSelect: () => void loadDates(),
  });
  disposeStrategySymbols = () => {
    dispose();
    clearTimeout(debounce);
    request++;
  };
  input.addEventListener("input", () => {
    request++;
    clearTimeout(debounce);
    strategyDatesReady = false;
    expiry.disabled = true;
    expiry.innerHTML = '<option value="">Select a symbol</option>';
    $("#analyze-button").setAttribute("disabled", "");
    status.textContent = "Select a suggestion or finish typing the ticker.";
    debounce = setTimeout(() => void loadDates(), 500);
  });
  expiry.addEventListener("change", syncDays);
  await loadDates(true);
}

function collectStrategy(): Strategy {
  const data = new FormData($<HTMLFormElement>("#strategy-form"));
  return {
    ...strategy,
    legs: strategy.legs.map((leg, i) => ({
      ...leg,
      premium: formNumber(data, `premium-${i}`),
      quantity: formNumber(data, `quantity-${i}`),
      contract: {
        ...leg.contract,
        underlying: String(data.get("symbol")).toUpperCase(),
        expiration: String(data.get("expiration")),
        exercise_style: String(data.get("style")) as "american" | "european",
        multiplier: formNumber(data, "multiplier"),
        strike: formNumber(data, `strike-${i}`),
      },
    })),
    fee_per_contract: formNumber(data, "fee"),
    stock_shares: formNumber(data, "shares"),
    stock_entry_price: formNumber(data, "stock_entry"),
    stock_fee: formNumber(data, "stock_fee"),
    cash_available: formNumber(data, "cash"),
  };
}

function invalidate() {
  generation++;
  latest = null;
  $("#workspace-dna-button").setAttribute("disabled", "");
  $("#workspace-dna-ai").setAttribute("disabled", "");
  $("#workspace-dna").innerHTML = "";
  $("#workspace-dna-summary").textContent = "";
  $("#save-comparison").setAttribute("disabled", "");
  $("#calculation-status").textContent = "Inputs changed · recalculate";
  $("#metrics").classList.add("outdated");
  $("#payoff-chart").classList.add("outdated");
  $("#scenario-summary").classList.add("outdated");
  $("#payoff-chart").dispatchEvent(new Event("pointerleave"));
}

function scenarioInputs() {
  const data = new FormData($<HTMLFormElement>("#scenario-form"));
  const days = formNumber(data, "days");
  const before = data.get("mode") === "before";
  const remainingInput = $<HTMLInputElement>(
    '#scenario-form [name="remaining"]',
  );
  remainingInput.max = String(days);
  if (Number(remainingInput.value) > days) remainingInput.value = String(days);
  const remaining = before ? Number(remainingInput.value) : 0;
  const values = {
    spot: formNumber(data, "spot"),
    time_to_expiry_years: days / 365,
    elapsed_years: (days - remaining) / 365,
    volatility: before ? formNumber(data, "volatility") / 100 : 0.2,
    risk_free_rate: before ? formNumber(data, "rate") / 100 : 0.05,
    dividend_yield: formNumber(data, "dividend") / 100,
  };
  $("#scenario-legend").hidden = !before;
  return values;
}

async function calculate() {
  const requestId = ++generation;
  latest = null;
  $("#workspace-dna-button").setAttribute("disabled", "");
  $("#workspace-dna-ai").setAttribute("disabled", "");
  $("#workspace-dna").innerHTML = "";
  $("#workspace-dna-summary").textContent = "";
  $("#save-comparison").setAttribute("disabled", "");
  if (!strategyDatesReady) return;
  if (
    !$<HTMLFormElement>("#strategy-form").reportValidity() ||
    !$<HTMLFormElement>("#scenario-form").reportValidity()
  )
    return;
  const proposed = collectStrategy(),
    assumptions = scenarioInputs();
  $("#calculation-status").textContent = "Calculating…";
  $("#strategy-error").hidden = true;
  try {
    const result = await api<Simulation>("/strategies/simulate", {
      strategy: proposed,
      ...assumptions,
    });
    if (requestId !== generation) return;
    strategy = proposed;
    latest = { result, strategy: structuredClone(proposed), assumptions };
    const a = result.analysis;
    $("#scenario-legend").hidden = result.remaining_years <= 0;
    $("#metrics").innerHTML =
      `<div class="metric"><span>Maximum profit</span><strong class="positive">${a.unlimited_profit ? "Unlimited" : money(a.max_profit)}</strong></div><div class="metric"><span>Maximum loss</span><strong class="negative">${money(a.max_loss)}</strong></div><div class="metric"><span>Capital estimate</span><strong>${money(a.capital_required)}</strong></div><div class="metric"><span>Break-even at expiration</span><strong class="break-even-metric">${a.break_even_points.map(money).join(" / ") || "None"}</strong></div>`;
    $("#payoff-chart").innerHTML = chart(
      a.payoff,
      result.remaining_years > 0 ? result.scenario : [],
      assumptions.spot,
      $("#payoff-chart").clientWidth,
    );
    $("#metrics").classList.remove("outdated");
    $("#payoff-chart").classList.remove("outdated");
    $("#scenario-summary").classList.remove("outdated");
    $("#break-evens").textContent =
      `Break-even: ${a.break_even_points.map(money).join(" · ") || "None"}${a.break_even_intervals.length ? " · Includes zero-profit intervals (see API)" : ""} · ${money(Math.abs(a.net_premium))} ${a.net_premium >= 0 ? "debit" : "credit"} · Fees ${money(a.total_fees)}`;
    $("#scenario-summary").innerHTML =
      `<div><span>If the stock is <b>${money(assumptions.spot)}</b> ${result.remaining_years > 0 ? `with ${(result.remaining_years * 365).toFixed(0)} days remaining` : "at expiration"}</span><strong class="what-if-value ${result.scenario_pnl >= 0 ? "positive" : "negative"}">${money(Math.abs(result.scenario_pnl))} ${result.scenario_pnl > 0 ? "profit" : result.scenario_pnl < 0 ? "loss" : "— break-even"}</strong><span class="small muted">${result.remaining_years > 0 ? "Estimated position result using your assumptions." : "Total position result after entry premium and fees."}</span></div>`;
    $("#assumptions").innerHTML = (
      result.remaining_years > 0
        ? [
            `Model probability of profit: ${(result.probability_of_profit * 100).toFixed(1)}%. This is conditional on the tested stock price and remaining time, not a forecast.`,
          ]
        : []
    )
      .concat([...a.warnings, ...result.warnings])
      .map((w) => `<p class="small muted">${esc(w)}</p>`)
      .join("");
    $("#chart-data").innerHTML =
      `<table><caption>Scenario values, total position USD</caption><thead><tr><th>Stock price</th><th>Scenario P&L</th></tr></thead><tbody>${result.scenario.map((p) => `<tr><td>${money(p.stock_price)}</td><td>${money(p.pnl)}</td></tr>`).join("")}</tbody></table>`;
    $("#calculation-status").textContent = "Calculated";
    $("#save-comparison").removeAttribute("disabled");
    $("#workspace-dna-button").removeAttribute("disabled");
    $("#workspace-dna-ai").removeAttribute("disabled");
  } catch (error) {
    if (requestId !== generation) return;
    $("#strategy-error").textContent =
      error instanceof Error ? error.message : "Calculation failed";
    $("#strategy-error").hidden = false;
    $("#calculation-status").textContent = "Check inputs";
    $("#metrics").classList.add("outdated");
    $("#payoff-chart").classList.add("outdated");
  }
}

$("#strategy-form").addEventListener("submit", (event) => {
  event.preventDefault();
  clearTimeout(timer);
  void calculate();
});
$("#strategy-form").addEventListener("input", invalidate);
$("#scenario-form").addEventListener("input", () => {
  const before = $<HTMLSelectElement>("#scenario-mode").value === "before";
  const settings = $<HTMLFieldSetElement>("#before-expiry-controls");
  settings.hidden = !before;
  settings.disabled = !before;
  invalidate();
  scenarioInputs();
  clearTimeout(timer);
  timer = setTimeout(() => void calculate(), 350);
});
$("#scenario-form").addEventListener("submit", (event) => {
  event.preventDefault();
  void calculate();
});
$("#strategy-select").addEventListener("change", async () => {
  invalidate();
  strategy = structuredClone(
    templates.find(
      (t) => t.request.kind === $<HTMLSelectElement>("#strategy-select").value,
    )!.request,
  );
  await legEditor();
  await calculate();
});

function renderComparisons() {
  $("#comparisons").innerHTML = comparisons.length
    ? `<div class="table-wrap"><table><caption>Saved strategy snapshots</caption><thead><tr><th>Strategy & inputs</th><th>Max profit</th><th>Max loss</th><th>Capital</th><th>Model PoP</th><th>Scenario P&L</th><th>Action</th></tr></thead><tbody>${comparisons.map(({ label, snapshot: s }, i) => `<tr><td><strong>${esc(label)}</strong><p class="small muted">Spot ${money(s.assumptions.spot)} · IV ${(s.assumptions.volatility * 100).toFixed(0)}% · ${(s.result.remaining_years * 365).toFixed(0)} days</p><details><summary>Saved legs</summary><p class="small">${s.strategy.legs.map((l) => `${esc(l.side)} ${l.quantity} ${esc(l.contract.option_type)} @ ${money(l.contract.strike)}, premium ${money(l.premium)}`).join("<br>")}</p><p class="small">Rate ${(s.assumptions.risk_free_rate * 100).toFixed(1)}% · Yield ${(s.assumptions.dividend_yield * 100).toFixed(1)}% · Fees ${money(s.result.analysis.total_fees)}</p></details></td><td>${money(s.result.analysis.max_profit)}</td><td>${money(s.result.analysis.max_loss)}</td><td>${money(s.result.analysis.capital_required)}</td><td>${s.result.remaining_years > 0 ? `${(s.result.probability_of_profit * 100).toFixed(1)}%` : "Not applicable"}</td><td>${money(s.result.scenario_pnl)}</td><td><button data-remove="${i}" aria-label="Remove ${esc(label)}">Remove</button></td></tr>`).join("")}</tbody></table></div>`
    : '<p class="empty">Your saved strategies will appear here.</p>';
  document
    .querySelectorAll<HTMLButtonElement>("[data-remove]")
    .forEach((button) =>
      button.addEventListener("click", () => {
        comparisons.splice(Number(button.dataset.remove), 1);
        renderComparisons();
      }),
    );
}
$("#save-comparison").addEventListener("click", () => {
  if (!latest) return;
  if (comparisons.length >= 4) {
    $("#calculation-status").textContent =
      "Remove a saved strategy to add another.";
    return;
  }
  comparisons.push({
    label: templates.find((t) => t.request.kind === latest!.strategy.kind)!
      .name,
    snapshot: structuredClone(latest),
  });
  renderComparisons();
});

initPricing();

async function applyAskPrefill(prefill: AskStrategyPrefill) {
  const kind = prefill.optionType === "call" ? "long_call" : "long_put";
  const template = templates.find((item) => item.request.kind === kind);
  if (!template) {
    $("#strategy-error").textContent =
      `The ${kind.replaceAll("_", " ")} strategy template is unavailable.`;
    $("#strategy-error").hidden = false;
    return;
  }
  invalidate();
  strategy = structuredClone(template.request);
  strategy.legs[0] = {
    ...strategy.legs[0],
    premium: prefill.premium,
    quantity: 1,
    contract: {
      ...strategy.legs[0].contract,
      underlying: prefill.symbol,
      expiration: prefill.expiration,
      option_type: prefill.optionType,
      strike: prefill.strike,
      exercise_style: prefill.exerciseStyle,
      multiplier: prefill.multiplier,
    },
  };
  $<HTMLSelectElement>("#strategy-select").value = kind;
  await legEditor();
  const today = new Date().toISOString().slice(0, 10);
  const days = Math.max(
    0,
    Math.round((Date.parse(prefill.expiration) - Date.parse(today)) / 86400000),
  );
  if (prefill.underlyingPrice !== null) {
    $<HTMLInputElement>('#scenario-form input[name="spot"]').value = String(
      prefill.underlyingPrice,
    );
  }
  $<HTMLInputElement>('#scenario-form input[name="days"]').value = String(days);
  $<HTMLInputElement>('#scenario-form input[name="remaining"]').value =
    String(days);
  scenarioInputs();
  await calculate();
}

function buildStrategyFromAsk(prefill: AskStrategyPrefill) {
  $<HTMLButtonElement>('[data-tab="workspace"]').click();
  if (!strategyWorkspaceReady) {
    pendingAskPrefill = prefill;
    return;
  }
  void applyAskPrefill(prefill);
}

initMarket(buildStrategyFromAsk);
initChartHover($("#payoff-chart"));

async function start() {
  try {
    templates = await api<Template[]>("/strategies/templates");
    strategy = structuredClone(
      templates.find((t) => t.request.kind === "long_call")!.request,
    );
    $("#strategy-select").innerHTML = templates
      .map(
        (t) =>
          `<option value="${esc(t.request.kind)}" ${t.request.kind === strategy.kind ? "selected" : ""}>${esc(t.name)}</option>`,
      )
      .join("");
    $("#strategy-select").removeAttribute("disabled");
    $("#analyze-button").removeAttribute("disabled");
    await legEditor();
    await calculate();
    strategyWorkspaceReady = true;
    if (pendingAskPrefill) {
      const prefill = pendingAskPrefill;
      pendingAskPrefill = null;
      await applyAskPrefill(prefill);
    }
  } catch {
    $("#startup-error").hidden = false;
    $("#startup-error").innerHTML =
      'Cannot reach the API. Start the backend on port 8000, then <button id="retry-start">Retry connection</button>.';
    $("#retry-start").addEventListener("click", () => {
      $("#startup-error").hidden = true;
      void start();
    });
    $("#calculation-status").textContent = "API unavailable";
  }
}
window.addEventListener("resize", () => {
  if (!latest || $("#workspace").hidden) return;
  $("#payoff-chart").innerHTML = chart(
    latest.result.analysis.payoff,
    latest.result.remaining_years > 0 ? latest.result.scenario : [],
    latest.assumptions.spot,
    $("#payoff-chart").clientWidth,
  );
});
void start();

initAI();
function workspaceDNAInput() {
  if (!latest) return null;
  const a = latest.assumptions;
  return {strategy: latest.strategy, spot:a.spot, days:a.time_to_expiry_years*365, volatility:a.volatility, risk_free_rate:a.risk_free_rate, dividend_yield:a.dividend_yield, portfolio_value: Number($<HTMLInputElement>("#workspace-portfolio-value").value)||null};
}
for (const [buttonId, targetId, run] of [["#workspace-dna-button", "#workspace-dna", showWorkspaceDNA], ["#workspace-dna-ai", "#workspace-dna-summary", explainWorkspaceDNA]] as const) {
  const button = $<HTMLButtonElement>(buttonId);
  button.onclick = async () => {
    const input = workspaceDNAInput();
    if (!input) return;
    if (!$<HTMLInputElement>("#workspace-portfolio-value").reportValidity()) return;
    const revision = generation;
    const target = $(targetId);
    const temporary = document.createElement("div");
    button.disabled = true; target.textContent = "Calculating profile…";
    try { await run(input, temporary); if (revision === generation) target.replaceChildren(...temporary.childNodes); }
    catch(e) { if (revision === generation) target.textContent = e instanceof Error ? e.message : "Unable to generate profile."; }
    finally { if (revision === generation) button.disabled = false; }
  };
}
