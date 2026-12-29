# Verify the result

Run `python3 scripts/family.py check` and reread the affected rows using their stable IDs.
Verify that a possible match is absent from confirmedArchives. Check the actual scope and limitations on a negative search.
Check that no unintended person, source or link was created. If a save succeeded but the
viewer failed, run `python3 scripts/family.py build` and recheck. Never repeat a successful insert.
