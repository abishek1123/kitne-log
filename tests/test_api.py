import json
import os

import app
import boto3
import pytest
from moto import mock_aws


@pytest.fixture(autouse=True)
def aws(monkeypatch):
    monkeypatch.setenv("READER", "offline")
    monkeypatch.setenv("TABLE", "t")
    monkeypatch.setenv("AWS_DEFAULT_REGION", "ap-south-1")
    with mock_aws():
        boto3.resource("dynamodb").create_table(
            TableName="t", BillingMode="PAY_PER_REQUEST",
            AttributeDefinitions=[{"AttributeName": a, "AttributeType": "S"} for a in ("pk", "sk")],
            KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}])
        app._store = None
        yield


def call(method, path, body=None, **headers):
    r = app.handler({"requestContext": {"http": {"method": method, "path": path}}, "headers": headers,
                     "body": json.dumps(body) if body is not None else None}, None)
    return r["statusCode"], json.loads(r["body"]) if "json" in r["headers"]["content-type"] else r["body"]


def make(**over):
    body = {"title": "A & B", "functions": [{"name": "Wedding", "plate_cost": 500}],
            "guests": [{"name": "Rao", "invited": 4}], **over}
    return call("POST", "/api/weddings", body)


def view(made):
    return call("GET", f"/api/weddings/{made['id']}", **{"X-Family-Key": made["key"]})


def test_reply_moves_the_count():
    _, made = make()
    _, before = view(made)
    assert before["summary"]["functions"][0]["plates"] == 2
    code, g = call("POST", f"/api/g/{before['guests'][0]['token']}", {"text": "3 of us"})
    assert code == 200 and g["readings"]["wedding"]["people_min"] == 3
    _, after = view(made)
    f = after["summary"]["functions"][0]
    assert (f["low"], f["plates"], f["high"]) == (3, 3, 3)
    assert after["summary"]["chase"] == []


def test_family_key_needed():
    _, made = make()
    assert call("GET", f"/api/weddings/{made['id']}")[0] == 404
    assert view({**made, "key": "wrong"})[0] == 404


def test_guest_sees_only_their_own_row():
    _, made = make(guests=[{"name": "Rao", "invited": 4}, {"name": "Secret", "invited": 2}])
    token = view(made)[1]["guests"][0]["token"]
    _, g = call("GET", f"/api/g/{token}")
    blob = json.dumps(g)
    assert "Secret" not in blob and made["key"] not in blob and "notes" not in g


def test_model_down_keeps_the_message(monkeypatch):
    def broken():
        def read(*a): raise RuntimeError("bedrock down")
        return read
    monkeypatch.setattr(app, "reader", broken)
    _, made = make()
    token = view(made)[1]["guests"][0]["token"]
    assert call("POST", f"/api/g/{token}", {"text": "we are 3"})[0] == 200
    assert "we are 3" in view(made)[1]["guests"][0]["notes"][0]


def test_two_replies_at_once_do_not_overwrite():
    _, made = make()
    token = view(made)[1]["guests"][0]["token"]
    s = app.store()
    w, g, v = s.by_token(token)
    s.save_guest(w.id, g, v)
    with pytest.raises(app.Conflict):
        s.save_guest(w.id, g, v)


def test_reply_limit():
    _, made = make()
    token = view(made)[1]["guests"][0]["token"]
    codes = [call("POST", f"/api/g/{token}", {"text": "3"})[0] for _ in range(13)]
    assert codes == [200] * 12 + [429]


@pytest.mark.parametrize("over", [{"title": ""}, {"functions": []}, {"guests": [{"name": "x", "invited": 0}]},
                                  {"guests": ["x"]}, {"functions": [{"name": "a", "plate_cost": "free"}]}])
def test_bad_input(over):
    assert make(**over)[0] == 400


def test_demo_and_large_wedding():
    code, made = call("POST", "/api/demo", {})
    assert code == 201 and view(made)[1]["summary"]["families"] == 20
    _, made = make(guests=[{"name": f"f{i}", "invited": 3} for i in range(600)])
    assert view(made)[1]["summary"]["invited"] == 1800


def test_no_path_escape():
    for p in ("/../app.py", "/app.py", "/..%2fapp.py", "/api/nope"):
        assert call("GET", p)[0] == 404
