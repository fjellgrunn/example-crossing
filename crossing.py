"""A closed match fixture, reconstructed from two databases and checked both ways."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
from collections import Counter
from contextlib import contextmanager
from pathlib import Path
from uuid import uuid4

import psycopg
from fjell_core import Duplicate
from fjell_lib_mongodb import MongoStore
from fjell_store_codec import StoreCodec
from fjell_types import Item, Key, loads
from psycopg import sql
from psycopg.types.json import Jsonb
from pymongo import MongoClient

ROOT = Path(__file__).resolve().parent
FIXTURES = ROOT / "fixtures"
CODEC = StoreCodec(json.loads((FIXTURES / "cup.json").read_text()), "cup")
MATCH = Key("match", "m42")
TABLES = {
    "team": "teams",
    "player": "players",
    "season": "seasons",
    "registration": "registrations",
    "match": "matches",
    "appearance": "appearances",
}
REPORT = (ROOT / "report.sql").read_text()
COLUMNS = ("appearance_no", "club", "registration_no", "name", "shirt", "goals")


class Mismatch(ValueError):
    """A well-formed transfer can still have the wrong contents or outcome."""


class ChangedItem(Mismatch):
    """Keys agree but one or more values differ."""


def original():
    return CODEC.snapshot(loads((FIXTURES / "cup-items.json").read_text()))


def index(items):
    return {row.key: row for row in CODEC.snapshot(items)}


def digest(items):
    # The body includes the storage scope. Compare canonical Item values, not BSON order.
    lines = sorted(CODEC.pack(row).body for row in index(items).values())
    return hashlib.sha256(("\n".join(lines) + "\n").encode()).hexdigest()


def address(registration: Key):
    season, team = registration.loc
    return team.lk, season.lk, registration.pk


def registration_key(club, season, number):
    return Key("team", club).child("season", season).child("registration", number)


def to_row(item: Item):
    value = CODEC.pack(item).item.to_dict()
    key = item.key
    events = value["events"]
    if key.kt in {"team", "player"}:
        return key.pk, value["name"], events
    if key.kt == "season":
        return key.loc[0].lk, key.pk, value["division"], events
    if key.kt == "registration":
        return (
            *address(key),
            item.reference("player").pk,
            value["shirt"],
            value["position"],
            value["start"],
            value["end"],
            events,
        )
    if key.kt == "match":
        return (
            key.pk,
            item.reference("home").pk,
            item.reference("away").pk,
            value["kickoff"],
            events,
        )
    return (
        key.loc[0].lk,
        key.pk,
        *address(item.reference("registration")),
        value["shirt"],
        value["goals"],
        events,
    )


def link(key):
    return {"key": key.to_dict()}


def from_row(kind, row):
    if kind in {"team", "player"}:
        pk, name, events = row
        key = Key(kind, pk)
        fields = {"name": name}
    elif kind == "season":
        club, season, division, events = row
        key = Key("team", club).child("season", season)
        fields = {"division": division}
    elif kind == "registration":
        club, season, no, player, shirt, position, start, end, events = row
        key = registration_key(club, season, no)
        fields = {
            "shirt": shirt,
            "position": position,
            "start": start,
            "end": end,
            "refs": {"player": link(Key("player", player))},
        }
    elif kind == "match":
        pk, home, away, kickoff, events = row
        key = Key("match", pk)
        fields = {
            "kickoff": kickoff,
            "refs": {"home": link(Key("team", home)), "away": link(Key("team", away))},
        }
    elif kind == "appearance":
        game, no, club, season, registration, shirt, goals, events = row
        key = Key("match", game).child("appearance", no)
        fields = {
            "shirt": shirt,
            "goals": goals,
            "refs": {"registration": link(registration_key(club, season, registration))},
        }
    else:
        raise ValueError("unknown table")
    item = Item({"key": key.to_dict(), "events": events, **fields})
    return CODEC.pack(item).item


def answer(items):
    records = index(items)
    result = []
    for key, worn in records.items():
        if key.kt != "appearance" or key.parent() != MATCH:
            continue
        registration = records[worn.reference("registration")]
        person = records[registration.reference("player")]
        club, _, no = address(registration.key)
        line = worn.to_dict()
        result.append(
            (key.pk, club, no, person.to_dict()["name"], line["shirt"], line["goals"])
        )
    return sorted(result)


def verify(expected, actual):
    left, right = index(expected), index(actual)
    if left.keys() != right.keys():
        raise Mismatch("different keys")
    if left != right:
        raise ChangedItem("a complete Item changed")
    if digest(left.values()) != digest(right.values()):
        raise Mismatch("different canonical snapshots")


def wrong_registration(items):
    # Same number and season, valid foreign key, different player.
    key = MATCH.child("appearance", 0)
    other = registration_key("summit", "2026", 0)
    return [
        r.with_fields(refs={"registration": link(other)}) if r.key == key else r for r in items
    ]


def port(value):
    match = re.fullmatch(r"127\.0\.0\.1:([0-9]{1,5})", value)
    if not match or not 0 < int(match[1]) < 65536:
        raise ValueError("Use the disposable loopback services from lab.sh")
    return int(match[1])


@contextmanager
def database():
    with (
        psycopg.connect(
            host="127.0.0.1",
            hostaddr="127.0.0.1",
            port=port(os.environ["FJELL_CROSSING_PG"]),
            dbname="fjell_crossing",
            user="postgres",
            password=os.environ["POSTGRES_PASSWORD"],
            sslmode="disable",
            options="-csearch_path=pg_temp",
            connect_timeout=6,
            autocommit=True,
        ) as conn,
        conn.transaction(),
    ):
        conn.execute((ROOT / "tables.sql").read_text())
        yield conn


def insert(conn, items):
    checked = CODEC.snapshot(items)
    with conn.cursor() as cur:
        for kind, table in TABLES.items():
            rows = [to_row(item) for item in checked if item.key.kt == kind]
            if not rows:
                continue
            bind = sql.SQL(",").join(sql.Placeholder() for _ in rows[0])
            command = sql.SQL("INSERT INTO pg_temp.{} VALUES ({})").format(
                sql.Identifier(table), bind
            )
            cur.executemany(command, [(*values, Jsonb(events)) for *values, events in rows])


def reopen(conn):
    rows = []
    for kind, table in TABLES.items():
        query = sql.SQL("SELECT * FROM pg_temp.{}").format(sql.Identifier(table))
        rows.extend(from_row(kind, r) for r in conn.execute(query).fetchall())
    return sorted(CODEC.snapshot(rows), key=lambda r: r.key.token())


def query(conn, *, short=False):
    # Deliberate counterexample in a SELECT over the private fixture.
    command = (ROOT / "short-join.sql").read_text() if short else REPORT
    return conn.execute(command, (MATCH.pk,)).fetchall()


@contextmanager
def documents():
    number = port(os.environ["FJELL_CROSSING_MONGO"])
    with MongoClient(
        "127.0.0.1", number, directConnection=True, serverSelectionTimeoutMS=5000
    ) as client:
        db = client.fjell_test
        col = db.create_collection("crossing_" + uuid4().hex)
        try:
            store = MongoStore(col, CODEC)
            store.initialize()
            yield store, col
        finally:
            col.drop()


def copy(rows, store):
    # The sender is a single frozen edition. A duplicate alone proves nothing.
    created = matched = 0
    for item in rows:
        try:
            store.create(item)
            created += 1
        except Duplicate:
            if store.get(item.key) != item:
                raise Mismatch("destination contains another value") from None
            matched += 1
    return created, matched


def read_documents(expected, store, col):
    if col.count_documents({}) != len(expected):
        raise Mismatch("unexpected document count")
    result = []
    for key in index(expected):
        row = store.get(key)
        if row is None:
            raise Mismatch("expected document missing")
        result.append(row)
    verify(expected, result)
    return result


def as_records(rows):
    return [dict(zip(COLUMNS, row, strict=True)) for row in rows]


def trial():
    fixture = original()
    with database() as source:
        insert(source, fixture)
        sent = reopen(source)
        verify(fixture, sent)
        expected = answer(fixture)
        if query(source) != expected:
            raise Mismatch("source query disagrees with the application")
        short = query(source, short=True)
        if len(short) != 2 * len(expected):
            raise Mismatch("the deliberate short join did not fan out")
    with documents() as (store, col):
        # Simulate a stop after five writes and a restart from the beginning.
        first, _ = copy(sent[:5], store)
        created, matched = copy(sent, store)
        received = read_documents(sent, store, col)
        owner = Key("team", "harbor").child("season", "2026")
        members = store.children("registration", owner)
        if {r.key for r in members} != {r.key for r in sent if r.key.parent() == owner}:
            raise Mismatch("wrong roster")
        demo = registration_key("harbor", "2026", 0)
        doc = col.find_one({"_id": CODEC.address(demo)})
        # The driver's generation changes on each run. It never leaves this lab.
        excerpt = {k: doc[k] for k in ("_id", "kind", "owner", "token", "space", "item")}
    with database() as target:
        try:
            # A nested transaction creates a savepoint in this session.
            with target.transaction():
                insert(target, wrong_registration(received))
                attempted = reopen(target)
                mistaken = query(target)
                verify(sent, attempted)
        except ChangedItem:
            pass
        else:
            raise Mismatch("accepted a valid key for the wrong player")
        left = len(reopen(target))
        if left or mistaken[0][3] == expected[0][3]:
            raise Mismatch("invalid rollback or ineffective counterexample")
        with target.transaction():
            insert(target, received)
            restored = reopen(target)
            verify(sent, restored)
            actual = query(target)
            if actual != expected or answer(received) != expected:
                raise Mismatch("the match report changed")
            key_row = target.execute(
                "SELECT * FROM pg_temp.registrations WHERE club=%s AND season=%s AND registration_no=%s",
                address(demo),
            ).fetchone()
    return {
        "format": "fjell.crossing/1",
        "counts": dict(Counter(r.key.kt for r in restored)),
        "digests": {
            "original": digest(fixture),
            "postgres": digest(sent),
            "mongo": digest(received),
            "restored": digest(restored),
        },
        "copy": {
            "beforeStop": first,
            "createdOnRetry": created,
            "matchedOnRetry": matched,
        },
        "rejected": {
            "rows": len(attempted),
            "before": expected[0][3],
            "after": mistaken[0][3],
            "rowsAfterRollback": left,
        },
        "registration": {
            "sql": dict(
                zip(
                    (
                        "club",
                        "season",
                        "registration_no",
                        "player",
                        "shirt",
                        "position",
                        "starts",
                        "ends",
                        "events",
                    ),
                    key_row,
                    strict=True,
                )
            ),
            "document": excerpt,
        },
        "matches": as_records(actual),
        "shortJoin": as_records(short),
    }


def main(argv=None):
    args = argparse.ArgumentParser(description=__doc__)
    group = args.add_mutually_exclusive_group()
    group.add_argument("--json", action="store_true")
    group.add_argument("--check", action="store_true")
    options = args.parse_args(argv)
    data = trial()
    if options.json:
        print(json.dumps(data, indent=2, sort_keys=True))
        return
    if options.check and data != json.loads((FIXTURES / "expected.json").read_text()):
        raise SystemExit("The result differs from the reviewed receipt")
    print("PostgreSQL → MongoDB → PostgreSQL")
    print(sum(data["counts"].values()), "Items. All four snapshots agree.")
    print(
        len(data["matches"]),
        "appearances.",
        len(data["shortJoin"]),
        "with the incomplete join.",
    )
    print("Restarted copy:", data["copy"])
    print("Rolled back:", data["rejected"])
    for row in data["matches"]:
        if row["goals"]:
            print(row["club"], row["name"], row["goals"])


if __name__ == "__main__":
    main()
