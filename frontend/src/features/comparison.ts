import type { components } from "../generated/api";
import { escapeHtml as esc, money } from "../chart";

export type Comparison = components["schemas"]["Comparison"];
type Candidate = components["schemas"]["Candidate"];
export type Intent = components["schemas"]["Intent"];
export const priorities = {
  balanced: "Balanced",
  lower_loss: "Lower loss",
  scenario_profit: "Higher scenario profit",
  probability: "Higher modeled probability",
};
const title = (key: string) =>
  esc(key.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase()));
const percent = (n: number) => (100 * n).toFixed(1) + "%";
const strategy = (c: Candidate) => title(c.strategy.kind);
const strikes = (c: Candidate) =>
  c.strategy.legs.map((l) => money(l.contract.strike)).join(" / ");
const link = (c: Candidate) =>
  `<a href="#match-${c.rank}">#${c.rank} ${strategy(c)}</a>`;

const easternTime = new Intl.DateTimeFormat("en-US", {
  timeZone: "America/New_York",
  month: "short",
  day: "numeric",
  year: "numeric",
  hour: "numeric",
  minute: "2-digit",
  timeZoneName: "short",
});

function dataLabel(r: Comparison) {
  if (r.is_sample) return "";
  const snapshot = r.quote_mode === "snapshot";
  const automatic = r.requested_quote_mode === "auto";
  const session =
    r.market_open == null
      ? "status unavailable"
      : r.market_open
        ? "market open"
        : "market closed";
  const label = snapshot
    ? "Historical snapshot"
    : r.evaluated
      ? "Fresh quotes at build time"
      : "Fresh quotes only";
  return `<p class="quote-label small" data-mode="${snapshot ? "snapshot" : "fresh"}">
    <strong>${label}</strong>${r.as_of ? " · Latest option quote " + easternTime.format(new Date(r.as_of)) : ""}
    ${automatic ? " · Automatic, " + session + " at build time" : ""}
  </p>`;
}

function summary(r: Comparison) {
  const i = r.intent;
  return `<section class="panel comparison-summary">
 <p class="eyebrow">RESEARCH SUMMARY · ${r.is_sample ? "FROZEN DEMO" : esc(r.source)}</p>
 ${dataLabel(r)}
 <h2>${esc(i.symbol)} · ${title(i.outlook)}</h2>
 <p>${esc(i.objective)}</p>
 <div class="comparison-stats">${[
   ["Starting price", money(r.spot)],
   [
     "Expiration target" + (r.targets.length > 1 ? "s" : ""),
     r.targets.map(money).join(" / "),
   ],
   [
     "Available capital",
     i.available_capital == null ? "Unspecified" : money(i.available_capital),
   ],
   ["Loss limit", money(i.max_loss)],
   ["Timing", title(i.horizon_mode) + " " + i.horizon_days + " days"],
   ["Eligible positions", r.eligible + " of " + r.evaluated],
 ]
   .map(
     ([name, value]) =>
       `<div><small>${name}</small><strong>${value}</strong></div>`,
   )
   .join("")}</div>
 <p>${esc(priorities[i.priority])} priority · ${title(i.risk_preference)} preference · ${percent(r.assumed_volatility)} volatility · ${money(r.fee_per_contract)} fee per contract</p>
 <p class="small muted">Starting price from ${esc(r.spot_source)}${r.spot_as_of ? " at " + easternTime.format(new Date(r.spot_as_of)) : ""} · Expirations searched ${r.searched_expirations.map(esc).join(", ") || "none"}</p>
 <p class="small">Excluded ${r.quotes_excluded} quotes. Positions excluded by first failed check — ${Object.entries(
   r.excluded,
 )
   .map(([k, n]) => title(k) + " " + n)
   .join(" · ")}.</p>
 ${r.warnings.map((w) => `<p class="small muted">${esc(w)}</p>`).join("")}
 </section>`;
}

function winners(r: Comparison) {
  return `<section class="panel"><h2>Best match by strategy family</h2>
 <div class="comparison-families">${r.candidates
   .filter((c) => c.family_winner)
   .map(
     (c) => `
 <article><h3>${link(c)}</h3><p>${esc(c.expiration)} · ${strikes(c)}</p>
 <strong>${money(c.scenario_profit)} scenario profit</strong>
 <p>${money(c.analysis.max_loss)} maximum loss · ${c.score.toFixed(1)}/100 match</p>
 <p class="small muted">${esc(c.rationale)}</p></article>`,
   )
   .join("")}</div></section>`;
}

function leaderboard(r: Comparison) {
  return `<section class="panel"><h2>Top six overall</h2>
 <p class="muted small">One unit per position. Match scores compare eligible positions on a 0–100 scale. PoP is modeled probability of profit.${r.targets.length > 1 ? " Scenario profit uses the lower of the two outcomes." : ""}</p>
 <div class="table-wrap"><table><thead><tr><th>Rank & strategy</th><th>Expiry</th><th>Match</th><th>Scenario P&amp;L</th><th>Max loss</th><th>PoP</th><th>Capital</th><th>Max units</th></tr></thead>
 <tbody>${r.candidates
   .filter((c) => c.rank <= 6)
   .map(
     (
       c,
     ) => `<tr><td>${link(c)}<br><small>${strikes(c)}</small></td><td>${esc(c.expiration)}</td><td>${c.score.toFixed(2)}</td>
 <td>${money(c.scenario_profit)}</td><td>${money(c.analysis.max_loss)}</td><td>${percent(c.probability_of_profit)}</td>
 <td>${money(c.analysis.capital_required)}</td><td>${c.sizing.max_units}</td></tr>`,
   )
   .join("")}</tbody></table></div></section>`;
}

export function comparisonMarkup(
  r: Comparison,
  profile: (p: Candidate["dna"]) => string,
) {
  if (!r.candidates.length)
    return (
      summary(r) +
      `<section class="panel"><h2>No eligible positions</h2>
 <p>${r.excluded.scenario ? "No position within both budgets was profitable at every target." : r.searched_expirations.length ? "Review the quote availability and budget exclusions above." : "No listed date fits this horizon."} Your constraints have been kept unchanged.</p></section>`
    );
  return (
    summary(r) +
    winners(r) +
    leaderboard(r) +
    r.candidates
      .map((c, index) => {
        const a = c.analysis,
          s = c.sizing;
        return `<section class="panel ai-candidate" id="match-${c.rank}">
 <div class="panel-heading"><h2>#${c.rank} ${strategy(c)} · ${c.score.toFixed(2)}/100</h2>
 <button type="button" data-explain="${index}">AI explanation</button></div>
 <p>${esc(c.expiration)} (${c.days} days) · ${c.strategy.legs.map((l) => `${title(l.side)} ${esc(l.contract.option_type)} ${money(l.contract.strike)} at ${money(l.premium)}`).join(" / ")}</p>
 <p>${r.targets.map((target, j) => `${money(c.scenario_pnls[j])} profit at ${money(target)}`).join(" · ")} · ${percent(c.return_on_risk)} scenario return on risk</p>
 <p>Max profit ${money(a.max_profit)} · Max loss ${money(a.max_loss)} · Break-even ${a.break_even_points.map(money).join(" / ") || "None"} · Modeled PoP ${percent(c.probability_of_profit)}</p>
 <p class="small muted">${esc(c.rationale)}</p>
 <h3>Maximum modeled size · ${s.max_units} unit${s.max_units === 1 ? "" : "s"}</h3>
 <p>${money(s.capital_required)} capital · ${money(s.max_loss)} maximum loss · ${money(s.scenario_profit)} scenario profit</p>
 <details><summary>Score breakdown &amp; quotes</summary>
 <p>Each metric contributes its percentile multiplied by its weight. Ties share the midpoint percentile.</p>
 <div class="table-wrap"><table><thead><tr><th>Metric</th><th>Percentile</th><th>Weight</th><th>Points</th></tr></thead><tbody>
 ${Object.entries(r.weights)
   .map(
     ([key, w]) =>
       `<tr><td>${title(key)}</td><td>${c.percentiles[key].toFixed(1)}</td><td>${w}%</td><td>${((w * c.percentiles[key]) / 100).toFixed(2)}</td></tr>`,
   )
   .join("")}
 </tbody></table></div><p>Widest relative bid/ask spread ${percent(c.max_relative_spread)}</p>
 ${c.quotes.map((q) => `<p class="small muted">${esc(q.contract_symbol ?? q.contract.underlying)} · ${money(q.contract.strike)} ${esc(q.contract.option_type)} · Bid ${money(q.bid)} / ask ${money(q.ask)} · ${esc(q.source)} · ${esc(q.quoted_at ?? "Unknown quote time")}</p>`).join("")}</details>
 <details><summary>Strategy DNA</summary>${profile(c.dna)}</details>
 <p id="ai-summary-${index}" class="ai-summary" aria-live="polite"></p></section>`;
      })
      .join("")
  );
}
