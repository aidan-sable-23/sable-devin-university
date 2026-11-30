import type { ReactNode } from "react";

/** Fold case the way the API's search does (Python `str.casefold`) for the characters we care about. */
function fold(char: string): string {
  return char.toLowerCase().replace(/ß/g, "ss");
}

/** Split `text` into nodes with every case-insensitive match of `query` wrapped in <mark>. */
export function highlight(text: string, query: string): ReactNode[] {
  const needle = Array.from(query.trim(), fold).join("");
  if (!needle) return [text];
  // starts[i] is the index in `text` of the character that produced folded[i].
  let folded = "";
  const starts: number[] = [];
  let index = 0;
  for (const char of text) {
    for (const piece of fold(char)) {
      folded += piece;
      starts.push(index);
    }
    index += char.length;
  }
  const out: ReactNode[] = [];
  let cursor = 0;
  let from = 0;
  for (let at = folded.indexOf(needle, from); at !== -1; at = folded.indexOf(needle, from)) {
    const start = starts[at] ?? text.length;
    const end = starts[at + needle.length] ?? text.length;
    from = at + needle.length;
    if (end <= start || start < cursor) continue;
    if (start > cursor) out.push(text.slice(cursor, start));
    out.push(<mark key={start}>{text.slice(start, end)}</mark>);
    cursor = end;
  }
  if (cursor < text.length) out.push(text.slice(cursor));
  return out;
}
