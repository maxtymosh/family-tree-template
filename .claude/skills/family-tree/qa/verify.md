# Verify the result

Run `python3 scripts/family.py check` and reread the affected rows using their stable IDs.
Check both cards, the direction of the new edge and its source. Compare path with path --strict for a tentative link.
Check that no unintended person, source or link was created. If a save succeeded but the
viewer failed, run `python3 scripts/family.py build` and recheck. Never repeat a successful insert.
