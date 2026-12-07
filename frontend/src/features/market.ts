import { api, type Chain, type StockPrice } from "../api";
import { escapeHtml as esc, money } from "../chart";
import { $ } from "../ui";
import { initSymbolSearch } from "./symbol-search";

type Quote = Chain["quotes"][number];
export type AskStrategyPrefill = {
  symbol: string;
  expiration: string;
  optionType: "call" | "put";
  strike: number;
  premium: number;
  exerciseStyle: "american" | "european";
  multiplier: number;
  underlyingPrice: number | null;
};
const displayDate = (value: string) =>
  new Date(`${value}T12:00:00Z`).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  });
const price = (value: number | null | undefined) =>
  value == null ? "—" : money(value);

export function initMarket(
  onBuildStrategy: (prefill: AskStrategyPrefill) => void,
) {
  let generation = 0;
  let symbol = "";
  let provider = "alpaca";
  let optionType: "call" | "put" = "call";
  let descending = true;
  let displayed: { chain: Chain; stock: StockPrice | null } | null = null;
  const form = $<HTMLFormElement>("#market-form");
  const input = $<HTMLInputElement>("#market-form input[name=symbol]");
  const result = $("#market-result");
  const controls = $("#market-controls");
  const expiry = $<HTMLSelectElement>("#market-expiration");
  initSymbolSearch(input, form);

  function fail(error: unknown) {
    result.innerHTML = `<div class="chain-empty"><h2>Unable to load options</h2><p class="error" role="alert">${esc(error instanceof Error ? error.message : String(error))}</p><button id="retry-chain">Try again</button></div>`;
    $("#retry-chain").addEventListener("click", () => form.requestSubmit());
  }

  function render(chain: Chain, stock: StockPrice | null) {
    displayed = { chain, stock };
    document
      .querySelectorAll<HTMLButtonElement>("[data-option-type]")
      .forEach((button) =>
        button.setAttribute(
          "aria-pressed",
          String(button.dataset.optionType === optionType),
        ),
      );
    const badge = (q: Quote) => {
      if (!stock)
        return '<span class="moneyness neutral" title="Stock price unavailable">N/A</span>';
      const difference = stock.price - q.contract.strike;
      const state =
        Math.abs(difference) < 0.00000001
          ? "ATM"
          : (
                q.contract.option_type === "call"
                  ? difference > 0
                  : difference < 0
              )
            ? "ITM"
            : "OTM";
      const label = {
        ITM: "In the money",
        OTM: "Out of the money",
        ATM: "At the money",
      }[state];
      return `<span class="moneyness ${state.toLowerCase()}" title="${label} at stock price ${price(stock.price)}" aria-label="${label}">${state}</span>`;
    };
    const quotes = chain.quotes
      .filter((q) => q.contract.option_type === optionType)
      .sort(
        (a, b) =>
          (descending ? -1 : 1) * (a.contract.strike - b.contract.strike),
      );
    const marker = stock
      ? `<tr class="spot-marker"><td colspan="10"><div><strong>${price(stock.price)}</strong><span>Stock price${stock.is_stale ? " &middot; Older price" : ""}</span><i></i><span>${optionType === "call" ? (descending ? "ITM below" : "ITM above") : descending ? "ITM above" : "ITM below"}</span></div></td></tr>`
      : "";
    let inserted = false;
    const rows: string[] = [];
    for (const q of quotes) {
      if (
        stock &&
        !inserted &&
        (descending
          ? q.contract.strike <= stock.price
          : q.contract.strike >= stock.price)
      ) {
        rows.push(marker);
        inserted = true;
      }
      const be =
        q.ask == null
          ? null
          : q.contract.strike + (optionType === "call" ? q.ask : -q.ask);
      const change = be == null || !stock ? null : (be / stock.price - 1) * 100;
      const index = chain.quotes.indexOf(q);
      rows.push(
        `<tr class="contract-row"><th scope="row">${price(q.contract.strike)}${badge(q)}</th><td>${price(be)}</td><td>${change == null ? "\u2014" : `${change > 0 ? "+" : ""}${change.toFixed(2)}%`}</td><td>${q.open_interest?.toLocaleString() ?? "\u2014"}</td><td>${q.volume?.toLocaleString() ?? "\u2014"}</td><td>${q.implied_volatility == null ? "\u2014" : `${(q.implied_volatility * 100).toFixed(2)}%`}</td><td>${q.delta?.toFixed(3) ?? "\u2014"}</td><td>${q.gamma?.toFixed(3) ?? "\u2014"}</td><td><button class="quote-button sell-quote" data-quote="${index}" aria-label="${optionType} ${q.contract.strike} bid details">${price(q.bid)}</button></td><td><button class="quote-button buy-quote" data-quote="${index}" aria-label="${optionType} ${q.contract.strike} ask details">${price(q.ask)}</button></td></tr>`,
      );
    }
    if (stock && !inserted) rows.push(marker);
    $("#chain-heading").innerHTML =
      `<div class="chain-identity"><span class="ticker-avatar" aria-hidden="true">${esc(chain.symbol.slice(0, 2))}</span><div><h2>${esc(chain.symbol)} <span>${quotes.length} ${optionType === "call" ? "calls" : "puts"}</span></h2><p class="small muted">${chain.is_sample ? "Synthetic sample" : "Alpaca indicative"}</p></div><div class="underlying-price">Stock price <strong>${stock ? price(stock.price) : "Unavailable"}</strong></div></div>${stock ? `<p class="stock-timestamp">${stock.source === "synthetic_fixture" ? "Synthetic reference" : "Latest IEX trade"} &middot; ${esc(new Date(stock.as_of).toLocaleString())}${stock.is_stale ? " &middot; Older price" : ""} &middot; ${displayDate(expiry.value)}</p>` : ""}`;
    result.innerHTML = `<div class="chain-table-wrap" tabindex="0" role="region" aria-label="Scrollable options chain"><table class="chain-table"><caption class="sr-only">${optionType} options chain for ${esc(chain.symbol)}</caption><thead><tr><th scope="col" aria-sort="${descending ? "descending" : "ascending"}"><button id="sort-strike" aria-label="Reverse strike sort">Strike ${descending ? "&darr;" : "&uarr;"}</button></th><th scope="col" title="Long option break-even at expiration, using ask premium and no fees">BE</th><th scope="col" title="Signed stock price change to long-option break-even">% to BE</th><th scope="col">OI</th><th scope="col">Volume</th><th scope="col">IV</th><th scope="col">Delta</th><th scope="col">Gamma</th><th scope="col">Bid (Sell)</th><th scope="col">Ask (Buy)</th></tr></thead><tbody>${rows.join("")}</tbody></table></div><div id="contract-detail" hidden></div><details class="feed-details"><summary>Contract metrics & data quality</summary><p>BE is the long-option expiration break-even using the ask price, excluding fees. % to BE is the signed change from the displayed stock price. Bid and ask buttons open contract details; they do not place orders.</p><p>Green ITM = in the money. Red OTM = out of the money. ATM = at the money. Classification uses the displayed stock price and does not represent position profit. IV, Delta and Gamma are provider estimates; &mdash; means unavailable.</p><p>Latest option quote: ${esc(chain.as_of ?? "Not supplied")}</p><p>${chain.quotes.filter((q) => q.is_stale).length} of ${chain.quotes.length} contracts have stale or missing timestamps.</p>${(chain.warnings ?? []).map((w) => `<p>${esc(w)}</p>`).join("")}</details>`;
    $("#sort-strike").addEventListener("click", () => {
      descending = !descending;
      render(chain, stock);
      $("#sort-strike").focus();
    });
    result
      .querySelectorAll<HTMLButtonElement>("[data-quote]")
      .forEach((button) =>
        button.addEventListener("click", () => {
          const q = chain.quotes[Number(button.dataset.quote)];
          const detail = $("#contract-detail");
          detail.hidden = false;
          const ask = q.ask;
          const isAsk = button.classList.contains("buy-quote");
          const askAction = !isAsk
            ? ""
            : ask == null
              ? '<p class="small muted">Ask price unavailable; this contract cannot be prefilled.</p>'
              : '<button id="build-strategy-from-ask" class="primary" type="button">Use ask in strategy workspace</button>';
          detail.innerHTML = `<div class="panel-heading"><h3>${esc(chain.symbol)} ${price(q.contract.strike)} ${esc(q.contract.option_type)} · ${displayDate(q.contract.expiration)}</h3><button id="close-contract" aria-label="Close contract details">Close</button></div><p class="small">${esc(q.contract_symbol ?? "Synthetic contract")} · ${esc(q.contract.exercise_style)} · ${q.contract.multiplier} shares</p><dl class="quote-details"><div><dt>Bid / Ask</dt><dd>${price(q.bid)} / ${price(q.ask)}</dd></div><div><dt>Last trade</dt><dd>${price(q.last)}</dd></div><div><dt>Quote time</dt><dd>${esc(q.quoted_at ?? "Not supplied")}</dd></div><div><dt>Volume observation</dt><dd>${esc(q.volume_as_of ?? "Not supplied")}</dd></div><div><dt>Open interest date</dt><dd>${esc(q.open_interest_date ?? "Not supplied")}</dd></div></dl><p class="small muted">${(q.quality_flags ?? []).map((f) => esc(f.replaceAll("_", " "))).join(" · ") || "No quality flags"}</p>${askAction}`;
          if (isAsk && ask != null) {
            $("#build-strategy-from-ask").addEventListener("click", () =>
              onBuildStrategy({
                symbol: chain.symbol,
                expiration: q.contract.expiration,
                optionType: q.contract.option_type,
                strike: q.contract.strike,
                premium: ask,
                exerciseStyle: q.contract.exercise_style,
                multiplier: q.contract.multiplier,
                underlyingPrice: stock?.price ?? null,
              }),
            );
          }
          $("#close-contract").addEventListener("click", () => {
            detail.hidden = true;
            button.focus();
          });
          detail.scrollIntoView({ block: "nearest" });
          $("#close-contract").focus();
        }),
      );
  }

  async function load(id: number) {
    displayed = null;
    result.innerHTML =
      '<p class="chain-loading" role="status">Loading contracts…</p>';
    try {
      const chain = await api<Chain>(
        `/options/chains/${encodeURIComponent(symbol)}?provider=${provider}&expiration=${expiry.value}`,
      );
      if (id !== generation) return;
      const stock = await api<StockPrice>(
        `/options/underlying/${encodeURIComponent(chain.symbol)}`,
      ).catch(() => null);
      if (id === generation) render(chain, stock);
    } catch (error) {
      if (id === generation) fail(error);
    }
  }

  document
    .querySelectorAll<HTMLButtonElement>("[data-option-type]")
    .forEach((button) =>
      button.addEventListener("click", () => {
        optionType = button.dataset.optionType as "call" | "put";
        document
          .querySelectorAll("[data-option-type]")
          .forEach((item) =>
            item.setAttribute("aria-pressed", String(item === button)),
          );
        if (displayed) render(displayed.chain, displayed.stock);
      }),
    );
  $("#chain-strategy").addEventListener("click", () =>
    $<HTMLButtonElement>('[data-tab="workspace"]').click(),
  );
  input.addEventListener("input", () => {
    generation++;
    controls.hidden = true;
    displayed = null;
    result.innerHTML =
      '<p class="chain-loading">Press Find options to load this symbol.</p>';
  });
  expiry.addEventListener("change", () => {
    void load(++generation);
  });
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    const id = ++generation;
    symbol = input.value.trim().toUpperCase();
    input.value = symbol;
    provider = symbol === "DEMO" ? "fixture" : "alpaca";
    controls.hidden = true;
    displayed = null;
    result.innerHTML =
      '<p class="chain-loading" role="status">Finding available expirations…</p>';
    try {
      if (!/^[A-Z0-9.^-]{1,16}$/.test(symbol))
        throw new Error("Enter a valid stock or ETF symbol, such as AAPL.");
      const dates = await api<string[]>(
        `/options/expirations/${encodeURIComponent(symbol)}?provider=${provider}`,
      );
      if (id !== generation) return;
      if (!dates.length)
        throw new Error("No supported options found for this symbol.");
      expiry.innerHTML = dates
        .map(
          (date) =>
            `<option value="${esc(date)}">${displayDate(date)}</option>`,
        )
        .join("");
      $("#chain-heading").textContent =
        `${symbol} · ${dates.length} expirations`;
      controls.hidden = false;
      await load(id);
    } catch (error) {
      if (id === generation) fail(error);
    }
  });
  $("#try-demo").addEventListener("click", () => {
    input.value = "DEMO";
    form.requestSubmit();
  });
}
