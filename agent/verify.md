# Verify example-crossing

## Reproduce from source

[Baseline 1c582780956f](https://github.com/fjellgrunn/example-crossing/tree/1c582780956f10150c80ed210606f425bb8afe2b) · [Evidence file](https://github.com/fjellgrunn/example-crossing/blob/1c582780956f10150c80ed210606f425bb8afe2b/tests/test_crossing.py)

Run source checks only from a clean, trusted checkout. An installed package may omit the test suite. Read the test file, fixtures, hooks and service requirements before running any commands. Installation may download dependencies and execute project build steps.

Read lab.sh first. This starts and removes disposable services. Run only with explicit permission on an isolated Docker host.

```sh
./lab.sh check
```

## Test the consumer separately

The following is a proposed application exercise. The linked source check covers one part of the problem. It cannot certify the consuming application.

1. Use the isolated lab to compare canonical records and query results independently, including an interrupted move and a retry.
2. **Observe success.** Both answers match when keys and relationship rules are preserved. A matching retry adds no duplicate.
3. **Break one assumption.** Change the mapping or join in a temporary fixture. A wrong owner must fail even when counts and amount totals agree.
4. **Check the boundary.** The lab controls disposable local services. It supplies no credentials, cutover plan or authorization for a live transfer.

Start with an assertion that fails for the intended reason. A missing tool, permission failure or skipped case cannot serve as that failure. Restore the correct implementation, repeat both checks and keep the failing fixture in the suite.

## Handoff

Report source and destination counts, the first changed answer and the recovery observation.

Record the revision, runtime, command, exit status and skipped services. Separate the observed baseline, the observed application result and what remains unverified. Stop when the version or surface differs from the one reviewed. Request an updated source reference before proceeding.

[Integration](use.md) · [Machine contract](../FJELL_AGENT.json)
