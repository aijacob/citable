# Contributing to citable

Thanks for helping. A few rules keep citable trustworthy.

## Ground rules

- **Standard library only.** `citable.py` must stay a single file with zero dependencies and run on Python 3.10+ on macOS, Linux and Windows.
- **Every rule needs a fixture and a test.** Add or extend an HTML fixture under `tests/fixtures/` that triggers it, and a test in `tests/test_citable.py` that proves it fires (and does not fire on `good-site`).
- **Rule IDs are permanent.** Never renumber or reuse an ID. Retire a rule by removing its check and marking it retired in `references/rules.md`.
- **Cite the source for agent changes.** New or renamed AI agents need a link to the operator's own documentation in the PR. Update `AI_BOTS` in `citable.py` and `references/ai-crawlers.md` together.
- **No hype, no guarantees.** Copy in reports and docs states what a check measures and why it matters. It never promises rankings or citations.
- **No em dashes** in copy. Use a colon, a comma or two sentences.

## Adding a rule

1. Add the entry to `RULES` in `citable.py`: `(category, severity, title, fix)`.
2. Implement the check in `run_rules`. Page-level checks append to `buckets`; site-level checks append a `_finding` directly.
3. Document it in `skills/citable/references/rules.md` with why it matters and how to fix it.
4. Add fixture coverage and a test.
5. Run `python -m unittest discover -s tests -v`.

## Reporting false positives

Open an issue with the smallest HTML snippet (or robots.txt) that reproduces it, the command you ran, and what you expected.
