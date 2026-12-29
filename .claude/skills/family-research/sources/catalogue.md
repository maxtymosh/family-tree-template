# Local family records

## Identity
Use the current user's private/family-tree.sqlite and only the material they supplied for this task.
The file data/family.json is a fictional example. Keep it separate.

## Access
Use Python 3.9 or later from the template root. Run `python3 scripts/family.py list`.
For detailed reads use Python sqlite3 with `file:private/family-tree.sqlite?mode=ro` and uri=True.
Bind values as parameters. Work with one selected family at a time.

## Retrieve
Read prior search_log and archive_assessments for the selected ID. Compare date, place, relatives and archival reference. Check for a repeated citation.
Look up stable person_id and source_id values. Request clarification for ambiguous identities.

## Store
Use the family.py commands in the selected action. Preserve original spellings, uncertainty,
source IDs and prior records. Keep any batch input in private/ and validate before applying.

## Consumers
The [local result](../outputs/result.md) depends on stable IDs, not array offsets.

## Verify
Verify that a possible match is absent from confirmedArchives. Check the actual scope and limitations on a negative search.

## Failure
If the database is absent, start only on an explicit creation request.
If material is missing, explain which fact remains open. Never fill gaps with a guess.
