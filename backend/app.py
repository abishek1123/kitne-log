"""Lambda entry point: a small JSON API plus the static pages, behind one URL."""
from __future__ import annotations

import base64
import hmac
import json
import logging
import os
import re
import secrets
from pathlib import Path

from kitnelog import demo
from kitnelog.counting import summary
from kitnelog.models import DEFAULT_RATES, BadReading, Function, Guest, Reading, Wedding
from kitnelog.store import Conflict, DynamoStore

log = logging.getLogger()
log.setLevel("INFO")
WEB = Path(__file__).parent / "web"
PAGES = {"/": "index.html", "/g": "guest.html", "/family": "family.html", "/caterer": "caterer.html"}
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml",
         ".txt": "text/plain; charset=utf-8", ".woff2": "font/woff2"}
CSP = "default-src 'self'; object-src 'none'; frame-ancestors 'none'; base-uri 'none'"
MAX_GUESTS, MAX_REPLIES, MAX_TEXT, MAX_CHAT = 600, 12, 600, 1500

_store = None


def store():
    global _store
    if _store is None:
        _store = DynamoStore()
    return _store


def reader():
    if os.environ.get("READER") == "offline":
        from kitnelog.baseline import read_reply
    else:
        from kitnelog.agent import read_reply
    return read_reply


class Http(Exception):
    def __init__(self, code: int, message: str):
        super().__init__(message)
        self.code, self.message = code, message


def respond(code: int, body, ctype="application/json; charset=utf-8") -> dict:
    return {"statusCode": code, "body": body if isinstance(body, str) else json.dumps(body, ensure_ascii=False),
            "headers": {"content-type": ctype, "cache-control": "no-store", "x-content-type-options": "nosniff",
                        "referrer-policy": "no-referrer", "content-security-policy": CSP}}


def text(v, limit: int, what: str) -> str:
    if not isinstance(v, str) or not v.strip():
        raise Http(400, f"{what} is missing")
    return v.strip()[:limit]


def number(v, lo: int, hi: int, what: str) -> int:
    try:
        n = int(v)
    except (TypeError, ValueError):
        raise Http(400, f"{what} must be a number") from None
    if not lo <= n <= hi:
        raise Http(400, f"{what} must be between {lo} and {hi}")
    return n


def create(title: str, functions: list[Function], guests: list[Guest], days: int) -> dict:
    w = Wedding(secrets.token_hex(6), title, secrets.token_urlsafe(18), functions, secrets.token_urlsafe(12))
    for i, g in enumerate(guests):
        g.id, g.token = f"{i:04d}", secrets.token_urlsafe(12)
    store().create(w, guests, days)
    return {"id": w.id, "key": w.family_key}


def post_wedding(body: dict) -> dict:
    raw_f, raw_g = body.get("functions"), body.get("guests")
    if not isinstance(raw_f, list) or not 1 <= len(raw_f) <= 8:
        raise Http(400, "Add between 1 and 8 functions")
    if not isinstance(raw_g, list) or not 1 <= len(raw_g) <= MAX_GUESTS:
        raise Http(400, f"Add between 1 and {MAX_GUESTS} families")
    functions, used = [], set()
    for f in raw_f:
        if not isinstance(f, dict):
            raise Http(400, "Each function needs a name")
        name = text(f.get("name"), 40, "Function name")
        fid = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or f"function-{len(functions) + 1}"
        while fid in used:
            fid += "-2"
        used.add(fid)
        functions.append(Function(fid, name, str(f.get("date") or "")[:20],
                                  number(f.get("plate_cost") or 0, 0, 100000, "Plate cost")))
    guests = []
    for g in raw_g:
        if not isinstance(g, dict):
            raise Http(400, "Each family needs a name")
        guests.append(Guest("", text(g.get("name"), 60, "Family name"),
                            number(g.get("invited", 1), 1, 60, "Number invited")))
    return create(text(body.get("title"), 80, "Title"), functions, guests, 180)


def check_key(w: Wedding | None, key: str) -> None:
    if not w or not hmac.compare_digest(w.family_key.encode(), (key or "").encode()):
        raise Http(404, "Wedding not found. Check the link.")


def family_view(wid: str, key: str) -> dict:
    w, guests = store().load(wid) or (None, [])
    check_key(w, key)
    return {"title": w.title, "share": w.share, "rates": w.rates,
            "on_device": os.environ.get("READER") == "local", "summary": summary(w, guests),
            "guests": [g.to_dict() for g in guests]}


def caterer_view(share: str) -> dict:
    """Numbers only: no names and nothing a guest wrote."""
    found = store().by_share(share)
    if not found:
        raise Http(404, "This sheet link is not valid.")
    keep = ("id", "name", "date", "plates", "low", "high", "food", "likely")
    return {"title": found[0].title, "safety": found[0].rates["safety"],
            "functions": [{k: f[k] for k in keep} for f in summary(*found)["functions"]]}


def guest_view(w: Wedding, g: Guest) -> dict:
    return {"title": w.title, "name": g.name, "invited": g.invited, "question": g.question, "messages": g.messages,
            "functions": [{"id": f.id, "name": f.name, "date": f.date} for f in w.functions],
            "readings": g.to_dict()["readings"]}


def read_and_save(w: Wedding, g: Guest, version: int, said: str, limit: int) -> Guest:
    if sum(m["from"] == "guest" for m in g.messages) >= limit:
        raise Http(429, "That is a lot of replies. Please call the family for any more changes.")
    try:
        g = reader()(w, g, said)
    except Exception:
        # Never lose a guest's words because the model was down: the family reads it instead.
        log.exception("reader failed")
        g.messages += [{"from": "guest", "text": said},
                       {"from": "agent", "text": "Thank you. The family will read your message themselves."}]
        g.notes.append(f"Please read this reply yourself: {said[:150]}")
    save(w.id, g, version)
    return g


def save(wid: str, g: Guest, version: int) -> None:
    try:
        store().save_guest(wid, g, version)
    except Conflict:
        raise Http(409, "Someone else just changed this family. Please try again.") from None


def post_reply(token: str, body: dict) -> dict:
    found = store().by_token(token)
    if not found:
        raise Http(404, "This invitation link is not valid.")
    w, g, version = found
    return guest_view(w, read_and_save(w, g, version, text(body.get("text"), MAX_TEXT, "Reply"), MAX_REPLIES))


def find_guest(wid: str, gid: str) -> tuple[Guest, int]:
    found = store().guest(wid, gid)
    if not found:
        raise Http(404, "That family is not on the list.")
    return found


def edit_guest(w: Wedding, gid: str, body: dict) -> dict:
    """The hosts correct a family by hand. Their word beats the agent's."""
    g, version = find_guest(w.id, gid)
    names = {f.id: f.name for f in w.functions}
    if "readings" in body:
        new = body["readings"]
        if not isinstance(new, dict) or not set(new) <= set(names):
            raise Http(400, "Unknown function")
        for fid, r in new.items():
            if r is None:
                g.readings.pop(fid, None)
                continue
            if not isinstance(r, dict):
                raise Http(400, "Each answer needs a status")
            counts = {k: number(r.get(k) or 0, 0, 60, "Count") for k in
                      ("people_min", "people_max", "jain", "veg", "nonveg")}
            try:
                g.readings[fid] = Reading(str(r.get("status")), **counts).check()
            except BadReading as e:
                raise Http(400, f"{names[fid]}: {e}") from None
        g.question = ""
        g.messages.append({"from": "family", "text": "Changed by hand"})
    if "invited" in body:
        g.invited = number(body["invited"], 1, 60, "Number invited")
    if body.get("notes_done") is True:
        g.notes = []
    save(w.id, g, version)
    return g.to_dict()


def family_action(method: str, wid: str, rest: str, body: dict, key: str) -> dict:
    w, ttl = store().meta(wid) or (None, 0)
    check_key(w, key)
    if method == "PATCH" and rest == "":
        for k, v in body.items():
            if k not in DEFAULT_RATES:
                raise Http(400, "Unknown setting")
            w.rates[k] = number(v, 50 if k == "safety" else 0, 99 if k == "safety" else 100, "Percentage")
        store().save_rates(w)
        return w.rates
    if method == "POST" and rest == "/guests":
        g = Guest("x" + secrets.token_hex(4), text(body.get("name"), 60, "Family name"),
                  number(body.get("invited", 1), 1, 60, "Number invited"), secrets.token_urlsafe(12))
        store().add_guest(wid, g, ttl)
        return g.to_dict()
    if m := re.fullmatch(r"/guests/(\w+)", rest):
        if method == "PATCH":
            return edit_guest(w, m[1], body)
    if m := re.fullmatch(r"/guests/(\w+)/reply", rest):
        if method == "POST":
            g, version = find_guest(wid, m[1])
            return read_and_save(w, g, version, text(body.get("text"), MAX_CHAT, "Reply"), 40).to_dict()
    raise Http(404, "Not found")


def route(method: str, path: str, headers: dict, body: dict) -> dict:
    if method == "POST" and path == "/api/demo":
        return respond(201, create(demo.TITLE, demo.FUNCTIONS, demo.guests(), 7))
    if method == "POST" and path == "/api/weddings":
        return respond(201, post_wedding(body))
    if m := re.fullmatch(r"/api/weddings/([\w-]+)((?:/\w+)*)", path):
        key = headers.get("x-family-key", "")
        if method == "GET" and not m[2]:
            return respond(200, family_view(m[1], key))
        return respond(200, family_action(method, m[1], m[2], body, key))
    if (m := re.fullmatch(r"/api/caterer/([\w-]+)", path)) and method == "GET":
        return respond(200, caterer_view(m[1]))
    if m := re.fullmatch(r"/api/g/([\w-]+)", path):
        if method == "POST":
            return respond(200, post_reply(m[1], body))
        found = store().by_token(m[1])
        if not found:
            raise Http(404, "This invitation link is not valid.")
        return respond(200, guest_view(found[0], found[1]))
    if method == "GET" and not path.startswith("/api/"):
        file = WEB / PAGES.get(path, path.lstrip("/"))
        if file.resolve().parent == WEB.resolve() and file.is_file() and file.suffix in TYPES:
            if file.suffix == ".woff2":
                r = respond(200, base64.b64encode(file.read_bytes()).decode(), TYPES[file.suffix])
                r["isBase64Encoded"] = True
                r["headers"]["cache-control"] = "public, max-age=31536000, immutable"
                return r
            return respond(200, file.read_text("utf-8"), TYPES[file.suffix])
    raise Http(404, "Not found")


def handler(event, _context):
    http = event["requestContext"]["http"]
    raw = event.get("body") or ""
    try:
        if event.get("isBase64Encoded"):
            raw = base64.b64decode(raw).decode()
        body = json.loads(raw) if raw else {}
        if not isinstance(body, dict):
            raise Http(400, "Send a JSON object")
        headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
        return route(http["method"], http["path"], headers, body)
    except Http as e:
        return respond(e.code, {"error": e.message})
    except (json.JSONDecodeError, UnicodeDecodeError):
        return respond(400, {"error": "That was not valid JSON"})
    except Exception:
        log.exception("unhandled")
        return respond(500, {"error": "Something broke on our side. Please try again."})
