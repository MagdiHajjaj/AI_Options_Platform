import { api, type Chain, type StockPrice } from "../api";
import { escapeHtml as esc, money } from "../chart";
import { $ } from "../ui";
import { initSymbolSearch } from "./symbol-search";

type Quote = Chain["quotes"][number];
const displayDate = (value: string) =>
  new Date(`${value}T12:00:00Z`).toLocaleDateString("en-US", {
    month: "short",
    day: "numeric",
    year: "numeric",
    timeZone: "UTC",
  });
const price = (value: number | null | undefined) =>
  value == null ? "—" : money(value);

export function initMarket() {
  let generation = 0;
  let symbol = "";
  let provider = "alpaca";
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
    const strikes = new Map<number, { call?: Quote; put?: Quote }>();
    for (const quote of chain.quotes) {
      const pair = strikes.get(quote.contract.strike) ?? {};
      pair[quote.contract.option_type] = quote;
      strikes.set(quote.contract.strike, pair);
    }
    const cell = (quote: Quote | undefined, side: string, strike: number) => {
      if (!quote)
        return '<td>—</td><td>—</td><td class="secondary-column">—</td><td class="secondary-column">—</td>';
      const index = chain.quotes.indexOf(quote);
      return `<td><button class="quote-button" data-quote="${index}" aria-label="${side} ${strike} details">${price(quote.bid)}</button>${badge(quote)}</td><td>${price(quote.ask)}</td><td class="secondary-column">${quote.volume?.toLocaleString() ?? "—"}</td><td class="secondary-column">${quote.open_interest?.toLocaleString() ?? "—"}</td>`;
    };
    $("#chain-heading").innerHTML =
      `<h2>${esc(chain.symbol)} <span>${chain.quotes.length} contracts</span></h2><p class="small muted">${chain.is_sample ? "Synthetic sample" : "Alpaca indicative"} · ${displayDate(expiry.value)}</p><div class="underlying-price">Stock price <strong>${stock ? price(stock.price) : "Unavailable"}</strong></div>${stock ? `<p class="small muted">${stock.source === "synthetic_fixture" ? "Synthetic reference" : "Latest IEX trade"} &middot; ${esc(new Date(stock.as_of).toLocaleString())}${stock.is_stale ? " &middot; Older price" : ""}</p>` : ""}`;
    result.innerHTML = `<div class="chain-table-wrap"><table class="chain-table"><caption class="sr-only">Options chain for ${esc(chain.symbol)}</caption><thead><tr class="side-head"><th colspan="4" scope="colgroup">Calls</th><th class="strike-column" rowspan="2" scope="col">Strike</th><th colspan="4" scope="colgroup">Puts</th></tr><tr><th scope="col">Bid</th><th scope="col">Ask</th><th scope="col" class="secondary-column">Volume</th><th scope="col" class="secondary-column">Open int.</th><th scope="col">Bid</th><th scope="col">Ask</th><th scope="col" class="secondary-column">Volume</th><th scope="col" class="secondary-column">Open int.</th></tr></thead><tbody>${[
      ...strikes.entries(),
    ]
      .sort(([a], [b]) => a - b)
      .map(
        ([strike, pair]) =>
          `<tr>${cell(pair.call, "Call", strike)}<th scope="row" class="strike-column">${price(strike)}</th>${cell(pair.put, "Put", strike)}</tr>`,
      )
      .join(
        "",
      )}</tbody></table></div><p class="small muted chain-hint">Green ITM = in the money &middot; Red OTM = out of the money &middot; ATM = at the money. Based on the displayed stock price, not position profit.</p><p class="small muted chain-hint">Select a bid to inspect the contract. “—” means no value was supplied.</p><div id="contract-detail" hidden></div><details class="feed-details"><summary>Quote timing & data quality</summary><p>Latest quote: ${esc(chain.as_of ?? "Not supplied")}</p><p>${chain.quotes.filter((q) => q.is_stale).length} of ${chain.quotes.length} contracts have stale or missing quote timestamps.</p>${(chain.warnings ?? []).map((w) => `<p>${esc(w)}</p>`).join("")}</details>`;
    result
      .querySelectorAll<HTMLButtonElement>("[data-quote]")
      .forEach((button) =>
        button.addEventListener("click", () => {
          const q = chain.quotes[Number(button.dataset.quote)];
          const detail = $("#contract-detail");
          detail.hidden = false;
          detail.innerHTML = `<div class="panel-heading"><h3>${esc(chain.symbol)} ${price(q.contract.strike)} ${esc(q.contract.option_type)} · ${displayDate(q.contract.expiration)}</h3><button id="close-contract" aria-label="Close contract details">Close</button></div><p class="small">${esc(q.contract_symbol ?? "Synthetic contract")} · ${esc(q.contract.exercise_style)} · ${q.contract.multiplier} shares</p><dl class="quote-details"><div><dt>Bid / Ask</dt><dd>${price(q.bid)} / ${price(q.ask)}</dd></div><div><dt>Last trade</dt><dd>${price(q.last)}</dd></div><div><dt>Quote time</dt><dd>${esc(q.quoted_at ?? "Not supplied")}</dd></div><div><dt>Volume observation</dt><dd>${esc(q.volume_as_of ?? "Not supplied")}</dd></div><div><dt>Open interest date</dt><dd>${esc(q.open_interest_date ?? "Not supplied")}</dd></div></dl><p class="small muted">${(q.quality_flags ?? []).map((f) => esc(f.replaceAll("_", " "))).join(" · ") || "No quality flags"}</p>`;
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

  input.addEventListener("input", () => {
    generation++;
    controls.hidden = true;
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
