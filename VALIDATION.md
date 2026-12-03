# Validation v2.8.0

- New acceptance test failed before implementation; red transcript is retained in private receipts.
- Python 3.14 and 3.10.22 each passed 74 cumulative tests with no skips.
- Ruff E4/E7/E9/F passed. Source parsed with Python 3.10 grammar.
- Only hunkparcel.py was copied to a clean temporary directory; this release's README demo ran identically on both runtimes.
- README embeds the full actual synthetic output. No source values or credentials are read from a repository.
- `python -m unittest -q`; `ruff check --no-cache --select E4,E7,E9,F hunkparcel.py test_*.py`.
- Candidate only; no commit, tag, or publication performed. Independent diff review remains required.
