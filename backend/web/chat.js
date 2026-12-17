/** Reads WhatsApp's own "Export chat" file, in the browser. Nothing here talks to a server. */
const START = /^[\u200e\u200f\ufeff]*\[?(\d{1,4}[./-]\d{1,2}[./-]\d{1,4}),?\s+(\d{1,2}[:.]\d{2}(?:[:.]\d{2})?(?:[\s\u202f\u00a0]*[ap]\.?m\.?)?)\]?\s*(?:[-–]\s*)?(.*)$/i;
const JUNK = /^(<?(media|image|video|audio|sticker|gif|document|contact card) omitted>?|this message was deleted|you deleted this message|null|missed (voice|video) call)\.?$/i;

export function parseChat(text) {
  const out = [];
  for (const line of text.replace(/\r/g, "").split("\n")) {
    const m = line.match(START);
    if (!m) { if (out.length && out.at(-1).from) out.at(-1).text += "\n" + line; continue; }
    const i = m[3].indexOf(": ");
    // No "Name: " means a system line, such as "X joined using this group's invite link".
    out.push(i < 1 ? { from: "", text: "" } : { from: m[3].slice(0, i).replace(/[\u200e\u200f\u202a-\u202e~]/g, "").trim(), text: m[3].slice(i + 2) });
  }
  return out.map((m) => ({ ...m, text: m.text.replace(/[\u200e\u200f]/g, "").replace(/<This message was edited>/i, "").trim() }))
    .filter((m) => m.from && m.text && !JUNK.test(m.text) && !/\(file attached\)/i.test(m.text));
}

/** One entry per sender, their latest messages joined, oldest first. */
export function bySender(messages, max = 1400) {
  const all = new Map();
  for (const m of messages) all.set(m.from, [...(all.get(m.from) || []), m.text]);
  return [...all].map(([from, texts]) => {
    const keep = [];
    let size = 0;
    for (const t of texts.slice().reverse()) { if (size + t.length + 1 > max) break; keep.unshift(t); size += t.length + 1; }
    return { from, count: texts.length, text: keep.join("\n") || texts.at(-1).slice(0, max) };
  });
}

const WEAK = new Set(["family", "uncle", "aunty", "auntie", "ji", "and", "the", "dr", "mr", "mrs", "group", "office"]);
const words = (s) => s.toLowerCase().normalize("NFKC").split(/[^\p{L}\p{M}\p{N}]+/u).filter(Boolean);
/** Best guest for a sender's name, or null when it is not clear-cut. */
export function matchGuest(name, guests) {
  const a = words(name), strong = a.filter((w) => !WEAK.has(w));
  const scored = guests.map((g) => {
    const b = words(g.name), hits = strong.filter((w) => b.includes(w)).length;
    return { g, s: a.join(" ") === b.join(" ") ? 99 : hits };
  }).filter((x) => x.s > 0).sort((x, y) => y.s - x.s);
  return scored.length && (scored.length === 1 || scored[0].s > scored[1].s) ? scored[0].g : null;
}

/** The .txt files inside an export. iPhones save a zip, Android may save a plain .txt. */
export async function readExport(file) {
  const bytes = new Uint8Array(await file.arrayBuffer()), view = new DataView(bytes.buffer);
  if (bytes.length < 4 || view.getUint32(0, true) !== 0x04034b50) return [new TextDecoder().decode(bytes)];
  let end = bytes.length - 22;
  while (end >= 0 && view.getUint32(end, true) !== 0x06054b50) end--;
  if (end < 0) throw new Error("That zip file is damaged. Export the chat again.");
  const out = [];
  let at = view.getUint32(end + 16, true);
  for (let n = view.getUint16(end + 10, true); n > 0; n--) {
    const method = view.getUint16(at + 10, true), size = view.getUint32(at + 20, true), full = view.getUint32(at + 24, true);
    const nameLen = view.getUint16(at + 28, true), skip = view.getUint16(at + 30, true) + view.getUint16(at + 32, true), local = view.getUint32(at + 42, true);
    const name = new TextDecoder().decode(bytes.subarray(at + 46, at + 46 + nameLen));
    if (/\.txt$/i.test(name) && full < 30e6) {
      const from = local + 30 + view.getUint16(local + 26, true) + view.getUint16(local + 28, true);
      const part = new Blob([bytes.subarray(from, from + size)]);
      out.push(await new Response(method === 8 ? part.stream().pipeThrough(new DecompressionStream("deflate-raw")) : part).text());
    }
    at += 46 + nameLen + skip;
  }
  if (!out.length) throw new Error("There is no chat inside that zip file.");
  return out;
}
