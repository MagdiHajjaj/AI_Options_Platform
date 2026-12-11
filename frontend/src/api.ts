import type { components } from "./generated/api";

export type Strategy = components["schemas"]["StrategyRequest"];
export type Simulation = components["schemas"]["SimulationResponse"];
export type Pricing = components["schemas"]["PricingResponse"];
export type IV = components["schemas"]["ImpliedVolatilityResponse"];
export type Chain = components["schemas"]["OptionsChain"];
export type Template = { name: string; request: Strategy };

export async function api<T>(path: string, body?: unknown): Promise<T> {
  const response = await fetch(`/api/v1${path}`, {
    method: body === undefined ? "GET" : "POST",
    headers: { "Content-Type": "application/json" },
    body: body === undefined ? undefined : JSON.stringify(body),
    signal: AbortSignal.timeout(65000),
  });
  const data = await response.json();
  if (!response.ok) {
    const detail = Array.isArray(data.detail)
      ? data.detail
          .map(
            (item: { loc: string[]; msg: string }) =>
              `${item.loc.slice(1).join(".")}: ${item.msg}`,
          )
          .join("; ")
      : data.detail;
    throw new Error(detail || `Request failed (${response.status})`);
  }
  return data as T;
}

export type StockPrice = components["schemas"]["UnderlyingPrice"];
