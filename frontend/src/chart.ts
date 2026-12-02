type Point = { stock_price: number; pnl: number };
export const escapeHtml = (text: unknown) =>
  String(text).replace(
    /[&<>"']/g,
    (c) =>
      ({
        "&": "&amp;",
        "<": "&lt;",
        ">": "&gt;",
        '"': "&quot;",
        "'": "&#39;",
      })[c]!,
  );
export const money = (value: number | null | undefined) =>
  value == null
    ? "Unlimited"
    : new Intl.NumberFormat("en-US", {
        style: "currency",
        currency: "USD",
        maximumFractionDigits: 2,
      }).format(value);

export function chart(
  expiry: Point[],
  scenario: Point[],
  spot: number,
  availableWidth = 820,
): string {
  const all = [...expiry, ...scenario];
  const width = Math.max(280, Math.min(820, availableWidth)),
    height = 330,
    left = 78,
    right = 25,
    top = 25,
    bottom = 48;
  const maxX = Math.max(...all.map((p) => p.stock_price), 1);
  const lowY = Math.min(...all.map((p) => p.pnl), 0),
    highY = Math.max(...all.map((p) => p.pnl), 0);
  const padding = Math.max((highY - lowY) * 0.12, 10);
  const minY = lowY - padding,
    maxY = highY + padding;
  const x = (v: number) => left + (v / maxX) * (width - left - right);
  const y = (v: number) =>
    top + ((maxY - v) / (maxY - minY)) * (height - top - bottom);
  const path = (points: Point[]) =>
    points
      .map(
        (p, i) =>
          `${i ? "L" : "M"}${x(p.stock_price).toFixed(2)},${y(p.pnl).toFixed(2)}`,
      )
      .join(" ");
  const count = width < 500 ? 3 : 5;
  const ticks = Array.from({ length: count }, (_, i) => i / (count - 1));
  return `<svg viewBox="0 0 ${width} ${height}" role="img" aria-label="Expiration payoff in green and scenario value in blue across stock prices">
    <title>Position profit and loss in USD across stock prices</title>
    ${ticks
      .map((t) => {
        const v = minY + t * (maxY - minY);
        return `<line class="gridline" x1="${left}" x2="${width - right}" y1="${y(v)}" y2="${y(v)}"/><text x="${left - 12}" y="${y(v) + 4}" text-anchor="end">${escapeHtml(money(v))}</text>`;
      })
      .join("")}
    ${ticks.map((t) => `<text x="${x(t * maxX)}" y="${height - 20}" text-anchor="middle">$${(t * maxX).toFixed(0)}</text>`).join("")}
    <line class="zeroline" x1="${left}" x2="${width - right}" y1="${y(0)}" y2="${y(0)}"/>
    <line class="spotline" x1="${x(spot)}" x2="${x(spot)}" y1="${top}" y2="${height - bottom}"/>
    <path class="expiry-path" d="${path(expiry)}"/><path class="scenario-path" d="${path(scenario)}"/>
    <text x="${Math.min(x(spot) + 8, width - 120)}" y="${top + 12}">Spot $${spot.toFixed(2)}</text>
  </svg>`;
}
