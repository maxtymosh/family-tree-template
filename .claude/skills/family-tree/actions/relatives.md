# Add or correct a relative

Use IDs returned by list. Replace the fictional values below with the supplied facts.
For a new person run `python3 scripts/family.py add "Ганна" --as mother --to P-0001 --source "Розповідь Ліди"`.
Other roles are father, sibling, spouse, child and stepparent. Use --branch m or f only for
a known maternal or paternal line. Use --uncertain for any tentative relationship.
Without a source the link stays unresolved. Use --born only with an actual date as written.

For two existing people run `python3 scripts/family.py link P-0002 parent P-0001 --source "Лист"`.
Parent and stepparent go first. Spouse and sibling are symmetric. Never infer a spouse from
a shared child or biological parenthood from a household. For an explicitly sourced correction
use `python3 scripts/family.py edit P-0002 --alias "Ганнуся" --source "Підпис у листі"`.
Preserve competing accounts before overwriting a disputed field.
