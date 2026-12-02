# hunkparcel 1.11.0

Turn an existing unified diff into an offline review checklist. One file, no install,
no network, no repository writes. Requires **Python 3.10+**; standard library only.

```sh
python hunkparcel.py example.diff
python hunkparcel.py --help
```

The bundled [example.diff](example.diff) produces:

```text
src/a.py  +2  -2
docs/a.md +1  -1
```

(Columns are tab-separated.) [Download hunkparcel.py](https://github.com/Veiluna/hunkparcel/releases/download/v1.11.0/hunkparcel.py)
and run it directly.
You can also create your input with `git diff --no-ext-diff --no-color > change.diff`.
Check that the file is UTF-8; Windows PowerShell 5 redirection can emit UTF-16.

## Available behavior

- File addition and deletion statistics.
- Hunk indexes and old/new ranges.
- Include paths by case-sensitive shell glob.
- Exclude paths by shell glob.
- Extract exact file and hunk selections.
- UTF-8 byte-budget parcels.
- Machine-readable JSON index.
- Markdown review parcels.
- Read diff from stdin.
- Export parcel directory with manifest.
- Rename and copy metadata.
- Binary entry metadata without false line counts.
- Mode-only changes.
- Group parcels by path prefix.
- Trim review context with omission markers.
- Locate hunks by old/new line number.
- Stable hunk content fingerprints.
- Filter by fingerprint list.
- Verify exported hashes and missing parcels.
- Coverage report with CI exit code.

## Commands

```sh
python hunkparcel.py example.diff
python hunkparcel.py example.diff --hunks
python hunkparcel.py example.diff --include "src/*"
python hunkparcel.py example.diff --exclude "docs/*"
python hunkparcel.py example.diff --select src/a.py:2
python hunkparcel.py example.diff --budget 1200
python hunkparcel.py example.diff --json
python hunkparcel.py example.diff --markdown
git diff --no-ext-diff --no-color | python hunkparcel.py - --hunks
python hunkparcel.py example.diff --output review --budget 1200
python hunkparcel.py example.diff --output grouped --group-depth 1
python hunkparcel.py example.diff --markdown --context 1
python hunkparcel.py example.diff --locate src/a.py:new:8 --hunks
python hunkparcel.py example.diff --json
python hunkparcel.py example.diff --fingerprints pending.txt --hunks
python hunkparcel.py --verify review
python hunkparcel.py example.diff --coverage reviewed.json
```

Paths use `/`. Hunk indexes start at 1 within each file; ranges are `[start, count]`,
with zero-count ranges representing insert/delete anchors. Statistics count diff
lines, not characters. Quoted Git paths support UTF-8 and Git octal escapes.
Ordinary Git patches must use default `a/` and `b/` prefixes. Bare unified patches
preserve relative paths literally, including directories named `a` or `b`; only
entries introduced by `diff --git` strip the Git prefixes. No source files are
read, modified, or reconstructed. Empty ranges are anchors after the specified
line; nonempty ranges begin at that one-based line. Absent `/dev/null` sides
must use the range `0,0`. EOF markers bind to the preceding line's side(s), and
later content on an already-ended side is rejected.

## Input contract

Accepts strict ordinary unified diff and Git patch text. Hunk counts and ordering
are checked on both sides. Empty input, truncated hunks, unsafe paths, unknown
headers, combined/merge diffs, email patch wrappers and unsupported metadata
produce a clear error and exit 2. CRLF is normalized to LF. UTF-8 decoding is
strict. Ambiguous unquoted Git header paths are rejected; quote those paths.
Review output is a view of the input, **not an applyable patch** or evidence of
execution, correctness, testing, or human review. It does not redact secrets.

Glob patterns follow Python `fnmatchcase`: case-sensitive; `*` can cross `/`.
Includes are ORed; exclusions take precedence. Selection uses the new path (old
path for deleted files), and applies after path filters. No matches produce an
empty report. Exact selectors must resolve or exit 2.

Byte budgets count the complete UTF-8 rendered parcel, including wrappers.
Hunks remain indivisible. An individual hunk larger than the budget gets its own
parcel marked `oversized`; it is never silently truncated. JSON describes parcels
but its own index bytes are not constrained by the content budget.

`--select PATH:HUNK` must identify exactly one occurrence. If separate
delete/add entries share that path and index (for example a type change), the
selector is rejected as ambiguous rather than silently selecting both.

`--output` creates a new directory containing Markdown parcels and
`manifest.json`, with exact byte lengths and SHA-256 hashes. Existing output
paths, including empty directories, are rejected to protect user files. Paths
in the diff are labels only; parcel filenames are generated. Failed exports can
leave a partial new directory; choose a fresh output path after checking it.
The source hash covers the normalized UTF-8 input; keep your original diff.
`--json` and `--markdown` choose stdout formats; `--output` writes Markdown.

Rename/copy headers preserve old/new paths and similarity metadata.

Git binary patches and `Binary files ... differ` are listed as metadata only.
Binary payloads are omitted from review output and have zero text-line counts;
their literal/delta block framing and base85 row lengths/alphabet are checked.
They are not decompressed, reconstructed or validated as a binary delta. Unknown
trailers are rejected; a following bare unified entry remains a separate entry.

`--group-depth N` groups by the first N path components, preserving input order within groups.

`--context N` keeps up to N existing context lines around each changed line.
Removed context is marked with its line count. Original hunk ranges stay visible;
this option does not invent context or produce patches for `git apply`.
EOF markers and their owning lines are always retained, including a context line
that would otherwise be omitted by `--context 0`.

`--locate PATH:old|new:LINE` matches the original half-open range on that
side. Zero-count ranges contain no line, so their anchors do not match.
Repeat selectors are ORed; distinct selection types intersect.
Each selector type is validated independently against the complete path-filtered
input before intersection; valid disjoint selectors produce an empty report.

Fingerprints use SHA-256 of the ordered hunk body lines (including context
and no-newline markers), encoded UTF-8 with a final LF. They omit paths, indexes,
header labels and line ranges, so moving an identical hunk preserves its content
fingerprint. Context trimming does not alter it. Identical content can share a
fingerprint; the separate occurrence ID `FILE_INDEX:HUNK_INDEX` identifies each
instance within this exact input. Neither hash proves authorship or review.

`--fingerprints` reads one lowercase SHA-256 fingerprint per UTF-8 line;
blank lines and `#` comments are allowed. All occurrences of each listed content
are selected. Unknown fingerprints and malformed lines exit 2. Fingerprints
identify content; use occurrence IDs for coverage accounting.

`--verify DIR` checks the manifest schema, safe generated parcel names,
required exporter version syntax, exact hashes and byte lengths, missing files
and unexpected package entries. It rejects duplicate declared occurrence IDs
and checks that each parcel's oversized marker agrees with its manifest entry.
Exit 0 means the bytes and these declarations match that manifest; exit 2 means
invalid data. The JSON result names this limited verification scope. It cannot
establish that the source hash, occurrence lists, exporter version or budget
claims describe the original diff: verification has no original diff or budget.
Hashes are integrity checks, not signatures: an attacker can rewrite both the
parcels and manifest. A verified package is not proof of authenticity or review.

`--coverage FILE` consumes `{"schema":1,"source_sha256":"...",
"reviewed":["1:1","1:2"]}`. Obtain the source hash and occurrence IDs from
`--json`. Each occurrence counts separately, even for duplicate content.
Coverage considers text hunks only; metadata-only entries are listed separately
and do not count as reviewed text. Filters are rejected with coverage to prevent
accidental partial CI checks. Exit 0 means every text hunk is listed; exit 1
reports unreviewed IDs; exit 2 rejects stale hashes, unknown IDs or bad schema.
The ledger is a user assertion, not proof that a person reviewed the code.
Coverage and verification reject duplicate JSON object keys and nonstandard
numeric constants rather than accepting an ambiguous ledger or manifest.

## Development

```sh
python -m unittest -v test_hunkparcel.py
```

MIT licensed. See `LICENSE` and `RELEASE_NOTES.md`.

## 中文简明说明

将已有 UTF-8 unified diff 整理为离线审阅材料；Python 3.10+，无需安装依赖。
先运行 `python hunkparcel.py example.diff`，再看 `--help`。
严格校验文本 hunk 的双侧行数；未知格式与危险路径直接报错。
输出是审阅视图，不代表代码已测试、已执行或已被人工审阅。

## Coverage template (1.11.0)

```sh
python hunkparcel.py example.diff --coverage-template > review.json
python hunkparcel.py example.diff --coverage review.json
```

`--coverage-template` writes JSON to stdout and creates no files itself. It includes the full source SHA-256, `schema: 1`, an empty `reviewed` array, and a `source_summary` containing every source file occurrence, original paths and metadata, hunk occurrence IDs, headers, old/new ranges, content fingerprints and addition/deletion counts. Repeated content retains distinct occurrence IDs. Binary payloads remain omitted metadata; their bytes are not reviewable through this summary.

Review the source diff, then deliberately add only reviewed text-hunk occurrence IDs to `reviewed`. The untouched template passes directly to `--coverage`, which exits 1 when text hunks remain unreviewed, 0 when all are listed, and 2 for invalid ledgers or mismatched sources. No hunk is pre-marked reviewed. Metadata-only files are disclosed but do not count toward text-hunk completeness; an all-metadata diff has zero text hunks and can therefore report complete without a human-review claim.

Template generation always covers the complete source and rejects include/exclude, selection, locate, fingerprint, context, budget, group, Markdown, hunk-view, export-directory, verify and coverage modes. `--json` is redundant but accepted. Reading the diff from `-` is supported. Redirect using UTF-8; Windows PowerShell 5 redirection can write UTF-16. For UTF-8 without shell-dependent redirection, use Python's `subprocess.run(..., stdout=...)` with a file opened in binary mode.
