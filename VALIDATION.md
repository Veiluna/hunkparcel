# Validation 1.11.0

- Actual Python 3.10.22: all 39 cumulative tests passed, no skips. Two new behavior tests failed before implementation.
- New tests exercise a complete, unfiltered source summary, empty reviewed array, every occurrence and range, original metadata, unchanged fingerprints with distinct occurrence IDs, stdin, incompatible flags, metadata-only scope, direct coverage consumption, partial/full coverage and wrong-source rejection.
- Minimum-runtime end-to-end run on the bundled example: empty review exit 1 (0/3); partial exit 1 (2/3); full exit 0 (3/3); wrong source hash exit 2. Version reports hunkparcel 1.11.0. Python AST and added-line whitespace checks passed.
- No dependencies were added; MIT license retained unchanged. Template export creates no files itself and does not assert human review.
- Independent fresh-session diff review is required before publication.

Workspace evidence: .portfolio-qa/v1.11/hunkparcel-red.txt, hunkparcel-python310.txt, cli-e2e.json, hunkparcel-template.json and coverage ledger/report examples.
