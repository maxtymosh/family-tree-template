# Preserve conflicting evidence

Check the exact relationship ID and a source ID that actually conflicts with it.
A namesake alone is insufficient. Check relationship_claims for the corresponding claim.
Prepare private/conflict.json using this example, replacing all IDs:

```json
{"relationship_sources":[{"relationship_id":"R-0001","source_id":"A-0002","role":"contradiction"}],
 "claim_sources":[{"claim_id":"C-0001","source_id":"A-0002","role":"contradiction"}]}
```

Apply once with `python3 scripts/family.py apply private/conflict.json`. Keep earlier support
and verify both citations on the edge. The strict path must exclude the disputed link.
