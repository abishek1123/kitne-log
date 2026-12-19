import { $, api, describe, el } from "/common.js";
import { bySender, matchGuest, parseChat, readExport } from "/chat.js";
const [id, key] = location.hash.slice(1).split(".");
const base = `/api/weddings/${id}`, auth = { "x-family-key": key };
const act = (method, rest, body) => api(method, base + rest, body, auth);
const rupees = (n) => "₹" + n.toLocaleString("en-IN");
const button = (text, onclick, cls = "quiet") => el("button", { type: "button", className: cls, onclick }, text);
let last = "", data = null, shown = {}, filter = "all", timer;

async function copy(b, text, done = "Copied") {
  const was = b.textContent;
  try { await navigator.clipboard.writeText(text); b.textContent = done; setTimeout(() => (b.textContent = was), 1800); } catch { prompt("Copy this", text); }
}

/* The numbers */
const NS = "http://www.w3.org/2000/svg";
function curve(f) {
  const n = f.curve.length, w = 100 / n, size = Math.max(1, Math.ceil((f.curve_top + 1) / 48));
  const svg = document.createElementNS(NS, "svg");
  for (const [k, v] of Object.entries({ viewBox: "0 0 100 40", preserveAspectRatio: "none", class: "curve", role: "img", "aria-label": `Most likely around ${f.likely} people. Ordering ${f.plates} covers the shaded part.` })) svg.setAttribute(k, v);
  f.curve.forEach((h, i) => {
    const r = document.createElementNS(NS, "rect"), tall = Math.max(h * 40, 0.6);
    for (const [k, v] of Object.entries({ x: i * w + w * 0.12, y: 40 - tall, width: w * 0.76, height: tall, class: i * size <= f.plates ? "in" : "out" })) r.setAttribute(k, v);
    svg.append(r);
  });
  return svg;
}
function plate(f, safety, invited) {
  const num = el("div", { className: "num" }, String(f.plates), el("small", {}, "plates"));
  if (f.id in shown && shown[f.id] !== f.plates) num.classList.add("bump");
  shown[f.id] = f.plates;
  const food = [f.food.jain && `${f.food.jain} Jain`, f.food.veg && `${f.food.veg} veg`, f.food.nonveg && `${f.food.nonveg} non-veg`].filter(Boolean).join(", ");
  return el("section", { className: "plate" }, el("h2", {}, f.name + (f.date ? `, ${f.date}` : "")), num, curve(f),
    el("div", { className: "ends" }, el("span", {}, "0"), el("span", {}, `${f.curve_top} at most`)),
    el("p", {}, el("b", {}, `${safety}% sure`), ` this is enough. About ${f.likely} will come.`),
    f.saved ? el("p", {}, el("b", {}, rupees(f.saved)), ` less than cooking for all ${invited} invited.`) : null,
    food ? el("p", {}, `Asked for ${food}.`) : null);
}

/* Reminders */
const NUDGE = {
  en: (g, t, l) => `Hi ${g}! We are giving the caterer the final number for ${t}'s wedding. Who all are coming, and to which functions? Just reply here in your own words: ${l}`,
  hi: (g, t, l) => `नमस्ते ${g}! ${t} की शादी के लिए कैटरर को आखिरी गिनती देनी है। कौन-कौन, किस-किस कार्यक्रम में आ रहे हैं? अपने शब्दों में यहाँ लिख दीजिए: ${l}`,
  ta: (g, t, l) => `வணக்கம் ${g}! ${t} கல்யாணத்துக்கு கேட்டரருக்கு கடைசி எண்ணிக்கை சொல்லணும். யார் யார், எந்த நிகழ்ச்சிக்கு வரீங்க? உங்க வார்த்தையிலேயே இங்க சொல்லுங்க: ${l}`,
};
const guestLink = (g) => `${location.origin}/g#${g.token}`;
const remind = (g) => el("a", { className: "btn quiet", target: "_blank", rel: "noopener", href: `https://wa.me/?text=${encodeURIComponent(NUDGE[$("#lang").value](g.name, data.title, guestLink(g)))}` }, "Remind on WhatsApp");
function drawChase() {
  const rows = data.summary.chase.slice(0, 6);
  $("#chase").replaceChildren(...(rows.length ? rows.map((c) => el("li", {}, el("div", { className: "row" }, el("b", {}, c.name), el("span", {}, `up to ${c.plates} plates`)),
    el("p", { className: "soft" }, c.why + (c.cost ? `, ${rupees(c.cost)}` : "")), el("div", { className: "acts" }, remind(data.guests.find((g) => g.id === c.guest_id))))) : [el("li", {}, "Nobody. Every family has given a firm answer.")]));
}

/* Chances */
const SLIDERS = [["safety", "Chance of having enough food", 50, 99], ["coming", "A family that said yes turns up", 0, 100], ["unsure", "A maybe turns up", 0, 100], ["waiting", "A silent family turns up", 0, 100]];
function drawSliders() {
  $("#sliders").replaceChildren(...SLIDERS.map(([k, label, min, max]) => {
    const out = el("output", {}, `${data.rates[k]}%`), range = el("input", { id: `r-${k}`, type: "range", min, max, step: k === "safety" ? 1 : 5 });
    range.value = data.rates[k];
    range.oninput = () => (out.textContent = `${range.value}%`);
    range.onchange = () => run(() => act("PATCH", "", { [k]: +range.value }));
    return el("div", { className: "slide" }, el("label", { htmlFor: `r-${k}` }, label), out, range);
  }));
}

/* Families */
const FILTERS = { all: ["All", () => true], look: ["Needs you", (g) => g.notes.length || g.question], none: ["No reply", (g) => !g.messages.length] };
function editor(g) {
  const COLS = [["people_min", "From"], ["people_max", "To"], ["jain", "Jain"], ["veg", "Veg"], ["nonveg", "Non-veg"]];
  const err = el("p", { className: "error", role: "alert" });
  const sets = data.summary.functions.map((f) => {
    const r = g.readings[f.id], status = el("select", { "aria-label": `${f.name} answer` }, ...[["", "Not said"], ["coming", "Coming"], ["unsure", "Maybe"], ["not_coming", "Not coming"]].map(([v, t]) => el("option", { value: v }, t)));
    status.value = r?.status || "";
    const nums = COLS.map(([k, t]) => { const i = el("input", { type: "number", min: 0, max: 60, value: r?.[k] || "" }); return [k, i, el("label", {}, t, i)]; });
    return { f, status, nums, node: el("fieldset", {}, el("legend", {}, f.name), status, ...nums.map((n) => n[2])) };
  });
  const form = el("form", { className: "edit" }, ...sets.map((s) => s.node), err, el("div", {}, el("button", {}, "Save")));
  form.onsubmit = async (e) => {
    e.preventDefault();
    const readings = Object.fromEntries(sets.map(({ f, status, nums }) => {
      const r = Object.fromEntries(nums.map(([k, i]) => [k, +i.value || 0]));
      r.people_max = Math.max(r.people_max, r.people_min);
      if (status.value === "coming" && !r.people_min) r.people_min = r.people_max;
      return [f.id, status.value ? { status: status.value, ...r } : null];
    }));
    try { await act("PATCH", `/guests/${g.id}`, { readings }); document.activeElement.blur(); await refresh(true); } catch (x) { err.textContent = x.message; }
  };
  return form;
}
function guestRow(g) {
  const said = g.messages.filter((m) => m.from === "guest").at(-1), link = el("button", { type: "button", className: "quiet" }, "Copy link");
  link.onclick = () => copy(link, guestLink(g));
  const fix = el("details", {}, el("summary", {}, said || g.messages.length ? "Correct this" : "Fill in by hand"));
  fix.ontoggle = () => { if (fix.open && fix.children.length === 1) fix.append(editor(g)); };
  return el("li", {}, el("div", { className: "row" }, el("b", {}, g.name), el("span", { className: "soft" }, `${g.invited} invited`)),
    said ? el("p", { className: "quote" }, `“${said.text}”`) : null,
    g.messages.length ? el("div", { className: "got" }, ...data.summary.functions.map((f) => el("span", {}, `${f.name} `, el("b", {}, describe(g.readings[f.id]))))) : el("p", { className: "soft" }, "No reply yet"),
    g.messages.at(-1)?.from === "family" ? el("p", { className: "soft" }, "You corrected this by hand.") : null,
    g.question ? el("p", { className: "soft" }, `We asked: ${g.question}`) : null, ...g.notes.map((n) => el("p", { className: "note" }, n)),
    el("div", { className: "acts" }, g.notes.length ? button("Done", () => run(() => act("PATCH", `/guests/${g.id}`, { notes_done: true }))) : null,
      el("a", { className: "btn quiet", href: `/g#${g.token}`, target: "_blank", rel: "noopener" }, "Open their page"), link), fix);
}
function drawGuests() {
  const q = $("#q").value.trim().toLowerCase(), rank = (g) => (g.notes.length || g.question ? 0 : g.messages.length ? 1 : 2);
  document.querySelectorAll("#filters button").forEach((b) => { const [t, test] = FILTERS[b.dataset.f]; b.textContent = `${t} ${data.guests.filter(test).length}`; b.setAttribute("aria-pressed", b.dataset.f === filter); });
  const rows = data.guests.filter(FILTERS[filter][1]).filter((g) => g.name.toLowerCase().includes(q)).sort((a, b) => rank(a) - rank(b));
  $("#guests").replaceChildren(...(rows.length ? rows.map(guestRow) : [el("li", { className: "soft" }, "No families here.")]));
}

function draw() {
  const s = data.summary;
  document.title = `${data.title} plate count | Kitne Log?`;
  $("#title").textContent = data.title;
  $("#replied").textContent = `${s.replied} of ${s.families} families replied`;
  $("#plates").replaceChildren(...s.functions.map((f) => plate(f, data.rates.safety, s.invited)));
  $("#sheet").href = `/caterer#${data.share}`;
  drawChase(); drawSliders(); drawGuests();
  $("#body").hidden = $("#import").hidden = false;
}
/** Redraw only when something changed, and never under someone who is typing or editing. */
const busy = () => document.querySelector("#guests details[open]") || document.activeElement?.closest?.("#sliders, #guests form");
async function refresh(force) {
  const now = await api("GET", base, null, auth), text = JSON.stringify(now);
  if (text !== last && (force || !busy())) { data = now; last = text; draw(); }
}
async function run(job) { try { await job(); document.activeElement?.blur(); await refresh(true); $("#error").textContent = ""; } catch (x) { $("#error").textContent = x.message; } }
async function tick() {
  clearTimeout(timer);
  try { await refresh(); $("#error").textContent = ""; } catch (x) { $("#error").textContent = x.message; if (!last) { $("#title").textContent = "We could not open this wedding"; return; } }
  timer = setTimeout(tick, document.hidden ? 15000 : 3000);
}

/* WhatsApp import */
const dialog = $("#chat"), box = $("#chat-body");
function pickFile(message = "") {
  const input = el("input", { type: "file", accept: ".txt,.zip,text/plain,application/zip", multiple: true });
  const drop = el("label", { className: "drop" }, input, el("b", {}, "Choose or drop exported chats"), el("p", { className: "soft" }, ".txt or .zip, as many as you like"));
  input.onchange = () => take([...input.files]);
  drop.ondragover = (e) => { e.preventDefault(); drop.classList.add("over"); };
  drop.ondragleave = () => drop.classList.remove("over");
  drop.ondrop = (e) => { e.preventDefault(); take([...e.dataTransfer.files]); };
  box.replaceChildren(el("p", { className: "soft" }, "In WhatsApp, open the family group or a chat, then choose Export chat, without media. " + (data.on_device ? "Everything stays on this computer. The AI runs here too." : "The file is opened on this device. Only the messages you choose next are sent to be read.")), drop,
    el("p", { className: "error", role: "alert" }, message), el("div", { className: "acts" }, button("Use the sample chat", async () => review([await (await fetch("/sample-chat.txt")).text()])), button("Close", () => dialog.close())));
}
async function take(files) {
  try { review((await Promise.all(files.map(readExport))).flat()); } catch (x) { pickFile(x.message); }
}
function review(texts) {
  const people = bySender(texts.flatMap(parseChat));
  if (!people.length) return pickFile("We found no messages in that file. Use WhatsApp's own Export chat.");
  const names = [...data.guests].sort((a, b) => a.name.localeCompare(b.name));
  const rows = people.map((p) => {
    const pick = el("select", { "aria-label": `Family for ${p.from}` }, el("option", { value: "" }, "Skip"), ...names.map((g) => el("option", { value: g.id }, g.name)));
    pick.value = matchGuest(p.from, data.guests)?.id || "";
    const state = el("p", { className: "state" });
    return { p, pick, state, node: el("li", { className: "match" }, el("div", {}, el("b", {}, p.from), el("p", { className: "quote soft" }, p.text.length > 220 ? p.text.slice(0, 220) + "…" : p.text), state), pick) };
  });
  const go = button("", () => read(rows, go), ""), count = () => { const n = rows.filter((r) => r.pick.value).length; go.textContent = `Read ${n} ${n === 1 ? "reply" : "replies"}`; go.disabled = !n; };
  rows.forEach((r) => (r.pick.onchange = count)); count();
  box.replaceChildren(el("p", { className: "soft" }, "Check who is who. Skip anyone who is not a guest."), el("ul", { className: "list" }, ...rows.map((r) => r.node)), el("div", { className: "acts" }, go, button("Close", () => dialog.close())));
}
async function read(rows, go) {
  go.disabled = true;
  const chosen = rows.filter((r) => r.pick.value), families = Map.groupBy ? Map.groupBy(chosen, (r) => r.pick.value) : chosen.reduce((m, r) => m.set(r.pick.value, [...(m.get(r.pick.value) || []), r]), new Map());
  rows.forEach((r) => (r.pick.disabled = true));
  const jobs = [...families.values()];
  let done = 0, failed = 0;
  // Two people from one family are read one after the other, so neither overwrites the other.
  const worker = async () => {
    for (let job; (job = jobs.shift());) for (const r of job) {
      r.state.textContent = "Reading…";
      try {
        const g = await act("POST", `/guests/${r.pick.value}/reply`, { text: r.p.text });
        r.state.textContent = data.summary.functions.map((f) => `${f.name}: ${describe(g.readings[f.id])}`).join(". ");
      } catch (x) { failed++; r.state.textContent = x.message; r.state.className = "error"; }
      go.textContent = `Read ${++done} of ${chosen.length}`;
      refresh(true).catch(() => {});
    }
  };
  await Promise.all([worker(), worker(), worker()]);
  go.textContent = failed ? `${done - failed} read, ${failed} failed` : `All ${done} read`;
}

$("#import").onclick = () => { pickFile(); dialog.showModal(); };
$("#keep").onclick = (e) => copy(e.target, location.href);
$("#new").onclick = () => {
  const line = prompt("Family name, then a comma and how many are invited", "");
  const m = line?.match(/^(.*?),\s*(\d+)\s*$/);
  if (line && !m) { $("#error").textContent = "Write it like this: Rao family, 4"; return; }
  if (m) run(() => act("POST", "/guests", { name: m[1], invited: +m[2] }));
};
$("#lang").onchange = drawChase;
$("#q").oninput = drawGuests;
$("#filters").append(...Object.keys(FILTERS).map((f) => { const b = button("", () => { filter = f; drawGuests(); }); b.dataset.f = f; return b; }));
if (id && key) tick(); else { $("#title").textContent = "This link is incomplete"; $("#error").textContent = "Open the full family link you were given."; }
