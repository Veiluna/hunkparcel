# HunkParcel v3.8.0

[下载单文件 / Download hunkparcel.py](https://github.com/Veiluna/hunkparcel/releases/download/v3.8.0/hunkparcel.py)

Python 3.10+，仅标准库，离线。把单个文件放入空目录即可运行本版合成演示。
Python 3.10+, standard library only, offline. Put only this file in an empty directory:

```sh
python hunkparcel.py --revision-demo --fail-new-unassigned
```

**实际合成结果 / Actual synthetic result:** 1 added paths; 1 removed paths; 2 changed fingerprints; 1 ambiguous paths; exit 1.

## 真实补丁入口 / Real patch input

保存为 `policy.json` / Save as `policy.json`:

```json
{"schema":1,"groups":[{"name":"source","prefix":"src/"}]}
```

```sh
python hunkparcel.py before.diff --policy policy.json --save-index before.json
python hunkparcel.py after.diff --policy policy.json --save-index after.json
python hunkparcel.py --compare-index before.json after.json
```

索引文件保存成功后，CLI 再将结果写到标准输出。输出管道提前关闭时，命令可能返回非零，已保存的索引仍可直接用于比较。临时文件受锁时，保存目录中可能留下 `.hunkparcel-save-*` 目录。
After saving the index, the CLI writes the result to stdout. A closed pipe can produce a nonzero exit while the saved index remains available for comparison. A locked temporary file may leave a `.hunkparcel-save-*` directory beside the index.

## 本版行为 / Added behavior

新增未分配门禁；仅阻止确定或可能新增的未分配路径。 / New-unassigned gate blocks only definite or possible newly unassigned paths.

<details>
<summary>完整合成输出 / Complete synthetic output</summary>

```json
{
  "schema": 1,
  "artifact_kind": "hunkparcel-index-diff",
  "version": "3.8.0",
  "left_source_sha256": "856145d51d0313a022b066951df9a1f3293884f034cf524ddd5e8bf226624808",
  "right_source_sha256": "f0a5114109888dee26b898ee7bdaafdef34f43fbed74ea155fac191386241c73",
  "input_kinds": [
    "synthetic-demo",
    "synthetic-demo"
  ],
  "added_paths": [
    "docs/new.md"
  ],
  "removed_paths": [
    "docs/old.md"
  ],
  "fingerprint_changed_paths": [
    "empty.txt",
    "src/app.py"
  ],
  "fingerprint_unchanged_paths": [
    "assets/icon.bin",
    "scripts/run"
  ],
  "ambiguous_paths": [
    "src/helper.py"
  ],
  "details": [
    {
      "path": "assets/icon.bin",
      "before_occurrence": 4,
      "after_occurrence": 4,
      "groups_change": {
        "status": "uncertain",
        "added": [],
        "removed": [
          "binary"
        ],
        "uncertain_transitions": [
          {
            "name": "large",
            "before": "unknown",
            "after": "unassigned"
          }
        ],
        "unknown_groups": [
          "large"
        ]
      },
      "kind_change": {
        "status": "unchanged",
        "before": "binary",
        "after": "binary"
      },
      "added_delta": null,
      "deleted_delta": null,
      "hunks_delta": 0
    },
    {
      "path": "empty.txt",
      "before_occurrence": 6,
      "after_occurrence": 6,
      "groups_change": {
        "status": "unchanged",
        "added": [],
        "removed": [],
        "uncertain_transitions": [],
        "unknown_groups": []
      },
      "kind_change": {
        "status": "changed",
        "before": "add",
        "after": "mode"
      },
      "added_delta": 0,
      "deleted_delta": 0,
      "hunks_delta": 0
    },
    {
      "path": "scripts/run",
      "before_occurrence": 5,
      "after_occurrence": 5,
      "groups_change": {
        "status": "unchanged",
        "added": [],
        "removed": [],
        "uncertain_transitions": [],
        "unknown_groups": []
      },
      "kind_change": {
        "status": "unchanged",
        "before": "mode",
        "after": "mode"
      },
      "added_delta": 0,
      "deleted_delta": 0,
      "hunks_delta": 0
    },
    {
      "path": "src/app.py",
      "before_occurrence": 1,
      "after_occurrence": 1,
      "groups_change": {
        "status": "changed",
        "added": [],
        "removed": [
          "exact",
          "large",
          "multi",
          "overlap",
          "python",
          "source",
          "source-except-helper"
        ],
        "uncertain_transitions": [],
        "unknown_groups": []
      },
      "kind_change": {
        "status": "unchanged",
        "before": "modify",
        "after": "modify"
      },
      "added_delta": 3,
      "deleted_delta": 2,
      "hunks_delta": 1
    }
  ],
  "human_review": "not_recorded",
  "contains_patch_body": false,
  "identity_basis": "unique-exact-path-only; duplicate paths are not paired; renames are add/remove",
  "privacy_scope": "retains filenames and groups; no patch body; hashes do not prove review",
  "ambiguities": [
    {
      "path": "src/helper.py",
      "before_occurrences": [
        2,
        7
      ],
      "after_occurrences": [
        2
      ]
    }
  ],
  "group_changes": {
    "binary": {
      "comparison": "rule_removed",
      "comparable": false,
      "rule_changed": false,
      "paired_files": null,
      "fingerprint_changes": null,
      "known_positive_added_delta": null,
      "known_positive_deleted_delta": null,
      "known_positive_hunks_delta": null,
      "unknown_metric_comparisons": null,
      "unknown_membership_pairs": null
    },
    "exact": {
      "comparison": "rule_removed",
      "comparable": false,
      "rule_changed": false,
      "paired_files": null,
      "fingerprint_changes": null,
      "known_positive_added_delta": null,
      "known_positive_deleted_delta": null,
      "known_positive_hunks_delta": null,
      "unknown_metric_comparisons": null,
      "unknown_membership_pairs": null
    },
    "handoff": {
      "comparison": "rule_added",
      "comparable": false,
      "rule_changed": false,
      "paired_files": null,
      "fingerprint_changes": null,
      "known_positive_added_delta": null,
      "known_positive_deleted_delta": null,
      "known_positive_hunks_delta": null,
      "unknown_metric_comparisons": null,
      "unknown_membership_pairs": null
    },
    "large": {
      "comparison": "rule_removed",
      "comparable": false,
      "rule_changed": false,
      "paired_files": null,
      "fingerprint_changes": null,
      "known_positive_added_delta": null,
      "known_positive_deleted_delta": null,
      "known_positive_hunks_delta": null,
      "unknown_metric_comparisons": null,
      "unknown_membership_pairs": null
    },
    "multi": {
      "comparison": "rule_removed",
      "comparable": false,
      "rule_changed": false,
      "paired_files": null,
      "fingerprint_changes": null,
      "known_positive_added_delta": null,
      "known_positive_deleted_delta": null,
      "known_positive_hunks_delta": null,
      "unknown_metric_comparisons": null,
      "unknown_membership_pairs": null
    },
    "overlap": {
      "comparison": "rule_removed",
      "comparable": false,
      "rule_changed": false,
      "paired_files": null,
      "fingerprint_changes": null,
      "known_positive_added_delta": null,
      "known_positive_deleted_delta": null,
      "known_positive_hunks_delta": null,
      "unknown_metric_comparisons": null,
      "unknown_membership_pairs": null
    },
    "python": {
      "comparison": "rule_removed",
      "comparable": false,
      "rule_changed": false,
      "paired_files": null,
      "fingerprint_changes": null,
      "known_positive_added_delta": null,
      "known_positive_deleted_delta": null,
      "known_positive_hunks_delta": null,
      "unknown_metric_comparisons": null,
      "unknown_membership_pairs": null
    },
    "small": {
      "comparison": "rule_removed",
      "comparable": false,
      "rule_changed": false,
      "paired_files": null,
      "fingerprint_changes": null,
      "known_positive_added_delta": null,
      "known_positive_deleted_delta": null,
      "known_positive_hunks_delta": null,
      "unknown_metric_comparisons": null,
      "unknown_membership_pairs": null
    },
    "source": {
      "comparison": "rule_removed",
      "comparable": false,
      "rule_changed": false,
      "paired_files": null,
      "fingerprint_changes": null,
      "known_positive_added_delta": null,
      "known_positive_deleted_delta": null,
      "known_positive_hunks_delta": null,
      "unknown_metric_comparisons": null,
      "unknown_membership_pairs": null
    },
    "source-except-helper": {
      "comparison": "rule_removed",
      "comparable": false,
      "rule_changed": false,
      "paired_files": null,
      "fingerprint_changes": null,
      "known_positive_added_delta": null,
      "known_positive_deleted_delta": null,
      "known_positive_hunks_delta": null,
      "unknown_metric_comparisons": null,
      "unknown_membership_pairs": null
    }
  },
  "group_summary_scope": "same-predicate groups only; unique-path pairs with known memberships; unknown members are counted separately; positive workload is not a behavioral regression",
  "new_unassigned_paths": [
    "assets/icon.bin",
    "docs/new.md",
    "src/app.py",
    "src/helper.py"
  ],
  "unknown_assignment_paths": [],
  "new_unassigned_scope": "paths present after: any known unassigned occurrence; only newly or possibly newly unassigned paths block",
  "new_unassigned_gate": {
    "passed": false,
    "unknown_blocks": true
  }
}
```

</details>

## 索引安全 / Index safety

保存前先将完整索引编码为 UTF-8，再将同目录临时文件排他发布为最终路径。编码失败不留下目标，已有路径保持不变。
The complete index is UTF-8 encoded before publication from a sibling temporary file. Encoding failures leave no target; existing paths remain unchanged.
Windows 使用不覆盖目标的 rename；其他平台使用排他 hard link，不支持时明确失败。
Windows uses non-replacing rename; other platforms use an exclusive hard link and fail safely if unsupported.

组归属分别记录 assigned、unassigned、unknown。unknown 与 assigned 的转换列在 uncertain_transitions，不计作确定 added/removed。
Membership distinguishes assigned, unassigned and unknown. Unknown/assigned transitions are uncertain_transitions, never definite additions/removals.

只有同名且 predicate 完全相同的组才可比较；rule_changed、规则新增/删除或缺失时，汇总为不可比较，计数保留 null。
Only identically named groups with identical predicates are comparable. Changed, added, removed or unknown rules have incomparable summaries with null counts.

新增未分配门禁按路径判定：当前任一 occurrence 明确未分配，该路径即为未分配；当前全部明确分配则通过。旧侧已含明确未分配时，不属于“新增”。
The gate is path-level: any currently known unassigned occurrence makes that path unassigned; all currently assigned occurrences pass. A previously unassigned path is not newly unassigned.
只检查新侧仍存在的路径。仅有旧侧重复/消失、或旧侧未知而新侧已明确分配，不会阻止门禁；只有仍可能新增未分配的未知情况才阻止。
Only paths present afterward are checked. Removed/old-only duplicate paths and resolved assignments do not block; uncertainty blocks only when a newly unassigned path remains possible.

## 保存与运行 / Save and run

从 v1.12.0 升级的用户可直接复制下面的正确命令；同一分析参数只写一次。
Users upgrading from v1.12.0 can copy this corrected command; each analysis mode appears once:

```sh
python hunkparcel.py --demo --analyze file-workload
python hunkparcel.py change.diff --analyze file-workload
```

保存 UTF-8 JSON 策略（`schema` 为 1，`groups` 为具名规则数组），运行：
Save a UTF-8 JSON policy (`schema: 1`, named rule array `groups`), then run:

```json
{"schema":1,"groups":[{"name":"source","prefix":"src/"}]}
```

```sh
python hunkparcel.py change.diff --policy policy.json
```

同组谓词取交集；不同组独立匹配，交叉命中不合并，未分配 occurrence 保留。
Rule predicates intersect; groups match independently. Overlaps and unassigned occurrences remain visible.
分组针对文件 occurrence（包含零 hunk 元数据），索引中的路径只是标签。二进制行数为 null。
Grouping uses file occurrences, including metadata-only files. Paths are labels; binary line counts are null.
阈值遇到未知计数时列入 `unknown_groups`，不会冒充不匹配或已分配。
Unknown threshold inputs stay in `unknown_groups`; unknown is not a known non-match or assignment.
分组、指纹一致或覆盖不等于人工已审。输出保留文件名与组名，不自动脱敏。
Grouping, fingerprint equality and coverage never imply human review. Filenames and group names are retained.
错误退出 2；普通成功退出 0；明确启用且未通过的门禁退出 1。
Invalid input exits 2; success exits 0; an explicitly enabled failing gate exits 1.
新入口错误不回显补丁或策略内容。历史诊断可能回显输入，请保存在本地。
New-operation errors omit patch and policy content; legacy diagnostic errors may echo input.

独立保存两份修订索引，然后跨文件比较；已有输出路径会被拒绝。
Save two independent revision indexes and compare offline; existing output paths are refused:

```sh
python hunkparcel.py before.diff --policy policy.json --save-index before.json
python hunkparcel.py after.diff --policy policy.json --save-index after.json
python hunkparcel.py --compare-index before.json after.json
```

只按唯一精确路径配对；重命名报告为新增与删除，重复路径不强行配对。
Only unique exact paths pair. Renames are additions/removals; duplicate paths are not guessed.
老索引缺少后来新增字段时，差值保留 null 或 unknown。指纹变化不等于行为回归。
Fields absent from older indexes remain null/unknown. Fingerprint changes do not prove behavioral regressions.
指纹只覆盖 hunk 正文摘要、解析后的元数据和路径；不覆盖二进制载荷。
Fingerprints cover hunk body hashes, parsed metadata and paths; binary payload bytes are excluded.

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

# 旧入口 / Legacy entry points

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

(Columns are tab-separated.) [Download hunkparcel.py](https://github.com/Veiluna/hunkparcel/releases/download/v3.8.0/hunkparcel.py)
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

## Coverage template

```sh
python hunkparcel.py example.diff --coverage-template > review.json
python hunkparcel.py example.diff --coverage review.json
```

`--coverage-template` writes JSON to stdout and creates no files itself. It includes the full source SHA-256, `schema: 1`, an empty `reviewed` array, and a `source_summary` containing every source file occurrence, original paths and metadata, hunk occurrence IDs, headers, old/new ranges, content fingerprints and addition/deletion counts. Repeated content retains distinct occurrence IDs. Binary payloads remain omitted metadata; their bytes are not reviewable through this summary.

Review the source diff, then deliberately add only reviewed text-hunk occurrence IDs to `reviewed`. The untouched template passes directly to `--coverage`, which exits 1 when text hunks remain unreviewed, 0 when all are listed, and 2 for invalid ledgers or mismatched sources. No hunk is pre-marked reviewed. Metadata-only files are disclosed but do not count toward text-hunk completeness; an all-metadata diff has zero text hunks and can therefore report complete without a human-review claim.

Template generation always covers the complete source and rejects include/exclude, selection, locate, fingerprint, context, budget, group, Markdown, hunk-view, export-directory, verify and coverage modes. `--json` is redundant but accepted. Reading the diff from `-` is supported. Redirect using UTF-8; Windows PowerShell 5 redirection can write UTF-16. For UTF-8 without shell-dependent redirection, use Python's `subprocess.run(..., stdout=...)` with a file opened in binary mode.

</details>
