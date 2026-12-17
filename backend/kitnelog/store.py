"""One DynamoDB table. Every item carries a ttl so guest data is deleted on its own."""
from __future__ import annotations

import os
import time
from decimal import Decimal

from .models import Guest, Wedding

DAY = 86400


class Conflict(Exception):
    """Someone saved this guest between our read and our write."""


def _clean(v):
    if isinstance(v, float):
        return Decimal(str(v))
    if isinstance(v, dict):
        return {k: _clean(x) for k, x in v.items()}
    if isinstance(v, list):
        return [_clean(x) for x in v]
    return v


class DynamoStore:
    def __init__(self, table=None):
        if table is None:
            import boto3
            table = boto3.resource("dynamodb").Table(os.environ["TABLE"])
        self.table = table

    def create(self, wedding: Wedding, guests: list[Guest], days: int) -> None:
        ttl = int(time.time()) + days * DAY
        with self.table.batch_writer() as b:
            b.put_item(Item={"pk": f"W#{wedding.id}", "sk": "META", "ttl": ttl, "data": _clean(wedding.to_dict())})
            for g in guests:
                b.put_item(Item={"pk": f"W#{wedding.id}", "sk": f"G#{g.id}", "ttl": ttl, "v": 0,
                                 "data": _clean(g.to_dict())})
                b.put_item(Item={"pk": f"T#{g.token}", "sk": "T", "ttl": ttl, "wid": wedding.id, "gid": g.id})
            b.put_item(Item={"pk": f"S#{wedding.share}", "sk": "S", "ttl": ttl, "wid": wedding.id})

    def load(self, wid: str) -> tuple[Wedding, list[Guest]] | None:
        from boto3.dynamodb.conditions import Key
        items, start = [], {}
        while True:
            page = self.table.query(KeyConditionExpression=Key("pk").eq(f"W#{wid}"), ConsistentRead=True, **start)
            items += page["Items"]
            if "LastEvaluatedKey" not in page:
                break
            start = {"ExclusiveStartKey": page["LastEvaluatedKey"]}
        meta = next((i for i in items if i["sk"] == "META"), None)
        if not meta:
            return None
        return (Wedding.from_dict(meta["data"]),
                [Guest.from_dict(i["data"]) for i in items if i["sk"].startswith("G#")])

    def by_token(self, token: str) -> tuple[Wedding, Guest, int] | None:
        t = self.table.get_item(Key={"pk": f"T#{token}", "sk": "T"}).get("Item")
        if not t:
            return None
        pk = f"W#{t['wid']}"
        meta = self.table.get_item(Key={"pk": pk, "sk": "META"}).get("Item")
        row = self.table.get_item(Key={"pk": pk, "sk": f"G#{t['gid']}"}, ConsistentRead=True).get("Item")
        if not meta or not row:
            return None
        return Wedding.from_dict(meta["data"]), Guest.from_dict(row["data"]), int(row["v"])

    def by_share(self, share: str) -> tuple[Wedding, list[Guest]] | None:
        s = self.table.get_item(Key={"pk": f"S#{share}", "sk": "S"}).get("Item")
        return self.load(s["wid"]) if s else None

    def meta(self, wid: str) -> tuple[Wedding, int] | None:
        row = self.table.get_item(Key={"pk": f"W#{wid}", "sk": "META"}, ConsistentRead=True).get("Item")
        return (Wedding.from_dict(row["data"]), int(row["ttl"])) if row else None

    def guest(self, wid: str, gid: str) -> tuple[Guest, int] | None:
        row = self.table.get_item(Key={"pk": f"W#{wid}", "sk": f"G#{gid}"}, ConsistentRead=True).get("Item")
        return (Guest.from_dict(row["data"]), int(row["v"])) if row else None

    def save_rates(self, wedding: Wedding) -> None:
        self.table.update_item(Key={"pk": f"W#{wedding.id}", "sk": "META"}, UpdateExpression="SET #d.rates = :r",
                               ExpressionAttributeNames={"#d": "data"}, ExpressionAttributeValues={":r": wedding.rates})

    def add_guest(self, wid: str, g: Guest, ttl: int) -> None:
        with self.table.batch_writer() as b:
            b.put_item(Item={"pk": f"W#{wid}", "sk": f"G#{g.id}", "ttl": ttl, "v": 0, "data": _clean(g.to_dict())})
            b.put_item(Item={"pk": f"T#{g.token}", "sk": "T", "ttl": ttl, "wid": wid, "gid": g.id})

    def save_guest(self, wid: str, guest: Guest, version: int) -> None:
        from botocore.exceptions import ClientError
        try:
            self.table.update_item(
                Key={"pk": f"W#{wid}", "sk": f"G#{guest.id}"},
                UpdateExpression="SET #d = :d, v = :n", ConditionExpression="v = :v",
                ExpressionAttributeNames={"#d": "data"},
                ExpressionAttributeValues={":d": _clean(guest.to_dict()), ":n": version + 1, ":v": version})
        except ClientError as e:
            if e.response["Error"]["Code"] == "ConditionalCheckFailedException":
                raise Conflict from e
            raise
