import { api } from "../api";
import { escapeHtml as esc } from "../chart";

type Match = { symbol: string; name: string };

export function initSymbolSearch(
  input: HTMLInputElement,
  form: HTMLFormElement,
  options: { id?: string; label?: string; onSelect?: () => void } = {},
) {
  const wrapper = document.createElement("div");
  wrapper.className = "symbol-search";
  input.parentNode!.insertBefore(wrapper, input);
  wrapper.append(input);
  const list = document.createElement("div");
  list.id = options.id ?? "symbol-suggestions";
  list.className = "symbol-suggestions";
  list.setAttribute("role", "listbox");
  list.setAttribute("aria-label", "Matching stocks and ETFs");
  list.hidden = true;
  wrapper.append(list);
  const status = document.createElement("span");
  status.className = "symbol-search-status";
  status.setAttribute("role", "status");
  wrapper.append(status);
  input.setAttribute("role", "combobox");
  input.setAttribute("aria-label", options.label ?? "Stock or ETF symbol");
  input.setAttribute("aria-autocomplete", "list");
  input.setAttribute("aria-controls", list.id);
  input.setAttribute("aria-expanded", "false");
  input.maxLength = 80;
  let matches: Match[] = [];
  let active = -1;
  let version = 0;
  let timer: ReturnType<typeof setTimeout>;

  function close() {
    version++;
    clearTimeout(timer);
    list.hidden = true;
    active = -1;
    input.setAttribute("aria-expanded", "false");
    input.removeAttribute("aria-activedescendant");
    status.textContent = "";
  }
  function choose(index: number) {
    input.value = matches[index].symbol;
    close();
    input.dispatchEvent(new Event("input", { bubbles: true }));
    if (options.onSelect) options.onSelect();
    else form.requestSubmit();
  }
  input.addEventListener("input", () => {
    close();
    const query = input.value.trim();
    if (!query) return;
    const id = version;
    timer = setTimeout(async () => {
      status.textContent = "Searching symbols…";
      try {
        const found = await api<Match[]>(
          `/options/symbols?q=${encodeURIComponent(query)}`,
        );
        if (id !== version || document.activeElement !== input) return;
        matches = found;
        list.innerHTML = found
          .map(
            (item, i) =>
              `<div role="option" aria-selected="false" id="${list.id}-match-${i}" data-index="${i}"><strong>${esc(item.symbol)}</strong><span>${esc(item.name)}</span></div>`,
          )
          .join("");
        list.hidden = !found.length;
        input.setAttribute("aria-expanded", String(!!found.length));
        status.textContent = found.length
          ? ""
          : "No matches. You can still enter a ticker directly.";
      } catch {
        if (id === version)
          status.textContent =
            "Suggestions unavailable. Enter a ticker directly.";
      }
    }, 250);
  });
  list.addEventListener("mousedown", (event) => event.preventDefault());
  list.addEventListener("click", (event) => {
    const option = (event.target as HTMLElement).closest<HTMLElement>(
      "[data-index]",
    );
    if (option) choose(Number(option.dataset.index));
  });
  input.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      event.preventDefault();
      close();
      return;
    }
    if (list.hidden) return;
    if (event.key === "ArrowDown" || event.key === "ArrowUp") {
      event.preventDefault();
      active =
        (active + (event.key === "ArrowDown" ? 1 : -1) + matches.length) %
        matches.length;
      [...list.children].forEach((child, i) =>
        child.setAttribute("aria-selected", String(i === active)),
      );
      input.setAttribute("aria-activedescendant", `${list.id}-match-${active}`);
      list.children[active].scrollIntoView({ block: "nearest" });
    } else if (event.key === "Enter" && active >= 0) {
      event.preventDefault();
      choose(active);
    }
  });
  input.addEventListener("blur", close);
  form.addEventListener("submit", close);
  return () => { close(); form.removeEventListener("submit", close); };
}
