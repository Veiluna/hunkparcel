# HunkParcel v1.30.0

[下载单文件 / Download hunkparcel.py](https://github.com/Veiluna/hunkparcel/releases/download/v1.30.0/hunkparcel.py)

Python 3.10+，仅标准库，离线运行。将单个文件放入空目录即可运行内置合成示例。
Python 3.10+, standard library only, offline. Place just the downloaded file in an empty directory:

```sh
python hunkparcel.py --demo --analyze handoff
```

**实际核对的合成结果 / Verified synthetic result:** 6 file occurrences, 4 text hunks,
4 known added lines, 4 known deleted lines, 1 binary file with unknown line counts.

## 本版分析 / Analysis added in this release

`--analyze handoff` 的实际合成结果 / Actual synthetic result:

```json
{
  "files": [
    {
      "file_index": 1,
      "path": "src/app.py",
      "added": 3,
      "deleted": 1,
      "changed": 4,
      "hunks": 2
    },
    {
      "file_index": 2,
      "path": "src/helper.py",
      "added": 1,
      "deleted": 1,
      "changed": 2,
      "hunks": 1
    },
    {
      "file_index": 3,
      "path": "docs/old.md",
      "added": 0,
      "deleted": 2,
      "changed": 2,
      "hunks": 1
    },
    {
      "file_index": 4,
      "path": "assets/icon.bin",
      "added": null,
      "deleted": null,
      "changed": null,
      "hunks": 0
    },
    {
      "file_index": 5,
      "path": "scripts/run",
      "added": 0,
      "deleted": 0,
      "changed": 0,
      "hunks": 0
    },
    {
      "file_index": 6,
      "path": "empty.txt",
      "added": 0,
      "deleted": 0,
      "changed": 0,
      "hunks": 0
    }
  ],
  "priority_hunks": [
    {
      "id": "1:1",
      "file_index": 1,
      "path": "src/app.py",
      "hunk_index": 1,
      "added": 1,
      "deleted": 1,
      "changed": 2,
      "context": 1,
      "old_range": [
        1,
        2
      ],
      "new_range": [
        1,
        2
      ],
      "rank": 1
    },
    {
      "id": "1:2",
      "file_index": 1,
      "path": "src/app.py",
      "hunk_index": 2,
      "added": 2,
      "deleted": 0,
      "changed": 2,
      "context": 0,
      "old_range": [
        9,
        0
      ],
      "new_range": [
        10,
        2
      ],
      "rank": 2
    },
    {
      "id": "2:1",
      "file_index": 2,
      "path": "src/helper.py",
      "hunk_index": 1,
      "added": 1,
      "deleted": 1,
      "changed": 2,
      "context": 1,
      "old_range": [
        1,
        2
      ],
      "new_range": [
        1,
        2
      ],
      "rank": 3
    },
    {
      "id": "3:1",
      "file_index": 3,
      "path": "docs/old.md",
      "hunk_index": 1,
      "added": 0,
      "deleted": 2,
      "changed": 2,
      "context": 0,
      "old_range": [
        1,
        2
      ],
      "new_range": [
        0,
        0
      ],
      "rank": 4
    }
  ],
  "metadata_only": [
    {
      "file_index": 4,
      "path": "assets/icon.bin",
      "type": "binary",
      "binary": true,
      "changed": null
    },
    {
      "file_index": 5,
      "path": "scripts/run",
      "type": "mode",
      "binary": false,
      "changed": 0
    },
    {
      "file_index": 6,
      "path": "empty.txt",
      "type": "add",
      "binary": false,
      "changed": 0
    }
  ],
  "duplicate_groups": [
    {
      "fingerprint": "f5f969782916f665330c1ed10fe68630a15da92dbc8bafc37271b283e931077a",
      "occurrences": [
        {
          "id": "1:1",
          "file_index": 1,
          "path": "src/app.py",
          "old_range": [
            1,
            2
          ],
          "new_range": [
            1,
            2
          ]
        },
        {
          "id": "2:1",
          "file_index": 2,
          "path": "src/helper.py",
          "old_range": [
            1,
            2
          ],
          "new_range": [
            1,
            2
          ]
        }
      ]
    }
  ],
  "human_review": "not_recorded",
  "contains_patch_body": false,
  "fingerprint_basis": "UTF-8-hunk-body-with-CRLF-normalized-to-LF-and-final-LF",
  "reviewer_actions": [
    "Inspect priority_hunks using source occurrence IDs and old/new ranges.",
    "Inspect binary, mode, rename/copy and empty-file metadata separately.",
    "Record actual review in the full-source coverage ledger."
  ],
  "privacy_scope": "omits-body-header-and-raw-metadata; retains-paths-counts-ranges-and-fingerprints"
}
```

## Git 审阅流程 / Git review workflow

```sh
git diff --no-ext-diff --no-color --no-textconv > change.diff
python hunkparcel.py change.diff --analyze file-workload --analyze handoff
python hunkparcel.py change.diff --include 'src/*' --analyze handoff
python hunkparcel.py change.diff --select src/app.py:1 --hunks
python hunkparcel.py change.diff --coverage-template > review.json
```

分析仅提供审阅线索；人工查看真实补丁后，才能在完整 source ledger 的 `reviewed` 中记录 occurrence ID。
Analysis supplies review leads. Inspect the actual patch, record human review explicitly in the full-source
ledger, then use `--coverage review.json`. Fingerprints, exports and generated summaries do not attest review.

## 范围与来源 / Scope and provenance

分析 JSON 的 `scope` 同时记录范围与实际 file/hunk occurrence IDs。
没有传任何筛选参数时为 `full-source`；只要传了 include/exclude/select/locate/fingerprints，
就为 `filtered-selected`，即使命中了全部源内容。不会在 JSON 保留筛选词或指纹文件路径。
Analysis JSON records scope and actual file/hunk occurrence IDs. No selector means `full-source`;
any supplied selector means `filtered-selected`, even when it matches the entire source.
Equal-size hunk selections remain distinguishable by occurrence IDs. Raw selector text is omitted.
Selectors use source occurrence identities; repeated paths remain distinct and ambiguous `--select` fails.

只有分析 JSON 总是带 `input_kind`：`synthetic-demo` 或 `user-diff`。
真实 diff 的旧入口保持原有输出格式，不自动添加来源字段。
`--demo --json`、`--demo --coverage-template`、`--demo --coverage FILE` 的 JSON 和 `--demo --output DIR`
的 manifest 额外标记 `input_kind: synthetic-demo`。普通 demo 文本/Markdown 没有机器来源字段，始终是合成内容。
Analysis JSON always includes `input_kind`; ordinary user-diff legacy output retains its existing schema.
Demo legacy JSON, coverage JSON and export manifests carry an additive synthetic marker.
Demo plain text and Markdown remain synthetic even though their legacy format has no provenance field.
`--verify` checks bytes and metadata and does not certify provenance or human review.

`source_sha256` 是完整 UTF-8 输入将 CRLF 规范化为 LF 后的 SHA256，筛选不改变它。
The source hash covers the full UTF-8 input with CRLF normalized to LF; selection does not change it.
二进制行数保持 `null`，汇总只加已知行数；未知二进制文件单独计数。
Binary counts remain `null`; totals sum known lines and count unknown binary files separately.
Empty selections produce empty rows; empty or malformed diffs fail explicitly.
Repeat `--analyze` to combine modes. Analysis combines with selectors; incompatible legacy rendering,
coverage or export operations fail explicitly. Old entry points remain available.

## 已有分析 / Available analyses

`file-workload`, `directory-workload`, `extension-workload`, `change-types`, `hunk-sizes`, `hunk-bias`, `context-share`, `largest-hunks`, `mixed-hunks`, `addition-hunks`, `deletion-hunks`, `large-hunks`, `path-depths`, `changed-lines`, `duplicate-hunks`, `metadata-files`, `hunk-gaps`, `change-budget`, `handoff`

目录按直接父目录聚合，根目录记为 `.`。 / Directory grouping uses the immediate parent (`.` for root files).

扩展名保留大小写，`.gitignore` 无扩展名。 / Extensions are case-sensitive; `.gitignore` has none.

Hunk 大小为新增加删除行数。 / Hunk size means added plus deleted lines.

上下文占比分母只包含正文行，不含标题和 no-newline markers；零分母返回 `null`。 / Context share excludes headers and no-newline markers; zero denominator gives `null`.

`--analyze large-hunks --hunk-threshold 20` 严格筛选大于20改动行的 hunk，阈值非负且必须配合该分析。 / The nonnegative threshold is strictly greater-than, defaults to 20 and requires large-hunks.

路径深度为父目录组件数，根目录文件为0。 / Path depth counts parent directory components; root files have depth zero.

Rename 的旧侧 `--locate` 仍使用展示的新路径，例如 `--locate new.py:old:1`；改动行索引的 old 记录保留旧侧路径。 / For a rename, use the displayed destination path even for an old-side locator (`new.py:old:1`); changed-line old-side records retain the old path.

Hunk 指纹基于正文（保留 +/-/空格前缀），将 CRLF 规范化为 LF，并以最后一个 LF 结尾后计算 UTF-8 SHA256；不包括 hunk 标题。重复组表示规范化正文相等，不能证明语义等价或人工已审。 / Hunk fingerprints hash the UTF-8 body including prefixes, with CRLF normalized to LF and a final LF; section headers are excluded. Equality does not certify semantics or review.

Hunk 间隙表示相邻范围之间未展示的行数，不能证明未改动内容。 / Gaps count unrepresented lines between hunk ranges; they do not verify unchanged content.

## CI 预算 / CI budget

```sh
python hunkparcel.py change.diff --analyze change-budget --max-changed-lines 100
```

默认预算100；已知行数恰好等于预算且没有未知二进制时通过。`gate_scope` 完整记录范围与 occurrence IDs。
退出码：0 通过；1 已知行数超预算或二进制未知；2 输入错误。筛选即使全命中也明确记为 filtered-selected。
The default limit is 100. Equality passes only without unknown binary counts.
`gate_scope` records scope and occurrence IDs. Exit 0 passes, 1 means exceeded or unknown, 2 means invalid input.
`python hunkparcel.py --demo --analyze change-budget` intentionally exits 1 due to its binary example.

## 交接 / Handoff

```sh
python hunkparcel.py change.diff --analyze handoff > handoff.json
```

成功 JSON 省略补丁正文、hunk 标题和原始元数据，保留路径、计数、范围、occurrence IDs 及规范化正文指纹。
交接内的 fingerprint_basis 明确指出 CRLF→LF 和末尾 LF。分析入口遇到坏补丁只返回安全简短错误，不回显原始行。
Successful handoff JSON omits patch body, section headers and raw metadata. Paths, counts, ranges,
occurrence IDs and normalized-body fingerprints remain visible. Malformed analysis input produces
a short diagnostic without echoing patch lines. Legacy diagnostic commands can echo input; keep their stderr local.

<details>
<summary>旧入口参考 / Legacy CLI reference</summary>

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

(Columns are tab-separated.) [Download hunkparcel.py](https://github.com/Veiluna/hunkparcel/releases/download/v1.30.0/hunkparcel.py)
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

</details>
