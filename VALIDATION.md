# Validation v1.14.0

- Python 3.10.22: 45 cumulative behavior tests passed, no skips.
- Python 3.14: 45 cumulative behavior tests passed, no skips.
- Ruff E4/E7/E9/F checks passed for hunkparcel.py and all test modules; source parsed with Python 3.10 grammar.
- A standalone copy of only hunkparcel.py ran `--demo --analyze extension-workload` in an empty directory on both runtimes.
- The README JSON was copied from the actual synthetic demonstration output.
- Regressions cover full/filtered scope, selected occurrence identities, synthetic provenance, legacy user-diff format and normalized source hashing.
- Run the included checks: `python -m unittest -q` and `ruff check --select E4,E7,E9,F hunkparcel.py test_*.py`.
- Analysis is not human review; byte verification is not provenance certification.
