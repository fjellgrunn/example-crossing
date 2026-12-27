# Verify a database migration

## Detect duplicate rows from a partial join

1. Compare `matches` and `shortJoin` in [expected.json](../fixtures/expected.json). Find appearance zero. Both Mina and Eli are valid players with a registration zero.
2. Read [short-join.sql](../short-join.sql). Verify that the incomplete predicate joins on one column. Run `./lab.sh test` with the setup in the [README](../README.md). The test substitutes the short query into the reader and requires a failure **before copying**.
3. Check [report.sql](../report.sql). Join all three columns of the registration reference. Do not join by shirt or current club. Expect six rows and three goals.

## Detect an incorrect reference with the same row count

1. Compare the PostgreSQL primary key with the nearest-first document locations for Harbor registration zero. Follow the player reference.
2. In `wrong_registration`, appearance zero now points to an existing registration for Summit. The database still accepts 27 records and returns six appearances. The Item comparison rejects the changed reference.
3. Require zero rows after the savepoint rollback. Reimport the checked MongoDB edition and compare every key, body, digest and match result. Observe that MongoDB uses its own scope and lifetime.

## Retry after five successful inserts

Replay `./lab.sh check`. Each replay tries a create first. Only an explicit duplicate followed by an equal full record counts as a match. Expect five matches and 22 fresh writes. The conflicting-copy test deliberately changes a shirt before replay. Require a mismatch and confirm the destination still has the edited value.

A failed copy may have already staged other records. This example owns a unique, unpublished collection and drops it on exit. For a real system, preserve the conflict and reconcile the two versions under an authorized recovery plan. Never discard a customer's changes to make a checksum match.

## Investigate a receipt mismatch

First reproduce from the tagged revision. Compare the original, SQL, document and restored digests in order. Check which stage first differs. Compare typed identities and references, event timestamps, nulls and field values. Finally compare the full query result. Verify that a truncated page cannot pass as a complete result. Document the missing evidence separately from the results observed.
