import { $, api, describe, el } from "/common.js";
const token = location.hash.slice(1), path = `/api/g/${token}`;
const bubble = (from, text) => el("p", { className: from === "guest" ? "msg guest-said" : "msg" }, text);
const T = {
  en: { name: "English", hello: (n) => `${n}, you are invited`, ask: "Tell us who is coming to which function, and any Jain or veg food. Any language is fine.", who: "Who is coming?", more: "Anything changed?", answer: "Your answer", send: "Send", noted: "We have noted:", reading: "Reading…", eg: "We are 4, one Jain…" },
  hi: { name: "हिन्दी", hello: (n) => `${n}, आप आमंत्रित हैं`, ask: "बताइए कौन-कौन किस कार्यक्रम में आ रहे हैं, और जैन या शाकाहारी खाना चाहिए तो वह भी। किसी भी भाषा में लिखिए।", who: "कौन-कौन आ रहे हैं?", more: "कुछ बदला है?", answer: "आपका जवाब", send: "भेजें", noted: "हमने लिख लिया:", reading: "पढ़ रहे हैं…", words: ["अभी नहीं बताया", "नहीं आ रहे", "शायद", "जैन", "शाकाहारी", "मांसाहारी"], eg: "हम 4 लोग, एक का जैन खाना…" },
  ta: { name: "தமிழ்", hello: (n) => `${n}, உங்களை அழைக்கிறோம்`, ask: "யார் யார் எந்த நிகழ்ச்சிக்கு வரீங்க, ஜெயின் அல்லது சைவ சாப்பாடு வேணுமான்னு சொல்லுங்க. எந்த மொழியிலும் எழுதலாம்.", who: "யார் யார் வரீங்க?", more: "ஏதாவது மாறிச்சா?", answer: "உங்க பதில்", send: "அனுப்பு", noted: "குறிச்சுக்கிட்டோம்:", reading: "படிக்கிறோம்…", words: ["இன்னும் சொல்லல", "வரல", "ஒருவேளை", "ஜெயின்", "சைவம்", "அசைவம்"], eg: "நாங்க 4 பேர், ஒருத்தருக்கு ஜெயின் சாப்பாடு…" },
};
let lang = ["hi", "ta"].find((l) => navigator.language.startsWith(l)) || "en", now = null;

function draw(g) {
  now = g;
  const t = T[lang];
  document.documentElement.lang = lang;
  document.title = `${g.title} | You are invited`;
  $("#langs").replaceChildren(...Object.entries(T).map(([k, v]) => el("button", { type: "button", lang: k, "aria-pressed": String(k === lang), onclick: () => { lang = k; draw(now); } }, v.name)));
  $("#hello").textContent = t.hello(g.name);
  $("#title").textContent = g.title;
  $("#days").replaceChildren(...g.functions.map((f) => el("span", {}, `${f.name}${f.date ? ", " + f.date : ""}`)));
  $("#talk").replaceChildren(bubble("agent", t.ask), ...g.messages.filter((m) => m.from !== "family").map((m) => bubble(m.from, m.text)));
  $("#noted").hidden = !Object.keys(g.readings).length;
  $("#got").replaceChildren(t.noted, ...g.functions.map((f) => el("span", {}, `${f.name} `, el("b", {}, describe(g.readings[f.id], t.words)))));
  $("#send").hidden = false;
  $("label[for=text]").textContent = g.question ? t.answer : g.messages.length ? t.more : t.who;
  $("#text").placeholder = t.eg;
  $("#send button").textContent = t.send;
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
  const mine = bubble("guest", text), wait = bubble("agent", T[lang].reading);
  $("#talk").append(mine, wait);
  try { const g = await api("POST", path, { text }); box.value = ""; draw(g); }
  catch (x) { mine.remove(); wait.remove(); $("#error").textContent = x.message; }
  button.disabled = false;
};
$("#text").onkeydown = (e) => { if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); $("#send").requestSubmit(); } };
start();
