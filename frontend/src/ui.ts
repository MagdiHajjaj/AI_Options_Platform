export const $ = <T extends HTMLElement = HTMLElement>(selector: string) =>
  document.querySelector<T>(selector)!;
export function formNumber(data: FormData, key: string) {
  return Number(data.get(key) || 0);
}
