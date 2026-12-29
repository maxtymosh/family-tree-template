# Local family database

Run commands in the template root with Python 3.9+ and SQLite 3.24+. The Python standard library is sufficient. The wizard and CLI use the same database. Use one editor at a time. Real names typed on a command line may remain in shell history.

## Try a new tree

Start once in an unused copy. The sequence below uses fictional people.

```sh
python3 scripts/family.py init --name "Марта"
python3 scripts/family.py add "Ганна" --as mother --to P-0001 --source "Розповідь Ліди"
python3 scripts/family.py add "Іван" --as father --to P-0002 --source "Лист Ганни" --uncertain
python3 scripts/family.py list
python3 scripts/family.py path P-0001 P-0003
python3 scripts/family.py path P-0001 P-0003 --strict
python3 scripts/family.py check
```

The first path runs through Ганна. The second excludes the tentative link.
Open `private/viewer/index.html`. Every successful edit refreshes it.
To experiment with the ten fictional people instead, run `python3 scripts/family.py init --demo` in a fresh project. Neither command overwrites an existing database.

## People and relationships

- `add` creates a new person relative to an existing ID. Roles are mother, father, child, spouse, sibling and stepparent. The first two establish a branch at the root. Descendants of a branch inherit its side by default. Override with `--branch m`, `f` or `self`.
- For two existing people, use `python3 scripts/family.py link P-0002 parent P-0001 --source "Лист"` only if the edge is missing. Parent or stepparent comes first. Sibling and spouse links are symmetric. Use other for a recorded association that fits none of these categories.
- `python3 scripts/family.py edit P-0002 --born 1954 --alias "Ганнуся" --place "Львів" --source "Лист"` updates supplied fields and records a claim. Other fields include --name, --died, --notes and --status living, deceased or unknown. Preserve ambiguous dates as text.
- `path` returns a shortest recorded chain. A question mark marks uncertainty. Strict mode skips disputed, unresolved and hypothetical edges. Marriage and household links can still appear. Single-source evidence can be mistaken.
- `python3 scripts/family.py --help` lists commands. Append --help to any command for its arguments.

## What the tables connect

The [schema](../data/schema.sql) defines the keys and constraints. Use stable IDs in the database. The viewer uses a key per person and resolves citation indexes afresh on every build.

| Question | Tables and joins |
| --- | --- |
| Who belongs to the tree? | `people.person_id` is the persistent identity. One viewer_key is root. `relationships.person_a_id` and `person_b_id` both reference people. |
| Why believe a link? | `relationship_claims` joins relationships to `claims`. `claim_subjects` lists the people a claim concerns. `claim_sources` and `relationship_sources` preserve support and contradiction separately. |
| Are the sources independent? | `sources.independence_group`, `claim_groups` and `relationship_groups` refer to `evidence_groups`. Reuse --group on memory and finding for copies of one account. |
| What appears on a card? | `person_events` holds birth and death dates. `person_card_facts` ties each fact to a claim about the same person. The viewer requires a supported, accepted claim for those facts. |
| Who said it? | `person_sources` links people to sources. `source_contributors` names the speaker. `interview_moments` locates a supported claim in seconds. |
| Where did the story come from? | `paragraphs` and `paragraph_sources` cite each passage. `person_professions` and `profession_sources` cite occupations. |
| Which records have been checked? | `archive_assessments` distinguishes identified people, possible matches and context per source. `search_log` preserves actual search coverage and gaps. |
| Where did people live? | `map_events` joins people to `map_places`. `map_event_sources` cites each event. A text place alone has no coordinates. |
| Who appears in a picture? | `family_photos` links to a source. `photo_people` identifies subjects. `photo_sides` stores front and back file metadata. `photo_video_frames` links a still to its source video and timestamp. |
| Which branch is this? | `chart_lineage_anchors` connects people to `chart_lineages`. Each anchor must be on its group's side. |

## Memories and archives

Continue the new-tree example. Use the actual IDs from list if your sequence differs.

```sh
python3 scripts/family.py memory P-0001 --narrator P-0002 --title "Спогад Ганни" --text "Марта вчилася у Львові."
python3 scripts/family.py story P-0001 "За словами мами, Марта вчилася у Львові." --sources A-0003
python3 scripts/family.py finding P-0003 --title "Книга" --reference "арк. 7" --text "Іван" --reason "Збігається лише ім’я"
python3 scripts/family.py log P-0003 --title "Книга" --query "Іван" --scope "арк. 1–6" --status partial --result "Без збігів" --limit "Далі не перевірено"
```

Use --section on story for a chapter. A finding is a possible match unless explicitly marked --identified with a reason. The CLI records supplied evidence. It does not query archives or verify a person's identity automatically.

## Photos and map events

Copy a JPEG, PNG or WebP into `private/viewer/media/`. Provide its pixel dimensions. Use two scans of equal dimensions with --back, or supply separate side records via apply. Originals also serve as previews by default.

```sh
python3 scripts/family.py photo P-0001 P-0002 --front media/family.jpg --size 1200 800 --title "Родинне фото"
```

For structured additions, save this example as `private/places.json` in the new tree. Use free IDs and an actual coordinate reference for your data. The sample coordinates are approximate.

```json
{
  "map_places": [{"place_id":1,"label":"Львів","latitude":49.84,"longitude":24.03,"precision":"locality","reference":"Fictional example"}],
  "map_events": [{"event_id":1,"person_id":"P-0001","place_id":1,"kind":"study","period":"Роки навчання","duration":"unknown","certainty":"reported","note":"Зі слів матері"}],
  "map_event_sources": [{"event_id":1,"source_id":"A-0003"}]
}
```

Run `python3 scripts/family.py apply private/places.json`. Each batch inserts rows in file order in one transaction. Put dependencies first. Invalid foreign keys, duplicate relationships or a parent cycle roll back the batch. Inspect unfamiliar input first.

A timed passage uses the same command with another file. Replace the IDs and time below with a verified recording linked to that person. A video source uses type family-video-interview, a relative media/ path ending in .mp4 in source_url_or_path and its transcript in transcription.

```json
{
  "paragraphs": [{"paragraph_id":20,"person_id":"P-0001","section":"Спогади","body":"Слова оповідача"}],
  "paragraph_sources": [{"paragraph_id":20,"source_id":"A-0003","start_seconds":42}]
}
```

See also the [occupation](../.claude/skills/family-story/actions/profession.md) and [contradiction](../.claude/skills/family-research/actions/conflict.md) examples.

## Recovery and tests

Before editing an existing tree the CLI saves a SQLite snapshot in `private/backups/`. Snapshots do not contain media. Keep a separate secure copy of the entire private folder. To restore, close writers, move the current database to a safe location, copy the chosen snapshot to `private/family-tree.sqlite`, restore matching media and run check then build. If only the viewer failed after saving, run build without reapplying changes.

Run `python3 -m unittest discover -s tests -v`. With Playwright and Chromium available, `node tests/viewer.cjs` exercises the local demo and bundled guides. [Legacy JSON instructions](legacy.md) apply to the static example only.
