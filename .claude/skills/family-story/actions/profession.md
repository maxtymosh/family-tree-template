# Record an occupation

Read the existing person_professions, profession_sources and person_sources rows first.
Confirm that the occupation belongs to this person and the cited source is linked to them.
Use the next free profession_id and display_order. Create private/work.json with real values:

```json
{"person_professions":[{"profession_id":1,"person_id":"P-0002","display_order":0,
 "tag":"Учителька","summary":"Працювала в школі.","narrative":"Сестра згадувала, як Ганна вчила дітей."}],
 "profession_sources":[{"profession_id":1,"source_id":"A-0001"}]}
```

Run `python3 scripts/family.py apply private/work.json` once. Check the card, narrative and footnote.
