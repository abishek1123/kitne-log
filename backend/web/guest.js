import { $, api, describe, el } from "/common.js";
const token = location.hash.slice(1), path = `/api/g/${token}`;
const bubble = (from, text) => el("p", { className: from === "guest" ? "msg guest-said" : "msg" }, text);
const PROMPT = "Tell us who is coming to which function, and any Jain or veg food. Any language is fine.";

function draw(g) {
  document.title = `${g.title} | You are invited`;
  $("#hello").textContent = `${g.name}, you are invited`;
  $("#title").textContent = g.title;
  $("#days").replaceChildren(...g.functions.map((f) => el("span", {}, `${f.name}${f.date ? ", " + f.date : ""}`)));
  $("#talk").replaceChildren(bubble("agent", PROMPT), ...g.messages.map((m) => bubble(m.from, m.text)));
  $("#noted").hidden = !Object.keys(g.readings).length;
  $("#got").replaceChildren("We have noted:", ...g.functions.map((f) => el("span", {}, `${f.name} `, el("b", {}, describe(g.readings[f.id])))));
  $("#send").hidden = false;
  $("label[for=text]").textContent = g.question ? "Your answer" : g.messages.length ? "Anything changed?" : "Who is coming?";
}
async function start() {
  try { if (!token) throw new Error("Open the full link from your invitation message."); draw(await api("GET", path)); }
  catch (x) { $("#hello").textContent = ""; $("#title").textContent = "We could not open this invitation"; $("#error").textContent = x.message; }
}
$("#send").onsubmit = async (e) => {
  e.preventDefault();
  const box = $("#text"), button = $("button", e.target), text = box.value.trim();
  if (!text) return;
  $("#error").textContent = ""; button.disabled = true;
  const mine = bubble("guest", text), wait = bubble("agent", "Reading…");
  $("#talk").append(mine, wait);
  try { const g = await api("POST", path, { text }); box.value = ""; draw(g); }
  catch (x) { mine.remove(); wait.remove(); $("#error").textContent = x.message; }
  button.disabled = false;
};
$("#text").onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("#send").requestSubmit(); } };
start();
