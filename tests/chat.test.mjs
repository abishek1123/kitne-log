import assert from "node:assert/strict";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync, writeFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import test from "node:test";
import { bySender, matchGuest, parseChat, readExport } from "../backend/web/chat.js";

test("android, iphone and 24 hour exports", () => {
  for (const line of ["14/01/27, 9:12 pm - Bua ji: hum 6: pakka", "[14/01/27, 9:12:05\u202fPM] Bua ji: hum 6: pakka", "\u200e[14.01.27, 21:12:05] Bua ji: hum 6: pakka", "1/14/27, 21:12 - Bua ji: hum 6: pakka"])
    assert.deepEqual(parseChat(line), [{ from: "Bua ji", text: "hum 6: pakka" }]);
});
test("long messages stay whole, system lines and media go", () => {
  const got = parseChat("14/01/27, 9:00 am - Ravi created group\nstray\n14/01/27, 9:01 am - Ravi: one\ntwo\n14/01/27, 9:02 am - Ravi: <Media omitted>\n14/01/27, 9:03 am - Ravi: This message was deleted");
  assert.deepEqual(got, [{ from: "Ravi", text: "one\ntwo" }]);
});
test("sender keeps latest messages within the limit", () => {
  const [p] = bySender([{ from: "A", text: "old".repeat(10) }, { from: "A", text: "new" }], 10);
  assert.equal(p.text, "new");
});
test("names match only when clear", () => {
  const guests = ["Bua ji, Kanpur", "Sharma family", "Rohit Sharma", "Patel Uncle", "Meena Aunty"].map((name) => ({ name }));
  assert.equal(matchGuest("Bua ji", guests).name, "Bua ji, Kanpur");
  assert.equal(matchGuest("Rohit Sharma", guests).name, "Rohit Sharma");
  assert.equal(matchGuest("Amit Sharma", guests), null);
  assert.equal(matchGuest("Ramesh Uncle", guests), null);
});
test("sample chat reaches every family it should", () => {
  const people = bySender(parseChat(readFileSync(new URL("../backend/web/sample-chat.txt", import.meta.url), "utf8")));
  assert.equal(people.length, 10);
});
test("iphone zip", async () => {
  const dir = mkdtempSync(join(tmpdir(), "k"));
  writeFileSync(join(dir, "_chat.txt"), "[14/01/27, 9:12:05 PM] Ma: हम 4\n".repeat(50));
  execFileSync("zip", ["-q", "c.zip", "_chat.txt"], { cwd: dir });
  const [text] = await readExport(new Blob([readFileSync(join(dir, "c.zip"))]));
  assert.equal(parseChat(text).length, 50);
});
