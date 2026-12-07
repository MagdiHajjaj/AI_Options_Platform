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
  let all = [...expiry, ...scenario];
  const width = Math.max(280, Math.min(820, availableWidth)),
    height = 330,
    left = 78,
    right = 25,
    top = 25,
    bottom = 48;
  const maxX = Math.max(...all.map((p) => p.stock_price), spot * 1.2, 1);
  // Expiration payoff is linear beyond the highest strike. Extend the tail
  // so testing a price above the original grid still shows a complete curve.
  if (expiry.length >= 2 && expiry[expiry.length - 1].stock_price < maxX) {
    const a = expiry[expiry.length - 2],
      b = expiry[expiry.length - 1];
    const slope = (b.pnl - a.pnl) / (b.stock_price - a.stock_price);
    expiry = [
      ...expiry,
      { stock_price: maxX, pnl: b.pnl + slope * (maxX - b.stock_price) },
    ];
    all = [...expiry, ...scenario];
  }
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
  return `<svg viewBox="0 0 ${width} ${height}" tabindex="0" role="img" aria-label="Expiration payoff in green${scenario.length ? " and estimated before-expiration profit in blue" : ""}. Use left and right arrows to explore stock prices." data-expiry="${escapeHtml(JSON.stringify(expiry))}" data-scenario="${escapeHtml(JSON.stringify(scenario))}" data-max-x="${maxX}" data-min-y="${minY}" data-max-y="${maxY}" data-spot="${spot}">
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
    <path class="expiry-path" d="${path(expiry)}"/>${scenario.length ? `<path class="scenario-path" d="${path(scenario)}"/>` : ""}
    <text x="${Math.min(x(spot) + 8, width - 150)}" y="${top + 12}">Test price $${spot.toFixed(2)}</text>
    <g class="chart-hover-marker" visibility="hidden" pointer-events="none"><line y1="${top}" y2="${height - bottom}"/><circle r="5"/></g>
  </svg><div class="chart-tooltip" role="tooltip" hidden></div>`;
}

// Interpolate the displayed curves only; hovering does not change model inputs.
function interpolate(points: Point[], spot: number): number | null {
  if (
    !points.length ||
    spot < points[0].stock_price ||
    spot > points[points.length - 1].stock_price
  )
    return null;
  for (let i = 1; i < points.length; i++) {
    const a = points[i - 1],
      b = points[i];
    if (spot <= b.stock_price) {
      const fraction =
        b.stock_price === a.stock_price
          ? 0
          : (spot - a.stock_price) / (b.stock_price - a.stock_price);
      return a.pnl + fraction * (b.pnl - a.pnl);
    }
  }
  return points[points.length - 1].pnl;
}

export function initChartHover(container: HTMLElement) {
  function hide() {
    container
      .querySelector(".chart-hover-marker")
      ?.setAttribute("visibility", "hidden");
    const tooltip = container.querySelector<HTMLElement>(".chart-tooltip");
    if (tooltip) tooltip.hidden = true;
  }
  function show(svg: SVGSVGElement, stockPrice: number) {
    if (container.classList.contains("outdated")) {
      hide();
      return;
    }
    const expiry: Point[] = JSON.parse(svg.dataset.expiry!);
    const scenario: Point[] = JSON.parse(svg.dataset.scenario!);
    const maxX = Number(svg.dataset.maxX);
    const spot = Math.max(0, Math.min(maxX, stockPrice));
    svg.dataset.hoverSpot = String(spot);
    const expirationPnl = interpolate(expiry, spot);
    const scenarioPnl = interpolate(scenario, spot);
    const value = scenarioPnl ?? expirationPnl;
    const tooltip = container.querySelector<HTMLElement>(".chart-tooltip")!;
    const outcome = (amount: number | null) =>
      amount === null
        ? "Outside plotted range"
        : `${money(Math.abs(amount))} ${Math.abs(amount) < 0.005 ? "break-even" : amount > 0 ? "profit" : "loss"}`;
    tooltip.innerHTML = `<strong>Stock price ${money(spot)}</strong><span>At expiration: ${outcome(expirationPnl)}</span>${scenario.length ? `<span>Before expiration: ≈ ${outcome(scenarioPnl)}</span>` : ""}`;
    tooltip.hidden = false;
    const width = svg.viewBox.baseVal.width,
      height = svg.viewBox.baseVal.height;
    const x = 78 + (spot / maxX) * (width - 78 - 25);
    const minY = Number(svg.dataset.minY),
      maxY = Number(svg.dataset.maxY);
    const y = 25 + ((maxY - (value ?? 0)) / (maxY - minY)) * (height - 25 - 48);
    const marker = svg.querySelector(".chart-hover-marker")!;
    marker.setAttribute("visibility", "visible");
    const line = marker.querySelector("line")!;
    line.setAttribute("x1", String(x));
    line.setAttribute("x2", String(x));
    const circle = marker.querySelector("circle")!;
    circle.setAttribute("cx", String(x));
    circle.setAttribute("cy", String(y));
    circle.setAttribute("visibility", value === null ? "hidden" : "visible");
    const screenPoint = new DOMPoint(x, y).matrixTransform(svg.getScreenCTM()!);
    const bounds = container.getBoundingClientRect();
    tooltip.style.left = `${Math.max(0, Math.min(bounds.width - tooltip.offsetWidth, screenPoint.x - bounds.left + 12))}px`;
    tooltip.style.top = `${Math.max(0, Math.min(bounds.height - tooltip.offsetHeight, screenPoint.y - bounds.top - tooltip.offsetHeight - 16))}px`;
  }
  function point(event: PointerEvent) {
    const svg = container.querySelector<SVGSVGElement>("svg");
    if (!svg) return;
    const matrix = svg.getScreenCTM();
    if (!matrix) return;
    const local = new DOMPoint(event.clientX, event.clientY).matrixTransform(
      matrix.inverse(),
    );
    show(
      svg,
      ((local.x - 78) / (svg.viewBox.baseVal.width - 78 - 25)) *
        Number(svg.dataset.maxX),
    );
  }
  container.addEventListener("pointermove", point);
  container.addEventListener("pointerdown", point);
  container.addEventListener("pointerleave", hide);
  container.addEventListener("focusin", () => {
    const svg = container.querySelector<SVGSVGElement>("svg");
    if (svg) show(svg, Number(svg.dataset.spot));
  });
  container.addEventListener("focusout", hide);
  container.addEventListener("keydown", (event) => {
    const svg = container.querySelector<SVGSVGElement>("svg");
    if (!svg) return;
    if (event.key === "Escape") {
      hide();
      return;
    }
    if (!["ArrowLeft", "ArrowRight", "Home", "End"].includes(event.key)) return;
    event.preventDefault();
    const max = Number(svg.dataset.maxX);
    const spot = Number(svg.dataset.hoverSpot ?? svg.dataset.spot);
    show(
      svg,
      event.key === "Home"
        ? 0
        : event.key === "End"
          ? max
          : spot + ((event.key === "ArrowLeft" ? -1 : 1) * max) / 100,
    );
  });
}
