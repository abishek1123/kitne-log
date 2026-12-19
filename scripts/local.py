"""Run the whole app on this machine with an in-memory database. Easiest way: python run.py

  python scripts/local.py                   keyword reader, for working on the pages
  READER=local python scripts/local.py      the agent, on a model in Ollama
  READER=bedrock python scripts/local.py    the agent, on Amazon Bedrock
"""
import base64
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
os.environ.setdefault("READER", "offline")

import boto3  # noqa: E402
from moto import mock_aws  # noqa: E402

import app  # noqa: E402
from kitnelog.store import DynamoStore  # noqa: E402

# Bedrock calls must reach AWS for real; only DynamoDB is faked.
mock = mock_aws(config={"core": {"mock_credentials": False, "passthrough": {"services": ["bedrock-runtime", "bedrock"]}}})
mock.start()
table = boto3.resource("dynamodb", region_name="ap-south-1", aws_access_key_id="local",
                       aws_secret_access_key="local").create_table(
    TableName="local", BillingMode="PAY_PER_REQUEST",
    AttributeDefinitions=[{"AttributeName": a, "AttributeType": "S"} for a in ("pk", "sk")],
    KeySchema=[{"AttributeName": "pk", "KeyType": "HASH"}, {"AttributeName": "sk", "KeyType": "RANGE"}])
app._store = DynamoStore(table)


class Handler(BaseHTTPRequestHandler):
    def do_GET(self):
        n = int(self.headers.get("content-length") or 0)
        r = app.handler({"requestContext": {"http": {"method": self.command, "path": self.path.split("?")[0]}},
                         "headers": dict(self.headers), "body": self.rfile.read(n).decode() if n else None}, None)
        body = base64.b64decode(r["body"]) if r.get("isBase64Encoded") else r["body"].encode()
        self.send_response(r["statusCode"])
        for k, v in r["headers"].items():
            self.send_header(k, v)
        self.send_header("content-length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    do_POST = do_PATCH = do_GET

    def log_message(self, *a): ...


port = int(os.environ.get("PORT", 8000))
print(f"Open http://localhost:{port}  (reader: {os.environ['READER']})", flush=True)
ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
