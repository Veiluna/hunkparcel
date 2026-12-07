# Validation v3.1.0

- Approved review findings reproduced by new behavior tests before implementation; private red transcript retained.
- Before the cleanup correction, Python 3.10.22 and Python 3.14 each passed 80 cumulative tests, no skips.
- Both runtimes ran this version's exact README demo from a clean directory containing only hunkparcel.py, with matching stdout/exit code.
- Both runtimes saved independent same-version indexes in separate directories and compared them offline successfully.
- Ruff E4/E7/E9/F passed for source and all test modules; source parses with Python 3.10 grammar.
- v3.9 additionally passed actual Pandoc GFM-to-HTML literal-label checks, including actual Git diff file input and missing-origin input.
- Public v2 snapshots remained byte-for-byte unchanged. Source/test SHA and full evidence are retained in .major-work/hunks/review1.
- Independent review pending. No commit, tag, or publication performed.

The five additional save-index cases cover cleanup after publication, real Windows handle locks, pre-publication failures and retries, simultaneous writers, and broken stdout. Per-version test logs and candidate hashes are retained in .major-work/hunks/review2.
