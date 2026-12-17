import { $, api, describe, el } from "/common.js";
const [id, key] = location.hash.slice(1).split(".");
const rupees = (n) => "₹" + n.toLocaleString("en-IN");
let last = "", shown = {};

function plate(f) {
  const pc = (n) => (f.high ? (100 * n) / f.high : 0) + "%";
  const range = el("i"), mark = el("b"), track = el("div", { className: "track", role: "img", "aria-label": `Between ${f.low} and ${f.high} plates` }, range, mark);
  range.style.left = pc(f.low); range.style.right = "0"; mark.style.left = pc(f.plates);
  const food = [f.food.jain && `${f.food.jain} Jain`, f.food.veg && `${f.food.veg} veg`, f.food.nonveg && `${f.food.nonveg} non-veg`].filter(Boolean).join(", ");
  const num = el("div", { className: "num" }, String(f.plates));
  if (f.id in shown && shown[f.id] !== f.plates) num.classList.add("bump");
  shown[f.id] = f.plates;
  return el("section", { className: "plate" }, el("h2", {}, f.name + (f.date ? `, ${f.date}` : "")), num, track,
    el("small", {}, `Could be ${f.low} to ${f.high} plates`),
    f.spread_cost ? el("small", {}, `${rupees(f.spread_cost)} still undecided`) : null,
    food ? el("small", {}, `Asked for: ${food}`) : null);
}

function guestRow(g, fns, title) {
  const link = `${location.origin}/g#${g.token}`;
  const said = g.messages.filter((m) => m.from === "guest").at(-1);
  const invite = `You are invited to ${title}'s wedding! Please tell us who is coming, in your own words: ${link}`;
  const copy = el("button", { className: "quiet", type: "button", onclick: async () => {
    try { await navigator.clipboard.writeText(link); copy.textContent = "Copied"; } catch { prompt("Copy this link", link); }
  } }, "Copy link");
  return el("li", {}, el("div", { className: "row" }, el("b", {}, g.name), el("span", { className: "soft" }, `${g.invited} invited`)),
    said ? el("p", { className: "quote" }, `“${said.text}”`) : null,
    said ? el("div", { className: "got" }, ...fns.map((f) => el("span", {}, `${f.name} `, el("b", {}, describe(g.readings[f.id]))))) : el("p", { className: "soft" }, "No reply yet"),
    g.question ? el("p", { className: "soft" }, `We asked: ${g.question}`) : null,
    ...g.notes.map((n) => el("p", { className: "note" }, n)),
    el("div", { className: "acts" }, el("a", { className: "btn quiet", href: `/g#${g.token}`, target: "_blank", rel: "noopener" }, said ? "Open their page" : "Reply as this guest"),
      copy, el("a", { className: "btn quiet", href: `https://wa.me/?text=${encodeURIComponent(invite)}`, target: "_blank", rel: "noopener" }, "Send on WhatsApp")));
}

function draw(d) {
  const s = d.summary;
  document.title = `${d.title} plate count | Kitne Log?`;
  $("#title").textContent = d.title;
  $("#replied").textContent = `${s.replied} of ${s.families} families replied`;
  $("#plates").replaceChildren(...s.functions.map(plate));
  $("#chase").replaceChildren(...(s.chase.length ? s.chase.slice(0, 6).map((c) => el("li", {},
    el("div", { className: "row" }, el("b", {}, c.name), el("span", {}, `up to ${c.plates} plates`)),
    el("p", { className: "soft" }, c.why + (c.cost ? `, ${rupees(c.cost)}` : "")))) : [el("li", {}, "Nobody. Every family has given a firm answer.")]));
  $("#rule").textContent = `The big number counts firm answers in full, and assumes ${Math.round(d.show_up_rate * 100)}% of maybes and silent families turn up.`;
  $("#guests").replaceChildren(...[...d.guests].sort((a, b) => (b.notes.length > 0) - (a.notes.length > 0) || (b.messages.length > 0) - (a.messages.length > 0)).map((g) => guestRow(g, s.functions, d.title)));
  $("#cols").hidden = false;
}

async function tick() {
  try {
    const d = await api("GET", `/api/weddings/${id}`, null, { "x-family-key": key });
    const now = JSON.stringify(d);
    if (now !== last) { draw(d); last = now; }
    $("#error").textContent = "";
  } catch (x) { $("#error").textContent = x.message; if (!last) { $("#title").textContent = "We could not open this wedding"; return; } }
  setTimeout(tick, document.hidden ? 15000 : 3000);
}
if (id && key) tick(); else { $("#title").textContent = "This link is incomplete"; $("#error").textContent = "Open the full family link you were given."; }
