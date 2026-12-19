"""Score a reader on the 100 test replies.

  python eval/run.py --reader baseline            keyword bot, no AWS needed
  python eval/run.py --reader local               the agent, on a model in Ollama
  python eval/run.py --reader bedrock             the agent, needs AWS credentials
  python eval/run.py --reader local --model ID    try another model

A reply is right only if every function is right: status, fewest, most and food counts.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT.parent / "backend"))
from kitnelog.models import Function, Guest, Reading, Wedding  # noqa: E402

IDS = ["mehendi", "wedding", "reception"]
W = Wedding("eval", "Eval", "k", [Function("mehendi", "Mehendi", "22 Jan"), Function("wedding", "Wedding", "23 Jan"),
                                  Function("reception", "Reception", "24 Jan")])


def parse(cell: str):
    """Expected reading, None for nothing said, or '*' for any."""
    if cell == "*":
        return "*"
    if cell == ".":
        return None
    if cell == "x":
        return Reading("not_coming")
    m = re.fullmatch(r"(\?)?(\d+)(?:-(\d+))?((?:[jvn]\d+)*)", cell)
    if not m:
        raise ValueError(f"bad label {cell!r}")
    hi = int(m[3] or m[2])
    food = {k: int(n) for k, n in re.findall(r"([jvn])(\d+)", m[4])}
    return Reading("unsure" if m[1] else "coming", 0 if m[1] else int(m[2]), hi,
                   food.get("j", 0), food.get("v", 0), food.get("n", 0)).check()


def load() -> list[dict]:
    rows = []
    for line in (ROOT / "replies.txt").read_text("utf-8").splitlines():
        if line and not line.startswith("#"):
            lang, invited, *cells, ask, text = line.split("|", 6)
            rows.append({"lang": lang, "invited": int(invited), "want": [parse(c) for c in cells],
                         "ask": ask == "yes", "text": text})
    return rows


def same(want, got) -> bool:
    if want == "*":
        return True
    if want is None or got is None:
        return want is got
    if want.status == got.status == "unsure":  # the fewest is 0 by definition
        return want.people_max == got.people_max
    return want == got


def grade(row: dict, read, model) -> dict:
    for attempt in range(4):
        try:
            g = read(W, Guest("g", "Guest family", row["invited"]), row["text"], model)
            break
        except Exception as e:  # throttling on new accounts is common
            if attempt == 3:
                return {**row, "ok": False, "got": f"error: {e}"}
            time.sleep(2 ** attempt * 2)
    got = [g.readings.get(i) for i in IDS]
    ok = all(same(w, x) for w, x in zip(row["want"], got)) and bool(g.question) == row["ask"]
    return {**row, "ok": ok, "got": got, "asked": g.question}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--reader", choices=["baseline", "local", "bedrock"], required=True)
    p.add_argument("--model")
    p.add_argument("--workers", type=int)
    p.add_argument("--misses", action="store_true", help="print every wrong reply")
    a = p.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")  # Windows consoles default to something narrower
    os.environ["READER"] = a.reader
    if a.reader == "baseline":
        from kitnelog.baseline import read_reply as read
    else:
        from kitnelog.agent import read_reply as read
        if a.model:
            os.environ["MODEL_ID"] = a.model
    rows, done = load(), []
    with ThreadPoolExecutor(a.workers or (1 if a.reader == "local" else 3)) as ex:
        for d in ex.map(lambda r: grade(r, read, None), rows):
            done.append(d)
            if a.reader != "baseline":
                print(f"\r  {len(done)}/{len(rows)} read, {sum(x['ok'] for x in done)} right", end="", flush=True)
    print()
    by = defaultdict(list)
    for d in done:
        by[d["lang"]].append(d["ok"])
    print(f"{a.reader} {a.model or ''}".strip())
    for lang, oks in by.items():
        print(f"  {lang:9} {sum(oks):3}/{len(oks)}")
    print(f"  {'all':9} {sum(d['ok'] for d in done):3}/{len(done)}")
    if a.misses:
        for d in done:
            if not d["ok"]:
                print(f"\n[{d['lang']}] {d['text']}\n  want {d['want']} ask={d['ask']}\n  got  {d['got']} asked={d.get('asked')!r}")
    out = ROOT / "results"
    out.mkdir(exist_ok=True)
    name = re.sub(r"[^\w.-]+", "_", a.model or a.reader)
    (out / f"{name}.json").write_text(json.dumps(
        {"reader": a.reader, "model": a.model, "right": sum(d["ok"] for d in done), "total": len(done),
         "by_language": {k: [sum(v), len(v)] for k, v in by.items()},
         "replies": [{"text": d["text"], "ok": d["ok"], "got": repr(d["got"])} for d in done]},
        ensure_ascii=False, indent=1), "utf-8")


if __name__ == "__main__":
    main()
