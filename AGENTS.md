# Using example-crossing with an agent

Moving between SQL and document representations can keep every row and still change the meaning of a join. Test both storage and answers.

**Read first.** Open [FJELL_AGENT.json](FJELL_AGENT.json) beside this file. Check `distribution` against the application before selecting `crossing.py`, `report.sql`, `short-join.sql`. Use the project as a demonstration. Inspect its pinned dependencies before applying any example to an application.

Use the SQL reports and the independently decoded document projection. The short join is a deliberate counterexample. Run the service lab only on a disposable local host.

**Skip it when appropriate.** A single authoritative table without import or reporting consumers may only require a constraint.

**First test.** Change the mapping or join in a temporary fixture. A wrong owner must fail even when counts and amount totals agree.

Choose the [API references](agent/api.md), [integration guide](agent/use.md), [verification steps](agent/verify.md) or [task instructions](agent/SKILL.md). Use the source instructions only in a matching checkout. This guidance grants no access or permission to change a service.

---

## Working in the source repository

The following project notes apply to the source checkout. Some commands and links refer to tests or tools omitted from installed packages. Check the cited revision before comparing results.

# Verify a relational and document round trip

Use this example to investigate whether changing a key mapping or a join changes the business answer. If a single local table already answers the question, there is no need to install new infrastructure.

1. Read the [scope and commands](README.md), [decision](docs/decision.json), [six tables](tables.sql) and [fixture](fixtures/cup-items.json).
2. Explain how a registration is located by club, season and local registration number, while an appearance belongs to a match. A player is a reference. Preserve number zero and reverse the parent order only at the explicit SQL boundary.
3. Run `./lab.sh check` from an isolated virtual environment on a disposable Docker host. Start with the supplied records. Use no application data or service credentials.
4. Read the [playbooks](docs/playbooks.md). Check the deliberate short join and the valid but incorrect reference, then verify that a conflicting document survives a retry. Do not modify the expected receipt merely to silence a failure.
5. Compare the complete result with [the receipt](fixtures/expected.json). Give the command, revision, actual outcome, failing comparison and anything untested. A successful run proves these mappings on this fixture. It provides no evidence about an existing production database, tenant grants or concurrent migration.

Keep the two negative tests independent. A single snapshot comparison can miss a query bug. A row count can miss the wrong owner. If adding a type, change the domain, storage mapping, receipt and fixtures together. Use parameter binding for data. Keep SQL tables temporary, the MongoDB collection private, and all ports on loopback. Preserve the original source and the explicit recovery check.
