import { api, type Chain } from "../api";
import { escapeHtml as esc, money } from "../chart";
import { $ } from "../ui";

export function initMarket() {
  let marketGeneration = 0;
  $("#market-form").addEventListener("input", () => {
    marketGeneration++;
    $("#market-result").innerHTML =
      '<p class="empty">Inputs changed. Load the chain to refresh results.</p>';
  });
  $<HTMLSelectElement>("#market-form select[name=provider]").addEventListener(
    "change",
    (e) => {
      $<HTMLInputElement>("#market-form input[name=symbol]").value =
        (e.target as HTMLSelectElement).value === "alpaca" ? "AAPL" : "DEMO";
      $<HTMLInputElement>("#market-form input[name=expiration]").value = "";
    },
  );
  $("#market-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const id = ++marketGeneration;
    const data = new FormData($<HTMLFormElement>("#market-form"));
    $("#market-result").innerHTML = '<p role="status">Loading quotes…</p>';
    try {
      const chain = await api<Chain>(
        `/options/chains/${encodeURIComponent(String(data.get("symbol")))}?provider=${data.get("provider")}${data.get("expiration") ? `&expiration=${data.get("expiration")}` : ""}`,
      );
      if (id !== marketGeneration) return;
      $("#market-result").innerHTML =
        `<div class="data-banner"><strong>${chain.feed === "indicative" ? "ALPACA INDICATIVE · NOT LIVE OPRA" : "SYNTHETIC SAMPLE"}</strong><span>${esc(chain.symbol)} · ${esc(chain.source)} · ${chain.quotes.length} quotes</span></div><p class="small muted">Latest quote: ${esc(chain.as_of ?? "Not supplied")} · Evaluated: ${esc(chain.evaluated_at)}</p>
        ${chain.expiration_from ? `<p class="small muted">Expiration scope: ${esc(chain.expiration_from)} to ${esc(chain.expiration_to)} · Retrieved: ${esc(chain.retrieved_at)}</p>` : ""}
      ${(chain.warnings ?? []).map((w) => `<p class="small muted">${esc(w)}</p>`).join("")}
      <div class="table-wrap"><table><caption>Options chain</caption><thead><tr><th>Expiry</th><th>Type</th><th>Strike</th><th>Bid</th><th>Ask</th><th>Volume / bar time</th><th>Open interest / date</th><th>Quote time</th><th>Quality</th></tr></thead><tbody>${chain.quotes.map((q) => `<tr><td>${esc(q.contract.expiration)}</td><td>${esc(q.contract.option_type)}</td><td>${money(q.contract.strike)}</td><td>${q.bid == null ? "—" : money(q.bid)}</td><td>${q.ask == null ? "—" : money(q.ask)}</td><td>${q.volume ?? "—"}<br><span class="small muted">${esc(q.volume_as_of ?? "")}</span></td><td>${q.open_interest ?? "—"}<br><span class="small muted">${esc(q.open_interest_date ?? "")}</span></td><td class="small">${esc(q.quoted_at ?? "Not supplied")}</td><td class="small">${(q.quality_flags ?? []).length ? (q.quality_flags ?? []).map((f) => `<span class="flag">${esc(f.replaceAll("_", " "))}</span>`).join(" ") : "No flags"}</td></tr>`).join("")}</tbody></table></div>`;
    } catch (error) {
      if (id === marketGeneration)
        $("#market-result").innerHTML =
          `<p class="error" role="alert">${esc(error instanceof Error ? error.message : error)}</p>`;
    }
  });
}
