import json
from pathlib import Path

import psycopg
import pytest

import crossing as c


def test_local_coordinates_only():
    assert c.port("127.0.0.1:45491") == 45491
    for bad in (
        "outside:27017",
        "[::]:321",
        "0.0.0.0:1",
        "127.0.0.1:65536",
        "127.0.0.1:0",
        "mongodb://localhost/",
        "",
    ):
        with pytest.raises(ValueError):
            c.port(bad)


def test_roundtrip_all_six_kinds():
    for item in c.original():
        assert c.from_row(item.key.kt, c.to_row(item)) == item


def test_valid_but_wrong_registration_does_not_pass():
    rows = c.original()
    original = c.index(rows)
    changed = c.wrong_registration(rows)
    assert c.index(changed).keys() == original.keys()
    assert len(c.index(changed)) == len(rows) == 27
    assert c.answer(changed)[0][3] == "Eli Nord"
    assert c.answer(rows)[0][3] == "Mina Solberg"
    with pytest.raises(c.Mismatch, match="changed"):
        c.verify(rows, changed)


def test_guard_against_type_loss_and_misplaced_rows():
    values = c.original()
    item = next(r for r in values if r.key.kt == "registration")
    row = c.to_row(item)
    assert row[:3] == ("harbor", "2026", 0) and row[7] is None
    with pytest.raises(ValueError):
        c.from_row("registration", (*row[:2], "0", *row[3:]))
    with pytest.raises(ValueError):
        c.index(values + [item])
    with pytest.raises(ValueError):
        c.index([r for r in values if r != item])
    with pytest.raises(c.Mismatch, match="keys"):
        c.verify(values, [r for r in values if r.key.kt != "appearance"])


def test_verified_trial_uses_real_drivers():
    result = c.trial()
    assert result["format"] == "fjell.crossing/1"
    assert result["copy"] == {
        "beforeStop": 5,
        "createdOnRetry": 22,
        "matchedOnRetry": 5,
    }
    assert result["counts"] == {
        "team": 2,
        "season": 2,
        "player": 8,
        "registration": 8,
        "match": 1,
        "appearance": 6,
    }
    assert len(set(result["digests"].values())) == 1
    assert result["rejected"] == {
        "rows": 27,
        "before": "Mina Solberg",
        "after": "Eli Nord",
        "rowsAfterRollback": 0,
    }
    assert (
        result["matches"][0]["registration_no"] == result["matches"][3]["registration_no"] == 0
    )
    assert result["matches"][0]["shirt"] == result["matches"][3]["shirt"] == 7
    assert len(result["matches"]) == 6
    assert len(result["shortJoin"]) == 12
    assert result["matches"][0]["club"] == "harbor" and result["matches"][3]["club"] == "summit"
    assert result["matches"][0]["name"] == "Mina Solberg"
    assert result["matches"][3]["name"] == "Eli Nord"
    assert result == json.loads(
        (Path(__file__).parents[1] / "fixtures/expected.json").read_text()
    )


def test_copy_refuses_a_changed_document_on_retry():
    rows = c.original()
    with c.documents() as (store, col):
        assert c.copy(rows, store) == (27, 0)
        assert c.copy(rows, store) == (0, 27)
        other = next(r for r in rows if r.key.kt == "registration")
        edited = other.with_fields(shirt=39)
        store.replace(other, edited)
        with pytest.raises(c.Mismatch, match="destination"):
            c.copy(rows, store)
        assert store.get(other.key) == edited
        assert col.count_documents({}) == 27
        with pytest.raises(c.Mismatch, match="changed"):
            c.read_documents(rows, store, col)


def test_incomplete_and_unexpected_documents_fail_closed():
    rows = c.original()
    with c.documents() as (store, col):
        c.copy(rows[:-1], store)
        with pytest.raises(c.Mismatch, match="count"):
            c.read_documents(rows, store, col)
        col.insert_one({"_id": "unexpected"})
        with pytest.raises(c.Mismatch, match="missing"):
            c.read_documents(rows, store, col)
        store.create(rows[-1])
        with pytest.raises(c.Mismatch, match="count"):
            c.read_documents(rows, store, col)


def test_composite_constraint_and_savepoint():
    rows = c.original()
    with c.database() as db:
        c.insert(db, rows)
        with pytest.raises(psycopg.errors.UniqueViolation), db.transaction():
            c.insert(db, rows)
        with pytest.raises(psycopg.errors.ForeignKeyViolation), db.transaction():
            db.execute("UPDATE pg_temp.appearances SET season='1998' WHERE appearance_no=0")
        c.verify(rows, c.reopen(db))
        assert c.query(db) == c.answer(rows)
        assert len(c.query(db, short=True)) == 12


def test_unrecognized_record_kind_and_empty_staging_area():
    with pytest.raises(ValueError, match="unknown table"):
        c.from_row("different-schema", ())
    with c.database() as db:
        c.insert(db, [])
        assert c.reopen(db) == []


def test_unexpected_document_location_is_refused():
    rows = c.original()
    record = next(r for r in rows if r.key.kt == "registration")
    with c.documents() as (store, col):
        c.copy(rows, store)
        other = c.registration_key("summit", "2026", 0)
        result = col.update_one(
            {"_id": c.CODEC.address(record.key)}, {"$set": {"owner": other.parent().token()}}
        )
        assert result.modified_count == 1
        with pytest.raises(ValueError, match="inconsistent document"):
            c.read_documents(rows, store, col)


def test_expected_receipt_and_text_output(capsys):
    c.main(["--json"])
    report = json.loads(capsys.readouterr().out)
    assert report == json.loads((c.FIXTURES / "expected.json").read_text())
    c.main(["--check"])
    text = capsys.readouterr().out
    assert "27 Items" in text
    assert "6 appearances. 12 with the incomplete join." in text
    assert "harbor Mina Solberg 1" in text
    assert "summit Eli Nord 1" in text
    assert "postgres_password" not in text.lower()


def test_unverified_receipt_never_passes(monkeypatch):
    monkeypatch.setattr(c, "trial", lambda: {"format": "unverified"})
    with pytest.raises(SystemExit, match="differs from the reviewed receipt"):
        c.main(["--check"])


def test_sql_with_incomplete_join_is_caught_before_copy(monkeypatch):
    monkeypatch.setattr(c, "REPORT", (c.ROOT / "short-join.sql").read_text())
    with pytest.raises(c.Mismatch, match="source query disagrees"):
        c.trial()


def test_truncated_roster_cannot_confirm_restore(monkeypatch):
    # Exercise the real child index with a caller's mistaken page size.
    original = c.MongoStore.children

    def first_page(store, kind, owner):
        return original(store, kind, owner, limit=2)

    monkeypatch.setattr(c.MongoStore, "children", first_page)
    with pytest.raises(c.Mismatch, match="wrong roster"):
        c.trial()


def test_a_missing_result_row_is_caught_after_restore(monkeypatch):
    actual_query = c.query

    def paginated(conn, *, short=False):
        rows = actual_query(conn, short=short)
        # Simulate a caller truncating the result on the destination connection only.
        if not sessions:
            sessions.append(conn)
        if conn is not sessions[0] and not short:
            return rows[:5]
        return rows

    sessions = []
    monkeypatch.setattr(c, "query", paginated)
    with pytest.raises(c.Mismatch, match="match report changed"):
        c.trial()
