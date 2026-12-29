const MAX_TEXT = 200;

/** One line, bounded length: safe to print in a report. */
export function clean(text) {
  const line = String(text).replace(/[\p{C}\p{Z}]+/gu, " ").trim();
  const chars = Array.from(line);
  return chars.length <= MAX_TEXT ? line : chars.slice(0, MAX_TEXT - 1).join("") + "…";
}
