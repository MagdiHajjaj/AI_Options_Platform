import { api, type Pricing, type IV } from "../api";
import { escapeHtml as esc, money } from "../chart";
import { $, formNumber } from "../ui";

export function initPricing() {
  let pricingGeneration = 0;
  $("#pricing-form").addEventListener("input", () => {
    pricingGeneration++;
    $("#pricing-result").innerHTML =
      '<p class="empty">Inputs changed. Recalculate to update results.</p>';
    $("#iv-result").innerHTML = "";
  });
  async function runPricing(solveIV: boolean) {
    if (!$<HTMLFormElement>("#pricing-form").reportValidity()) return;
    const id = ++pricingGeneration,
      data = new FormData($<HTMLFormElement>("#pricing-form"));
    const valuation = new Date(String(data.get("valuation")));
    const days = formNumber(data, "days");
    const expiry = new Date(valuation.getTime() + days * 86400000)
      .toISOString()
      .slice(0, 10);
    const body = {
      contract: {
        underlying: "DEMO",
        expiration: expiry,
        strike: formNumber(data, "strike"),
        option_type: data.get("type"),
        exercise_style: data.get("style"),
        currency: "USD",
        multiplier: formNumber(data, "multiplier"),
      },
      spot: formNumber(data, "spot"),
      valuation_at: valuation.toISOString(),
      time_to_expiry_years: days / 365,
      risk_free_rate: formNumber(data, "rate") / 100,
      dividend_yield: formNumber(data, "dividend") / 100,
      tree_steps: formNumber(data, "steps"),
    };
    const target = solveIV ? $("#iv-result") : $("#pricing-result");
    target.innerHTML = '<p role="status">Calculating…</p>';
    try {
      if (solveIV) {
        const result = await api<IV>("/options/implied-volatility", {
          ...body,
          market_price: formNumber(data, "market_price"),
        });
        if (id !== pricingGeneration) return;
        target.innerHTML = `<div class="iv-card"><span>Implied volatility</span><strong>${(result.implied_volatility * 100).toFixed(4)}%</strong><p class="small">Repricing error: ${result.absolute_error.toExponential(2)}</p></div>`;
      } else {
        const result = await api<Pricing>("/options/price", {
          ...body,
          volatility: formNumber(data, "volatility") / 100,
        });
        if (id !== pricingGeneration) return;
        target.innerHTML = `<p class="eyebrow">${esc(result.model.replaceAll("_", " "))}</p><div class="price-value">${money(result.price)}</div><p class="muted">Per underlying unit · ${money(result.price * body.contract.multiplier)} per contract</p><p class="small muted">Expiry date (UTC): ${expiry}</p>
        ${
          result.greeks
            ? `<div class="greeks-grid">${Object.entries(result.greeks)
                .map(
                  ([name, value]) =>
                    `<div><span>${esc(name)}</span><strong>${Number(value).toFixed(5)}</strong></div>`,
                )
                .join(
                  "",
                )}</div><p class="small muted">Delta / gamma per unit spot · Theta per day · Vega / rho per percentage point</p>`
            : "<p>Greeks unavailable at this boundary.</p>"
        }
        ${(result.warnings ?? []).map((w) => `<p class="small muted">${esc(w)}</p>`).join("")}`;
      }
    } catch (error) {
      if (id === pricingGeneration)
        target.innerHTML = `<p class="error" role="alert">${esc(error instanceof Error ? error.message : error)}</p>`;
    }
  }
  $("#pricing-form").addEventListener("submit", (e) => {
    e.preventDefault();
    void runPricing(false);
  });
  $("#solve-iv").addEventListener("click", () => void runPricing(true));
}
