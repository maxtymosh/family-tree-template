# Log search coverage

Record only pages actually inspected. Example with fictional data:

`python3 scripts/family.py log P-0002 --title "Книга" --query "Ганна" --scope "арк. 1–7" --result "Збігів немає" --status partial --limit "Далі не перевірено"`

Choose found, not-found, partial, catalog-only or access-blocked. A catalogue entry does not
prove that a page was inspected. A negative search only covers the stated range.
