import { $, api, el } from "/common.js";
const open = (w) => { location.href = `/family#${w.id}.${w.key}`; };
const fns = $("#fns");
function addFn(name = "", date = "", cost = "") {
  const input = (label, props) => el("input", { "aria-label": label, placeholder: label, ...props });
  fns.append(el("div", { className: "fn-row" }, input("Function name", { value: name, maxLength: 40 }),
    input("Date", { value: date, maxLength: 20 }), input("₹ per plate", { value: cost, inputMode: "numeric" })));
}
["Mehendi", "Wedding", "Reception"].forEach((n) => addFn(n));
$("#add").onclick = () => addFn();
$("#demo").onclick = async (e) => {
  e.target.disabled = true;
  try { open(await api("POST", "/api/demo", {})); } catch (x) { $("#demo-error").textContent = x.message; e.target.disabled = false; }
};
$("#make").onsubmit = async (e) => {
  e.preventDefault();
  const error = $("#error"), button = $("button:not([type])", e.target);
  error.textContent = "";
  const functions = [...fns.children].map((r) => [...r.children].map((i) => i.value.trim())).filter(([n]) => n)
    .map(([name, date, cost]) => ({ name, date, plate_cost: cost.replace(/[^\d]/g, "") || 0 }));
  const lines = $("#guests").value.split("\n").map((l) => l.trim()).filter(Boolean);
  const guests = [];
  for (const l of lines) {
    const m = l.match(/^(.*?)[,\t]\s*(\d+)\s*$/);
    if (!m || !m[1].trim()) { error.textContent = `This line needs a name, a comma and a number: “${l}”`; return; }
    guests.push({ name: m[1].trim(), invited: +m[2] });
  }
  button.disabled = true;
  try { open(await api("POST", "/api/weddings", { title: $("#title").value, functions, guests })); }
  catch (x) { error.textContent = x.message; button.disabled = false; }
};
