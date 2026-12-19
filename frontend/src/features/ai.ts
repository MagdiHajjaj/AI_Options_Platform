import { api, type Strategy } from "../api";
import { escapeHtml as esc, money } from "../chart";
import { $ } from "../ui";

import {
  comparisonMarkup,
  priorities,
  type Intent,
  type Comparison,
} from "./comparison";
type Profile = Comparison["candidates"][number]["dna"];
type DNAInput = {
  strategy: Strategy;
  spot: number;
  days: number;
  volatility: number;
  risk_free_rate: number;
  dividend_yield: number;
  portfolio_value?: number | null;
};
type Candidate = {
  strategy: Strategy;
  analysis: {
    max_loss: number | null;
    max_profit: number | null;
    unlimited_profit: boolean;
    capital_required: number;
    break_even_points: number[];
  };
  dna: Profile;
};
type Result =
  | Comparison
  | {
      research_id?: number;
      intent: Intent;
      spot: number;
      spot_source: string;
      expiration: string;
      days: number;
      source: string;
      is_sample: boolean;
      as_of: string | null;
      warnings: string[];
      candidates: Candidate[];
    };
type Research = { id: number; created_at: number; result: Result };
type User = { id: number; email: string };
let user: User | null = null;
let epoch = 0;
const title = (s: string) =>
  s.replaceAll("_", " ").replace(/^./, (c) => c.toUpperCase());
const err = (e: unknown) =>
  e instanceof Error ? e.message : "Request failed.";
const outlooks = [
  "unspecified",
  "moderately_bullish",
  "bullish",
  "moderately_bearish",
  "bearish",
  "neutral",
  "volatile",
];

export const aiMarkup = `
<section id="ai-research" class="tab-panel" hidden>
  <div class="page-heading"><div><p class="eyebrow">AI RESEARCH</p><h1>Natural language strategy builder</h1><p class="subtitle">Describe your market outlook. Confirm the inputs. Compare modeled positions.</p></div></div>
  <div class="panel" id="ai-guest"><h2>Research with your account</h2><p>Sign in or create an account to build and save your research.</p><button data-open-account type="button" class="primary">Sign in / create account</button></div>
  <div id="ai-content" hidden>
    <div class="ai-layout"><section class="panel"><h2>Describe your research</h2><form id="ai-prompt-form"><label>Market expectations<textarea name="prompt" maxlength="2000" rows="5" required placeholder="I have $5,000 available, expect Apple to increase moderately within 45 days, and want to limit my loss to $300."></textarea></label><p class="small muted">The prompt is sent to OpenAI for extraction. AI explanations send the risk profile. Do not include personal or account information.</p><button class="primary" type="submit">Extract parameters with AI</button></form><button id="ai-demo" type="button">Try sample parameters</button></section>
    <section class="panel"><h2>Confirm research parameters</h2><form id="ai-build-form" class="form-grid">
    <label>Ticker (DEMO for synthetic)<input name="symbol" maxlength="16" pattern="[A-Za-z0-9.\\^\\-]+" required placeholder="AAPL"></label>
    <label>Starting stock price (USD, optional)<input name="current_price" type="number" min="0.000001" max="1000000000" step="any" placeholder="Use provider price"></label>
    <label>Market data<select name="quote_mode"><option value="auto">Automatic</option><option value="fresh">Fresh quotes only</option><option value="snapshot">Latest snapshot</option></select></label>
    <p class="small muted">Automatic uses fresh quotes while the US market is open and a historical snapshot up to four days old when closed. Leave the starting price blank to use the stock quote.</p>
    <label>Market outlook<select name="outlook">${outlooks.map((o) => `<option value="${o}">${title(o)}</option>`).join("")}</select></label>
    <label>Time horizon (days)<input name="horizon_days" type="number" min="1" max="365" step="1" required></label>
    <label>Expiration timing<select name="horizon_mode"><option value="around">Around the horizon</option><option value="within">Within the horizon</option></select></label>
    <label>Available capital (USD, optional)<input name="available_capital" type="number" min="0.01" max="1000000000000" step="any"></label>
    <label>Maximum loss (USD)<input name="max_loss" type="number" min="0.01" max="1000000000" step="any" required></label>
    <label>Assumed volatility (%)<input name="volatility" type="number" min="0.01" max="500" step="any" value="25" required></label>
    <label>Expected move (%, optional)<input name="expected_move_pct" type="number" min="-100" max="10000" step="any" placeholder="Automatic"></label>
    <label>Target price (USD, optional)<input name="target_price" type="number" min="0" max="1000000000" step="any" placeholder="Use expected move"></label>
    <p id="scenario-preview" class="small muted" aria-live="polite"></p>
    <label>Ranking priority<select name="priority">${Object.entries(priorities)
      .map(([k, v]) => `<option value="${k}">${v}</option>`)
      .join("")}</select></label>
    <label>Risk preference<select name="risk_preference"><option value="balanced">Balanced</option><option value="conservative">Conservative</option><option value="aggressive">Aggressive</option></select></label>
    <label>Entry fee per contract (USD)<input name="fee" type="number" min="0" max="100" step="any" value="0" required></label>
    <label>Portfolio value (USD, optional)<input name="portfolio" type="number" min="0.01" max="1000000000000" step="any"></label>
    <label>Objective notes<input name="objective" maxlength="300" value="Compare eligible strategies"></label>
    <p class="small muted">Priority and preference control the ranking. All positions have defined risk. Available capital limits cost. Portfolio value only estimates concentration.</p><button type="submit" class="primary">Build & compare strategies</button></form></section></div>
    <p id="ai-status" role="status" class="small muted"></p><div id="ai-results" aria-live="polite"></div>
  </div>
</section>
<section id="account" class="tab-panel" hidden>
  <div class="page-heading"><div><p class="eyebrow">YOUR WORKSPACE</p><h1>Account & saved research</h1><p class="subtitle">Keep your strategy comparisons between sessions.</p></div></div>
  <section class="panel" id="account-guest"><h2>Sign in or create an account</h2><form id="account-form" class="form-grid"><label>Email<input name="email" type="email" maxlength="254" autocomplete="email" required></label><label>Password<input name="password" type="password" minlength="12" maxlength="128" autocomplete="current-password" required></label><button type="submit" class="primary" value="login">Sign in</button><button type="submit" value="register">Create account</button></form><p class="small muted">Use a unique password with at least 12 characters. This local MVP has no password recovery.</p></section>
  <p id="account-status" role="status"></p><div id="account-content" hidden><section class="panel"><div class="panel-heading"><div><h2>Signed in</h2><p id="account-email"></p></div><button id="account-logout" type="button">Sign out</button></div></section><section class="panel"><div class="panel-heading"><h2>Saved research</h2><button id="research-refresh" type="button">Refresh</button></div><div id="research-history"></div></section></div>
</section>`;

export function profileMarkup(p: Profile): string {
  return `<div class="dna-grid">${Object.entries(p.traits)
    .map(
      ([k, v]) =>
        `<div class="dna-trait"><strong>${esc(k)}</strong><p>${esc(v)}</p></div>`,
    )
    .join("")}</div>${
    p.greeks
      ? `<details><summary>Model Greeks & assumptions</summary><p>${Object.entries(
          p.greeks,
        )
          .map(([k, v]) => `${esc(title(k))}: ${v.toFixed(3)}`)
          .join(
            " · ",
          )}</p><p>Spot ${money(p.assumptions.spot)} · ${p.assumptions.days.toFixed(0)} days · IV ${(p.assumptions.volatility * 100).toFixed(1)}% · rate ${(p.assumptions.risk_free_rate * 100).toFixed(1)}% · dividend ${(p.assumptions.dividend_yield * 100).toFixed(1)}%</p></details>`
      : ""
  }<p class="small muted">${esc(p.notes)}</p>`;
}
function value(name: string): HTMLInputElement {
  return $<HTMLInputElement>(`#ai-build-form [name="${name}"]`);
}
function optional(name: string) {
  return value(name).value === "" ? null : Number(value(name).value);
}
function preview() {
  const outlook = value("outlook").value;
  const factors: Record<string, number> = {
    moderately_bullish: 0.5,
    bullish: 1,
    moderately_bearish: -0.5,
    bearish: -1,
    neutral: 0,
    volatile: 1.5,
  };
  const days = optional("horizon_days"),
    vol = optional("volatility"),
    spot = optional("current_price");
  const target = optional("target_price"),
    move = optional("expected_move_pct");
  const automatic =
    days && vol && outlook in factors
      ? factors[outlook] * vol * Math.sqrt(days / 365)
      : null;
  const pct = move ?? automatic;
  const label = outlook === "volatile" ? "±" : "";
  const description =
    target != null
      ? `Target ${money(target)}${label ? " with an equal move in the other direction" : ""}.`
      : pct != null
        ? `${move == null ? "Automatic scenario from outlook, volatility and horizon" : "Your scenario"} · ${label}${(label ? Math.abs(pct) : pct).toFixed(2)}%${spot ? " · " + (label ? [spot * (1 - Math.abs(pct) / 100), spot * (1 + Math.abs(pct) / 100)] : [spot * (1 + pct / 100)]).map(money).join(" / ") : ""}.`
        : "Choose an outlook and horizon to preview the automatic move.";
  $("#scenario-preview").textContent =
    description +
    " Enter a signed percentage or a target to override. Each expiration uses the same target.";
}
function setIntent(i: Intent) {
  for (const k of [
    "symbol",
    "current_price",
    "outlook",
    "horizon_days",
    "max_loss",
    "objective",
    "priority",
    "horizon_mode",
    "available_capital",
    "expected_move_pct",
    "target_price",
  ] as const)
    value(k).value = String(i[k] ?? "");
  value("risk_preference").value = ["defined_risk", "unspecified"].includes(
    i.risk_preference,
  )
    ? "balanced"
    : i.risk_preference;
  preview();
}
function readIntent(): Intent {
  return {
    symbol: value("symbol").value.trim().toUpperCase() || null,
    current_price: optional("current_price"),
    outlook: value("outlook").value as Intent["outlook"],
    horizon_days: optional("horizon_days"),
    max_loss: optional("max_loss"),
    objective: value("objective").value,
    risk_preference: value("risk_preference")
      .value as Intent["risk_preference"],
    priority: value("priority").value as Intent["priority"],
    horizon_mode: value("horizon_mode").value as Intent["horizon_mode"],
    available_capital: optional("available_capital"),
    expected_move_pct: optional("expected_move_pct"),
    target_price: optional("target_price"),
  };
}
function renderResult(r: Result) {
  $("#ai-results").innerHTML =
    "scoring_version" in r
      ? comparisonMarkup(r, profileMarkup)
      : `<section class="panel"><h2>${esc(r.intent.symbol ?? "")} · Strategy comparison</h2><p>${esc(r.is_sample ? "Synthetic DEMO — frozen sample, not live prices" : r.source)} · ${esc(r.expiration)} (${r.days} days) · ${money(r.spot)} (${esc(r.spot_source)}) · loss cap ${money(r.intent.max_loss)}</p><p class="small muted">${esc(r.as_of ?? "Quote time unavailable")}</p>${r.warnings.map((w) => `<p class="small muted">${esc(w)}</p>`).join("")}${r.candidates.length ? `<div class="table-wrap"><table><thead><tr><th>Strategy</th><th>Max loss</th><th>Max profit</th><th>Capital</th><th>Break-even</th></tr></thead><tbody>${r.candidates.map((c) => `<tr><td>${esc(title(c.strategy.kind))}</td><td>${money(c.analysis.max_loss)}</td><td>${c.analysis.unlimited_profit ? "Unlimited" : money(c.analysis.max_profit)}</td><td>${money(c.analysis.capital_required)}</td><td>${c.analysis.break_even_points.map(money).join(" / ") || "None"}</td></tr>`).join("")}</tbody></table></div>` : '<p class="empty">No eligible candidates in this limited search. Review the horizon, risk budget and quote availability.</p>'}</section>${r.candidates.map((c, i) => `<section class="panel ai-candidate"><div class="panel-heading"><h2>${esc(title(c.strategy.kind))}</h2><button type="button" data-explain="${i}">AI explanation</button></div><p>${c.strategy.legs.map((l) => `${esc(title(l.side))} ${esc(l.contract.option_type)} ${money(l.contract.strike)} · premium ${money(l.premium)}`).join(" / ")}</p><h3>Strategy DNA</h3>${profileMarkup(c.dna)}<p id="ai-summary-${i}" class="ai-summary" aria-live="polite"></p></section>`).join("")}`;
  document.querySelectorAll<HTMLButtonElement>("[data-explain]").forEach(
    (b) =>
      (b.onclick = async () => {
        const i = Number(b.dataset.explain);
        const c = r.candidates[i];
        const output = $(`#ai-summary-${i}`);
        b.disabled = true;
        output.textContent = "Generating explanation…";
        try {
          const res = await api<{ summary: string }>(
            r.research_id
              ? `/research/${r.research_id}/explain/${i}`
              : "/ai/explain",
            r.research_id ? {} : { strategy: c.strategy, ...c.dna.assumptions },
          );
          output.textContent =
            "AI explanation (model-generated; verify against DNA): " +
            res.summary;
        } catch (e) {
          output.textContent = err(e);
        } finally {
          b.disabled = false;
        }
      }),
  );
}
async function refreshHistory() {
  const n = epoch;
  if (!user) return;
  try {
    const rows = await api<Research[]>("/research");
    if (n !== epoch) return;
    $("#research-history").innerHTML = rows.length
      ? rows
          .map(
            (r, i) =>
              `<div class="research-row"><div><strong>${esc(r.result.intent.symbol ?? "")} · ${esc(title(r.result.intent.outlook))}</strong><p class="small muted">${new Date(r.created_at * 1000).toLocaleString()} · ${r.result.candidates.length} candidates</p></div><button data-view-history="${i}">View</button><button data-delete-history="${i}">Delete</button></div>`,
          )
          .join("")
      : '<p class="empty">No saved research yet.</p>';
    document.querySelectorAll<HTMLButtonElement>("[data-view-history]").forEach(
      (b) =>
        (b.onclick = () => {
          const row = rows[Number(b.dataset.viewHistory)];
          if ("scoring_version" in row.result) {
            setIntent(row.result.intent);
            value("fee").value = String(row.result.fee_per_contract);
            value("quote_mode").value =
              row.result.requested_quote_mode ??
              row.result.quote_mode ??
              "fresh";
            value("volatility").value = String(
              row.result.assumed_volatility * 100,
            );
            value("portfolio").value = String(row.result.portfolio_value ?? "");
            preview();
          }
          $("#ai-status").textContent =
            "Viewing saved research from " +
            new Date(row.created_at * 1000).toLocaleString() +
            ".";
          renderResult({ ...row.result, research_id: row.id });
          $<HTMLButtonElement>('[data-tab="ai-research"]').click();
        }),
    );
    document
      .querySelectorAll<HTMLButtonElement>("[data-delete-history]")
      .forEach(
        (b) =>
          (b.onclick = async () => {
            try {
              await api(
                `/research/${rows[Number(b.dataset.deleteHistory)].id}/delete`,
                {},
              );
              await refreshHistory();
            } catch (e) {
              $("#account-status").textContent = err(e);
            }
          }),
      );
  } catch (e) {
    if (n === epoch) $("#research-history").textContent = err(e);
  }
}
function setUser(u: User | null) {
  epoch++;
  user = u;
  $("#account-guest").hidden = !!u;
  $("#account-content").hidden = !u;
  $("#ai-guest").hidden = !!u;
  $("#ai-content").hidden = !u;
  $("#account-email").textContent = u?.email ?? "";
  $("#account-nav").textContent = u ? "Account" : "Sign in";
  $("#ai-results").innerHTML = "";
  $("#ai-status").textContent = "";
  $("#research-history").innerHTML = "";
  $<HTMLFormElement>("#ai-prompt-form").reset();
  $<HTMLFormElement>("#ai-build-form").reset();
  preview();
  if (u) void refreshHistory();
}
export function initAI() {
  document
    .querySelectorAll<HTMLButtonElement>("[data-open-account]")
    .forEach(
      (b) =>
        (b.onclick = () =>
          $<HTMLButtonElement>('[data-tab="account"]').click()),
    );
  $<HTMLFormElement>("#account-form").onsubmit = async (e) => {
    e.preventDefault();
    const f = e.currentTarget as HTMLFormElement;
    const data = new FormData(f);
    const action = (e as SubmitEvent).submitter as HTMLButtonElement;
    const buttons = f.querySelectorAll("button");
    buttons.forEach((b) => (b.disabled = true));
    $("#account-status").textContent = "";
    try {
      setUser(
        await api<User>(
          `/auth/${action?.value === "register" ? "register" : "login"}`,
          { email: data.get("email"), password: data.get("password") },
        ),
      );
      f.reset();
      $("#account-status").textContent = "Signed in successfully.";
    } catch (e) {
      $("#account-status").textContent = err(e);
    } finally {
      buttons.forEach((b) => (b.disabled = false));
    }
  };
  $("#account-logout").onclick = async () => {
    try {
      await api("/auth/logout", {});
      setUser(null);
      $("#account-status").textContent = "Signed out.";
    } catch (e) {
      $("#account-status").textContent = err(e);
    }
  };
  $("#research-refresh").onclick = () => void refreshHistory();
  $("#ai-build-form").oninput = (e) => {
    const input = e.target as HTMLInputElement;
    if (input.value && input.name === "expected_move_pct")
      value("target_price").value = "";
    if (input.value && input.name === "target_price")
      value("expected_move_pct").value = "";
    preview();
  };
  $("#ai-demo").onclick = () => {
    $<HTMLFormElement>("#ai-build-form").reset();
    setIntent({
      symbol: "DEMO",
      current_price: 100,
      outlook: "moderately_bullish",
      horizon_days: 45,
      max_loss: 300,
      available_capital: 5000,
      priority: "balanced",
      horizon_mode: "within",
      objective: "Compare a moderate increase within 45 days",
      risk_preference: "balanced",
    });
    $("#ai-status").textContent =
      "Sample parameters loaded. To compare three strategy families, try 80 days and a $600 loss limit.";
  };
  $<HTMLFormElement>("#ai-prompt-form").onsubmit = async (e) => {
    e.preventDefault();
    const f = e.currentTarget as HTMLFormElement;
    const b = f.querySelector("button")!;
    const n = epoch;
    b.disabled = true;
    $("#ai-status").textContent = "Extracting parameters…";
    try {
      const i = await api<Intent>("/ai/parse", {
        prompt: new FormData(f).get("prompt"),
      });
      if (n !== epoch) return;
      setIntent(i);
      $("#ai-status").textContent =
        "Review extracted parameters and fill in any missing values before building.";
    } catch (e) {
      if (n === epoch) $("#ai-status").textContent = err(e);
    } finally {
      b.disabled = false;
    }
  };
  $<HTMLFormElement>("#ai-build-form").onsubmit = async (e) => {
    e.preventDefault();
    const f = e.currentTarget as HTMLFormElement;
    const b = f.querySelector("button")!;
    const n = epoch;
    b.disabled = true;
    $("#ai-status").textContent =
      "Retrieving contracts and calculating candidate risk…";
    $("#ai-results").innerHTML = "";
    try {
      const r = await api<Comparison>("/ai/build", {
        intent: readIntent(),
        quote_mode: value("quote_mode").value,
        fee_per_contract: Number(value("fee").value),
        assumed_volatility: Number(value("volatility").value) / 100,
        portfolio_value: value("portfolio").value
          ? Number(value("portfolio").value)
          : null,
      });
      if (n !== epoch) return;
      renderResult(r);
      $("#ai-status").textContent = "Research saved to your account.";
      void refreshHistory();
    } catch (e) {
      if (n === epoch) $("#ai-status").textContent = err(e);
    } finally {
      b.disabled = false;
    }
  };
  const n = epoch;
  void api<User>("/auth/me")
    .then((u) => {
      if (n === epoch) setUser(u);
    })
    .catch(() => {});
}
export async function showWorkspaceDNA(input: DNAInput, target: HTMLElement) {
  const p = await api<Profile>("/strategies/dna", input);
  target.innerHTML = profileMarkup(p);
}
export async function explainWorkspaceDNA(
  input: DNAInput,
  target: HTMLElement,
) {
  const p = await api<{ summary: string }>("/ai/explain", input);
  target.textContent = "AI explanation (verify against model): " + p.summary;
}
