export const $ = (s, el = document) => el.querySelector(s);
/** Build an element. Text always goes in as text, so a guest's reply can never become HTML. */
export function el(tag, props = {}, ...kids) {
  const n = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) k in n ? (n[k] = v) : n.setAttribute(k, v);
  n.append(...kids.filter((k) => k !== null && k !== undefined && k !== ""));
  return n;
}
export async function api(method, path, body, headers = {}) {
  let r;
  try {
    r = await fetch(path, { method, headers: { "content-type": "application/json", ...headers },
      body: body ? JSON.stringify(body) : undefined });
  } catch { throw new Error("No connection. Check your internet and try again."); }
  const data = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(data.error || "That did not work. Please try again.");
  return data;
}
const people = (lo, hi) => (lo === hi ? `${lo}` : `${lo}–${hi}`);
const EN = ["not said yet", "not coming", "maybe", "Jain", "veg", "non-veg"];
export function describe(r, w = EN) {
  if (!r) return w[0];
  if (r.status === "not_coming") return w[1];
  const food = [["jain", w[3]], ["veg", w[4]], ["nonveg", w[5]]].filter(([k]) => r[k]).map(([k, n]) => `${r[k]} ${n}`).join(", ");
  const n = r.status === "unsure" ? (r.people_max ? `${w[2]} ${r.people_max}` : w[2]) : people(r.people_min, r.people_max);
  return food ? `${n} (${food})` : n;
}
