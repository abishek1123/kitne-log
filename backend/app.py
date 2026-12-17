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
from kitnelog.models import Function, Guest, Wedding
from kitnelog.store import Conflict, DynamoStore

log = logging.getLogger()
log.setLevel("INFO")
WEB = Path(__file__).parent / "web"
PAGES = {"/": "index.html", "/g": "guest.html", "/family": "family.html"}
TYPES = {".html": "text/html; charset=utf-8", ".css": "text/css; charset=utf-8",
         ".js": "text/javascript; charset=utf-8", ".svg": "image/svg+xml"}
CSP = ("default-src 'self'; style-src 'self' https://fonts.googleapis.com; "
       "font-src https://fonts.gstatic.com; frame-ancestors 'none'; base-uri 'none'")
MAX_GUESTS, MAX_REPLIES, MAX_TEXT = 600, 12, 600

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
    w = Wedding(secrets.token_hex(6), title, secrets.token_urlsafe(18), functions)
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


def family_view(wid: str, key: str) -> dict:
    found = store().load(wid)
    if not found or not hmac.compare_digest(found[0].family_key.encode(), (key or "").encode()):
        raise Http(404, "Wedding not found. Check the link.")
    w, guests = found
    rows = [g.to_dict() for g in guests]
    return {"title": w.title, "show_up_rate": w.show_up_rate, "summary": summary(w, guests), "guests": rows}


def guest_view(w: Wedding, g: Guest) -> dict:
    return {"title": w.title, "name": g.name, "invited": g.invited, "question": g.question, "messages": g.messages,
            "functions": [{"id": f.id, "name": f.name, "date": f.date} for f in w.functions],
            "readings": g.to_dict()["readings"]}


def post_reply(token: str, body: dict) -> dict:
    found = store().by_token(token)
    if not found:
        raise Http(404, "This invitation link is not valid.")
    w, g, version = found
    said = text(body.get("text"), MAX_TEXT, "Reply")
    if sum(m["from"] == "guest" for m in g.messages) >= MAX_REPLIES:
        raise Http(429, "That is a lot of replies. Please call the family for any more changes.")
    try:
        g = reader()(w, g, said)
    except Exception:
        # Never lose a guest's words because the model was down: the family reads it instead.
        log.exception("reader failed")
        g.messages += [{"from": "guest", "text": said},
                       {"from": "agent", "text": "Thank you. The family will read your message themselves."}]
        g.notes.append(f"Please read this reply yourself: {said[:150]}")
    try:
        store().save_guest(w.id, g, version)
    except Conflict:
        raise Http(409, "Another reply was being saved. Please send it again.") from None
    return guest_view(w, g)


def route(method: str, path: str, headers: dict, body: dict) -> dict:
    if method == "POST" and path == "/api/demo":
        return respond(201, create(demo.TITLE, demo.FUNCTIONS, demo.guests(), 7))
    if method == "POST" and path == "/api/weddings":
        return respond(201, post_wedding(body))
    if m := re.fullmatch(r"/api/weddings/([\w-]+)", path):
        if method == "GET":
            return respond(200, family_view(m[1], headers.get("x-family-key", "")))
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
