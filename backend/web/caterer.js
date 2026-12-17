import { $, api, el } from "/common.js";
$("#print").onclick = () => print();
try {
  const d = await api("GET", `/api/caterer/${location.hash.slice(1)}`);
  $("#title").textContent = `Plates for ${d.title}`;
  document.title = `${d.title} plate order`;
  $("#when").textContent = `As of ${new Date().toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" })}. Open this link again for the latest count.`;
  $("#rows").replaceChildren(...d.functions.map((f) => el("tr", {}, el("td", {}, el("b", {}, f.name), f.date ? el("div", { className: "soft" }, f.date) : null), el("td", { className: "big" }, String(f.plates)), ...["jain", "veg", "nonveg"].map((k) => el("td", {}, f.food[k] ? `at least ${f.food[k]}` : "–")))));
  $("#about").textContent = "Food columns count only what guests asked for. Plan the rest of the plates as the family tells you.";
  $("#table").hidden = false;
} catch (x) { $("#title").textContent = "We could not open this sheet"; $("#error").textContent = x.message; $("#print").hidden = true; }
