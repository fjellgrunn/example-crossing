# Copy Fjell Items between PostgreSQL and MongoDB

This Python application maps 27 Items to six PostgreSQL tables, writes them to MongoDB and reconstructs the tables in a second PostgreSQL session. It compares the original keys, field values, references and query results with each copy.

The sample uses a three-column registration key. Its tests detect two independent mistakes. Joining on the local ID alone returns 12 rows instead of six. Substituting a different valid reference returns six rows but changes which player owns an appearance.

[Online example](https://getfjell.com/example-crossing.html) · [Run locally](#run-the-exercise) · [Tables](tables.sql) · [SQL query](report.sql) · [Expected output](fixtures/expected.json) · [Checks](docs/playbooks.md) · [Agent instructions](AGENTS.md)

## Run the exercise

Use a disposable development machine with Python 3.11–3.14, Bash, Git and a local Docker daemon for Linux containers. Allow room for two images and two running containers. From this checkout run the following.

```sh
python3 -m venv .venv
. .venv/bin/activate
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python -m pip check
./lab.sh
./lab.sh check
./lab.sh json > receipt.json
```

`lab.sh` starts PostgreSQL 17 and MongoDB 8 on random loopback ports. It generates a temporary password, uses memory-backed database volumes and stops the containers on exit. The lab takes no connection string or uploaded data. The first install and image pulls need the network. To test only the fixture mapping, run `python -m pytest -q -k 'local or all_six or registration or type_loss'` without Docker.

<a id="follow-the-transfer"></a>

## Mapping and recovery steps

| Step | What happens | Evidence |
| --- | --- | --- |
| 1. Identify | An independent team and player have primary keys. A season belongs to a team. A registration belongs to the season. An appearance belongs to the match and references the historical registration. | [Domain](fixtures/cup.json) and [fixture](fixtures/cup-items.json) |
| 2. Normalize | The application writes team, player, season, registration, match and appearance rows. It reconstructs every key from columns. Only the event envelope uses JSONB. | [SQL definitions](tables.sql) and [mapping code](crossing.py) |
| 3. Copy | Fjell’s MongoDB adapter stores the native Item with scope, token and parent metadata. The program stops after five inserts, starts again, matches those five and creates 22. It refuses to replace a conflicting value. | [Storage codec](https://github.com/fjellgrunn/python-store-codec) and [MongoDB](https://github.com/fjellgrunn/python-lib-mongodb) |
| 4. Verify rollback | The import substitutes Summit’s registration zero for Harbor’s. It remains a valid reference and preserves 27 distinct keys. The comparison fails. A PostgreSQL savepoint returns all six tables to zero rows. | [Rollback and retry tests](tests/test_crossing.py) |
| 5. Restore | The valid import builds new rows from the documents, checks the full Items, evaluates the match in SQL and compares it with the application’s answer. | [Reviewed result](fixtures/expected.json) |

## Read the result

Join each appearance to its registration using all three columns. Each of the six appearances must match exactly one registration. The report then attributes two goals to Harbor and one to Summit.

```sql
JOIN pg_temp.registrations AS r
  ON (a.club, a.season, a.registration_no) = (r.club, r.season, r.registration_no)
```

Try the [deliberately incomplete join](short-join.sql). It matches each appearance twice. There are twelve rows, even though **every stored Item is correct**. The reference substitution above demonstrates a second failure. There can be six rows and all 27 keys, yet the scorer can still be wrong. Verify the records and the query result independently.

The JSON receipt has equal digests for the fixture, first SQL read, MongoDB read and final SQL read. Each digest covers sorted storage envelopes, each followed by a newline, encoded as UTF-8. The receipt also includes one sample registration in both layouts and the query results. MongoDB’s generated per-write value is omitted. The receipt contains synthetic names. Use the [storage reference](https://getfjell.com/architecture.html) for other storage and UI examples.

<a id="where-the-guarantee-ends"></a>

## Transaction scope

This is a fixed, single-writer teaching example using Python, Fjell’s checked Item representation and an explicit SQL mapping. It does not infer schemas, stream live changes or coordinate one transaction across databases. Events preserve their exact JSON values. Dates in the example use UTC text. A system using SQL timestamps must choose and test its precision and zone.

Keep the original store authoritative during a real migration. Use isolated staging, separate permission checks, a stable input version and verified recovery procedures. The sample’s PostgreSQL savepoint cannot undo MongoDB writes. Never run this exercise against an existing database.

[Apache 2.0](LICENSE) · [CI](.github/workflows/check.yml)
