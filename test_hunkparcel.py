import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parent / 'hunkparcel.py'
SAMPLE = """diff --git a/src/a.py b/src/a.py
index 123..456 100644
--- a/src/a.py
+++ b/src/a.py
@@ -1,2 +1,2 @@
-old
+new
 keep
@@ -8 +8 @@
-again
+next
diff --git a/docs/a.md b/docs/a.md
index 123..456 100644
--- a/docs/a.md
+++ b/docs/a.md
@@ -1 +1 @@
-first
+last
"""


class Acceptance(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.diff = self.root / 'change.diff'
        self.diff.write_text(SAMPLE, encoding='utf-8')

    def tearDown(self):
        self.tmp.cleanup()

    def run_cli(self, *args, text=None, ok=0):
        result = subprocess.run([sys.executable, str(CLI), *map(str, args)],
                                input=text, capture_output=True, encoding='utf-8')
        self.assertEqual(result.returncode, ok, result.stderr + result.stdout)
        return result.stdout

    def test_statistics_and_rejections(self):
        out = self.run_cli(self.diff)
        self.assertIn('src/a.py\t+2\t-2', out)
        self.assertIn('docs/a.md\t+1\t-1', out)
        for bad in ('', SAMPLE.replace('@@ -8 +8 @@', '@@@ -8 +8 @@@'),
                    SAMPLE.replace('+next\n', ''), SAMPLE.replace('src/a.py', '../outside'),
                    SAMPLE + 'unexpected\n'):
            self.diff.write_text(bad, encoding='utf-8')
            self.run_cli(self.diff, ok=2)

    def test_add_delete_and_newline_markers(self):
        self.diff.write_text('--- /dev/null\n+++ new.txt\n@@ -0,0 +1 @@\n+hi\n'
                             '\\ No newline at end of file\n--- gone.txt\n'
                             '+++ /dev/null\n@@ -1 +0,0 @@\n-bye\n', encoding='utf-8')
        out = self.run_cli(self.diff)
        self.assertIn('new.txt\t+1\t-0', out)
        self.assertIn('gone.txt\t+0\t-1', out)

    def test_spaces_quoted_unicode_and_mixed_quotes(self):
        fixtures = [
            ('diff --git a/space name.txt b/space name.txt', 'a/space name.txt', 'b/space name.txt', 'space name.txt'),
            ('diff --git "a/\\303\\251.txt" "b/\\303\\251.txt"', '"a/\\303\\251.txt"', '"b/\\303\\251.txt"', 'é.txt'),
            ('diff --git a/old "b/\\303\\251.txt"', 'a/old', '"b/\\303\\251.txt"', 'é.txt'),
            ('diff --git "a/\\303\\251.txt" b/new name', '"a/\\303\\251.txt"', 'b/new name', 'new name'),
        ]
        for header, old, new, expected in fixtures:
            self.diff.write_text(header + '\n--- ' + old + '\n+++ ' + new + '\n@@ -1 +1 @@\n-old\n+new\n', encoding='utf-8')
            self.assertIn(expected, self.run_cli(self.diff))

    def test_hunk_ranges(self):
        out = self.run_cli(self.diff, '--hunks')
        self.assertIn('hunk 2 old=8,1 new=8,1', out)
        self.assertIn('hunk 1 old=1,2 new=1,2', out)
    def test_include_glob(self):
        out = self.run_cli(self.diff, '--include', 'src/*')
        self.assertIn('src/a.py', out)
        self.assertNotIn('docs/a.md', out)
        self.assertEqual(self.run_cli(self.diff, '--include', 'SRC/*'), '')
    def test_exclude_glob(self):
        out = self.run_cli(self.diff, '--include', '*', '--exclude', 'docs/*')
        self.assertIn('src/a.py', out)
        self.assertNotIn('docs/a.md', out)
    def test_exact_hunk_selection(self):
        out = self.run_cli(self.diff, '--select', 'src/a.py:2')
        self.assertIn('src/a.py\t+1\t-1', out)
        self.assertIn('hunk 2 old=8,1', out)
        self.assertNotIn('hunk 1 ', out)
        self.assertIn('-again\n+next', out)
        self.run_cli(self.diff, '--select', 'src/a.py:9', ok=2)
    def test_byte_budget_and_oversized_hunk(self):
        out = self.run_cli(self.diff, '--budget', '250')
        self.assertIn('Hunk: 1:1', out)
        self.assertIn('Hunk: 1:2', out)
        self.assertGreater(out.count('# hunkparcel review'), 1)
        tiny = self.run_cli(self.diff, '--budget', '1')
        self.assertEqual(tiny.count('Oversized: yes'), 3)
        self.run_cli(self.diff, '--budget', '0', ok=2)
        self.diff.write_text(SAMPLE.replace('+new', '+中文'), encoding='utf-8')
        self.assertIn('中文', self.run_cli(self.diff, '--budget', '250'))
    def test_json_index_and_exact_budget_bytes(self):
        data = json.loads(self.run_cli(self.diff, '--json', '--budget', '260'))
        self.assertEqual(data['schema'], 1)
        self.assertEqual(data['files'][0]['hunks'][1]['old_range'], [8, 1])
        self.assertEqual(data['source_sha256'], hashlib.sha256(SAMPLE.encode()).hexdigest())
        for parcel in data['parcels']:
            self.assertEqual(parcel['bytes'], len(parcel['content'].encode('utf-8')))
            self.assertTrue(parcel['oversized'] or parcel['bytes'] <= 260)
            if parcel['oversized']:
                self.assertEqual(len(parcel['hunks']), 1)
    def test_markdown_dynamic_fences(self):
        self.diff.write_text(SAMPLE.replace('+new', '+```` injected'), encoding='utf-8')
        out = self.run_cli(self.diff, '--markdown')
        self.assertIn('`````diff', out)
        self.assertIn('+```` injected', out)
        data = json.loads(self.run_cli(self.diff, '--markdown', '--json', '--budget', '200'))
        for parcel in data['parcels']:
            self.assertTrue(parcel['oversized'] or parcel['bytes'] <= 200)
    def test_stdin_pipeline(self):
        out = self.run_cli('-', '--hunks', text=SAMPLE)
        self.assertIn('src/a.py', out)
        self.run_cli('-', text='', ok=2)
    def test_export_integrity_and_directory_protection(self):
        target = self.root / 'review'
        manifest = json.loads(self.run_cli(self.diff, '--output', target, '--budget', '250'))
        self.assertGreater(len(manifest['parcels']), 1)
        for parcel in manifest['parcels']:
            data = (target / parcel['file']).read_bytes()
            self.assertEqual(parcel['sha256'], hashlib.sha256(data).hexdigest())
            self.assertEqual(parcel['bytes'], len(data))
        sentinel = target / 'sentinel'
        sentinel.write_text('preserve', encoding='utf-8')
        self.run_cli(self.diff, '--output', target, ok=2)
        self.assertEqual(sentinel.read_text(), 'preserve')
        empty = self.root / 'empty'
        empty.mkdir()
        self.run_cli(self.diff, '--output', empty, ok=2)
        self.assertEqual(list(empty.iterdir()), [])
    def test_rename_and_copy_metadata(self):
        for operation in ('rename', 'copy'):
            self.diff.write_text('diff --git a/old.txt b/new.txt\nsimilarity index 100%\n'
                                 + operation + ' from old.txt\n' + operation + ' to new.txt\n', encoding='utf-8')
            data = json.loads(self.run_cli(self.diff, '--json'))
            entry = data['files'][0]
            self.assertEqual(entry['operation'], operation)
            self.assertEqual((entry['old_path'], entry['new_path']), ('old.txt', 'new.txt'))
            self.assertEqual(entry['added'], 0)
            view = self.run_cli(self.diff, '--markdown')
            self.assertIn(operation + ' from old.txt', view)
        self.diff.write_text('diff --git a/a b/b\nrename from a\n', encoding='utf-8')
        self.run_cli(self.diff, '--json', ok=2)
    def test_binary_metadata_does_not_count_payload(self):
        for payload in ('Binary files a/image.bin and b/image.bin differ\n',
                        'GIT binary patch\nliteral 0\nHcmV?d00001\n\n'):
            self.diff.write_text('diff --git a/image.bin b/image.bin\nindex 123..456 100644\n' + payload, encoding='utf-8')
            data = json.loads(self.run_cli(self.diff, '--json'))
            self.assertTrue(data['files'][0]['binary'])
            self.assertEqual(data['files'][0]['added'], 0)
            out = self.run_cli(self.diff, '--markdown')
            self.assertIn('metadata only', out)
            self.assertNotIn('HcmV?d00001', out)
    def test_mode_only_and_incomplete_mode(self):
        self.diff.write_text('diff --git a/tool b/tool\nold mode 100644\nnew mode 100755\n', encoding='utf-8')
        data = json.loads(self.run_cli(self.diff, '--json'))
        self.assertTrue(data['files'][0]['mode_only'])
        self.assertEqual(data['files'][0]['added'], 0)
        self.assertIn('new mode 100755', self.run_cli(self.diff, '--markdown'))
        self.diff.write_text('diff --git a/tool b/tool\nold mode 100644\n', encoding='utf-8')
        self.run_cli(self.diff, ok=2)
        self.diff.write_text('diff --git a/empty b/empty\nnew file mode 100644\nindex 000..e69\n', encoding='utf-8')
        self.assertTrue(json.loads(self.run_cli(self.diff, '--json'))['files'][0]['empty_file'])
    def test_path_prefix_groups(self):
        data = json.loads(self.run_cli(self.diff, '--json', '--group-depth', '1'))
        self.assertEqual(len(data['parcels']), 2)
        self.assertEqual(data['parcels'][0]['group'], 'src')
        self.assertEqual(data['parcels'][1]['group'], 'docs')
        self.assertEqual(data['parcels'][0]['hunks'], ['1:1', '1:2'])
    def test_context_view_omission_is_explicit(self):
        body = '--- a/x\n+++ b/x\n@@ -1,7 +1,7 @@\n a\n b\n c\n-old\n+new\n d\n e\n f\n'
        self.diff.write_text(body, encoding='utf-8')
        out = self.run_cli(self.diff, '--markdown', '--context', '1')
        self.assertEqual(out.count('2 context lines omitted'), 2)
        self.assertIn(' c\n-old\n+new\n d', out)
        self.assertIn('@@ -1,7 +1,7 @@', out)
        self.run_cli(self.diff, '--context', '-1', ok=2)
    def test_locate_old_and_new_ranges(self):
        data = json.loads(self.run_cli(self.diff, '--json', '--locate', 'src/a.py:new:8'))
        self.assertEqual([h['index'] for h in data['files'][0]['hunks']], [2])
        self.assertEqual(data['files'][0]['added'], 1)
        self.run_cli(self.diff, '--locate', 'src/a.py:old:3', ok=2)
        self.diff.write_text('--- /dev/null\n+++ a\n@@ -0,0 +1 @@\n+hello\n', encoding='utf-8')
        self.run_cli(self.diff, '--locate', 'a:old:1', ok=2)
        self.assertIn('hunk 1', self.run_cli(self.diff, '--locate', 'a:new:1'))
    def test_fingerprints_are_content_stable(self):
        first = json.loads(self.run_cli(self.diff, '--json'))
        original = first['files'][0]['hunks'][1]['fingerprint']
        self.diff.write_text(SAMPLE.replace('src/a.py', 'moved/a.py').replace('@@ -8 +8 @@', '@@ -80 +90 @@'), encoding='utf-8')
        second = json.loads(self.run_cli(self.diff, '--json', '--context', '0'))
        self.assertEqual(original, second['files'][0]['hunks'][1]['fingerprint'])
        self.assertRegex(original, r'^[0-9a-f]{64}$')
        self.assertEqual(original, hashlib.sha256(b'-again\n+next\n').hexdigest())
    def test_fingerprint_selection_and_duplicate_occurrences(self):
        duplicate = SAMPLE.replace('-first\n+last', '-again\n+next')
        self.diff.write_text(duplicate, encoding='utf-8')
        data = json.loads(self.run_cli(self.diff, '--json'))
        fingerprint = data['files'][0]['hunks'][1]['fingerprint']
        ledger = self.root / 'pending.txt'
        ledger.write_text('# pending\n' + fingerprint + '\n', encoding='utf-8')
        selected = json.loads(self.run_cli(self.diff, '--json', '--fingerprints', ledger))
        self.assertEqual([h['id'] for f in selected['files'] for h in f['hunks']], ['1:2', '2:1'])
        self.assertEqual(selected['files'][0]['added'], 1)
        ledger.write_text('0' * 64, encoding='utf-8')
        self.run_cli(self.diff, '--fingerprints', ledger, ok=2)
    def test_verify_export_tamper_missing_and_unsafe_manifest(self):
        target = self.root / 'review'
        self.run_cli(self.diff, '--output', target, '--budget', '200')
        self.assertTrue(json.loads(self.run_cli('--verify', target))['verified'])
        parcel = target / 'parcel-0001.md'
        data = parcel.read_bytes()
        parcel.write_bytes(data + b'tamper')
        self.run_cli('--verify', target, ok=2)
        parcel.write_bytes(data)
        parcel.unlink()
        self.run_cli('--verify', target, ok=2)
        parcel.write_bytes(data)
        manifest_path = target / 'manifest.json'
        manifest = json.loads(manifest_path.read_text(encoding='utf-8'))
        manifest['parcels'][0]['file'] = '../outside'
        manifest_path.write_text(json.dumps(manifest), encoding='utf-8')
        self.run_cli('--verify', target, ok=2)
        self.run_cli(self.diff, '--verify', target, ok=2)
    def test_coverage_counts_duplicate_content_separately(self):
        self.diff.write_text(SAMPLE.replace('-first\n+last', '-again\n+next'), encoding='utf-8')
        data = json.loads(self.run_cli(self.diff, '--json'))
        ledger = self.root / 'reviewed.json'
        value = {'schema': 1, 'source_sha256': data['source_sha256'], 'reviewed': ['1:1', '1:2']}
        ledger.write_text(json.dumps(value), encoding='utf-8')
        report = json.loads(self.run_cli(self.diff, '--coverage', ledger, ok=1))
        self.assertEqual(report['unreviewed'], ['2:1'])
        value['reviewed'].append('2:1')
        ledger.write_text(json.dumps(value), encoding='utf-8')
        self.assertTrue(json.loads(self.run_cli(self.diff, '--coverage', ledger))['complete'])
        self.run_cli(self.diff, '--coverage', ledger, '--include', 'src/*', ok=2)
        value['source_sha256'] = '0' * 64
        ledger.write_text(json.dumps(value), encoding='utf-8')
        self.run_cli(self.diff, '--coverage', ledger, ok=2)
    def test_review_bare_paths_and_quoted_separator(self):
        self.diff.write_text('--- a/file.txt\n+++ b/file.txt\n@@ -1 +1 @@\n-old\n+new\n', encoding='utf-8')
        self.assertIn('b/file.txt\t+1\t-1', self.run_cli(self.diff))
        self.diff.write_text('diff --git a/old "b/\\303\\251 b/file"\n--- a/old\n+++ "b/\\303\\251 b/file"\n@@ -1 +1 @@\n-old\n+new\n', encoding='utf-8')
        self.assertIn('é b/file\t+1\t-1', self.run_cli(self.diff))

    def test_review_empty_anchor_alignment(self):
        self.diff.write_text('--- file\n+++ file\n@@ -1 +1 @@\n-old\n+new\n@@ -1,0 +2 @@\n+next\n', encoding='utf-8')
        self.assertIn('file\t+2\t-1', self.run_cli(self.diff))

    def test_raw_null_header_and_git_identity(self):
        from hunkparcel import DiffError, parse_diff
        addition = '@@ -0,0 +1 @@\n+new\n'
        deletion = '@@ -1 +0,0 @@\n-old\n'
        for header in [
                'diff --git a/x b/y\n--- a//dev/null\n+++ b/y',
                'diff --git a//dev/null b/y\n--- /dev/null\n+++ b/y',
                'diff --git a/x b/y\n--- /dev/null\n+++ b/y',
                'diff --git a/y b/y\n--- /dev/null\n+++ y',
                '--- "/dev/null"\n+++ y',
                r'--- "\057dev/null"' + '\n+++ y']:
            with self.subTest(header=header), self.assertRaises(DiffError):
                parse_diff(header + '\n' + addition)
        for header in ['diff --git a/x b/y\n--- a/x\n+++ b//dev/null',
                       'diff --git a/x b/y\n--- a/x\n+++ /dev/null',
                       'diff --git a/x b//dev/null\n--- a/x\n+++ /dev/null']:
            with self.subTest(header=header), self.assertRaises(DiffError):
                parse_diff(header + '\n' + deletion)
        self.assertEqual(parse_diff('diff --git a/x b/x\n--- /dev/null\tstamp\n+++ b/x\n' + addition)[0]['path'], 'x')
        self.assertEqual(parse_diff('diff --git a/x b/x\n--- a/x\n+++ /dev/null\n' + deletion)[0]['path'], 'x')
        self.assertEqual(parse_diff('--- /dev/null\n+++ dev/null\n' + addition)[0]['new_path'], 'dev/null')

    def test_complete_quoted_atom(self):
        from hunkparcel import DiffError, parse_diff
        body = '@@ -1 +1 @@\n-old\n+new\n'
        for header in ['diff --git a/x "b/fi"le"\n--- a/x\n+++ "b/fi"le"',
                       '--- x\n+++ "fi"le"',
                       '--- "fi"le"\n+++ x',
                       '--- x\n+++ "fi""le"']:
            with self.subTest(header=header), self.assertRaises(DiffError):
                parse_diff(header + '\n' + body)
        atom = r'"b/fi\"le"'
        self.assertEqual(parse_diff('diff --git a/x ' + atom + '\n--- a/x\n+++ ' + atom + '\tstamp\n' + body)[0]['path'], 'fi"le')

    def test_eof_empty_anchor_on_each_side(self):
        from hunkparcel import DiffError, parse_diff
        start = '--- x\n+++ x\n@@ -6 +6 @@\n'
        for initial, invalid, valid in [
                ('-old\n\\ No newline at end of file\n+new\n', '@@ -7,0 +7 @@\n+more\n', '@@ -6,0 +7 @@\n+more\n'),
                ('-old\n+new\n\\ No newline at end of file\n', '@@ -7 +7,0 @@\n-more\n', '@@ -7 +6,0 @@\n-more\n')]:
            with self.subTest(initial=initial):
                with self.assertRaises(DiffError):
                    parse_diff(start + initial + invalid)
                self.assertEqual(len(parse_diff(start + initial + valid)[0]['hunks']), 2)

    def test_review_absent_sides_and_eof(self):
        invalid = [
            '--- /dev/null\n+++ x\n@@ -1 +1 @@\n-old\n+new\n',
            '--- x\n+++ /dev/null\n@@ -1 +1 @@\n-old\n+new\n',
            '--- /dev/null\n+++ x\n@@ -2,0 +1 @@\n+new\n',
            '--- x\n+++ x\n@@ -1,2 +1,2 @@\n-old\n\\ No newline at end of file\n-more\n+new\n+more\n',
            '--- x\n+++ x\n@@ -1 +1 @@\n-old\n+new\n\\ No newline at end of file\n@@ -2 +2 @@\n-old2\n+new2\n',
        ]
        for diff in invalid:
            self.diff.write_text(diff, encoding='utf-8')
            self.run_cli(self.diff, ok=2)
        self.diff.write_text('--- x\n+++ x\n@@ -1 +1,2 @@\n-old\n\\ No newline at end of file\n+new\n+more\n\\ No newline at end of file\n', encoding='utf-8')
        self.assertIn('x\t+2\t-1', self.run_cli(self.diff))

    def test_review_ambiguous_same_path_hunk_selection(self):
        self.diff.write_text('--- tool\n+++ /dev/null\n@@ -1 +0,0 @@\n-old\n--- /dev/null\n+++ tool\n@@ -0,0 +1 @@\n+new\n', encoding='utf-8')
        self.run_cli(self.diff, '--select', 'tool:1', ok=2)

    def test_review_binary_boundaries_and_absent_sides(self):
        self.diff.write_text('diff --git a//dev/null b//dev/null\nBinary files a/x and b/x differ\n', encoding='utf-8')
        self.run_cli(self.diff, '--json', ok=2)
        prefix = 'diff --git a/image b/image\nnew file mode 100644\nindex 000..123\nGIT binary patch\nliteral 0\nHcmV?d00001\n\n'
        bare = '--- later\n+++ later\n@@ -1 +1 @@\n-old\n+new\n'
        self.diff.write_text(prefix + bare, encoding='utf-8')
        data = json.loads(self.run_cli(self.diff, '--json'))
        self.assertEqual(len(data['files']), 2)
        self.assertIsNone(data['files'][0]['old_path'])
        self.assertEqual(data['files'][1]['added'], 1)
        self.diff.write_text(prefix + 'unexpected payload trailer\n', encoding='utf-8')
        self.run_cli(self.diff, '--json', ok=2)
        for operation, missing in [('new file', 'old_path'), ('deleted file', 'new_path')]:
            self.diff.write_text('diff --git a/image b/image\n' + operation + ' mode 100644\nBinary files a/image and b/image differ\n', encoding='utf-8')
            entry = json.loads(self.run_cli(self.diff, '--json'))['files'][0]
            self.assertIsNone(entry[missing])
        self.diff.write_text('diff --git a/image b/image\nnew file mode 100644\ndeleted file mode 100644\nBinary files a/image and b/image differ\n', encoding='utf-8')
        self.run_cli(self.diff, '--json', ok=2)

    def test_review_empty_file_sides_and_conflicting_operations(self):
        for operation, missing in [('new file', 'old_path'), ('deleted file', 'new_path')]:
            self.diff.write_text('diff --git a/empty b/empty\n' + operation + ' mode 100644\nindex 000..e69\n', encoding='utf-8')
            entry = json.loads(self.run_cli(self.diff, '--json'))['files'][0]
            self.assertIsNone(entry[missing])
        self.diff.write_text('diff --git a/a b/b\nnew file mode 100644\nrename from a\nrename to b\n', encoding='utf-8')
        self.run_cli(self.diff, '--json', ok=2)

    def test_review_context_zero_keeps_eof_owner(self):
        self.diff.write_text('--- x\n+++ x\n@@ -1,2 +1,2 @@\n-old\n+new\n same\n\\ No newline at end of file\n', encoding='utf-8')
        self.assertIn(' same\n\\ No newline', self.run_cli(self.diff, '--markdown', '--context', '0'))

    def test_review_independent_selectors_intersect(self):
        data = json.loads(self.run_cli(self.diff, '--json', '--select', 'src/a.py:1', '--locate', 'src/a.py:new:8'))
        self.assertEqual(data['files'], [])

    def test_review_independent_fingerprint_intersection(self):
        data = json.loads(self.run_cli(self.diff, '--json'))
        ledger = self.root / 'fingerprints.txt'
        ledger.write_text(data['files'][0]['hunks'][1]['fingerprint'], encoding='utf-8')
        result = json.loads(self.run_cli(self.diff, '--json', '--select', 'src/a.py:1', '--fingerprints', ledger))
        self.assertEqual(result['files'], [])

    def test_strict_manifest_keys_and_ascii_fields(self):
        target = self.root / 'review'
        self.run_cli(self.diff, '--output', target)
        path = target / 'manifest.json'
        raw = path.read_text(encoding='utf-8')
        for old, new in [('"schema": 1', '"schema": 99, "schema": 1'),
                         ('"version": "', '"version": "٢'),
                         ('"1:1"', '"1٢:1"'), ('"1:1"', '"1:1٢"')]:
            with self.subTest(new=new):
                self.assertIn(old, raw)
                path.write_text(raw.replace(old, new), encoding='utf-8')
                self.run_cli('--verify', target, ok=2)
    def test_review_verify_semantic_limits(self):
        target = self.root / 'review'
        self.run_cli(self.diff, '--output', target, '--budget', '250')
        path = target / 'manifest.json'
        original = json.loads(path.read_text(encoding='utf-8'))
        for mutation in ('version', 'duplicate', 'oversized'):
            manifest = json.loads(json.dumps(original))
            if mutation == 'version':
                del manifest['version']
            elif mutation == 'duplicate':
                manifest['parcels'][0]['hunks'].append(manifest['parcels'][0]['hunks'][0])
            else:
                manifest['parcels'][0]['oversized'] = not manifest['parcels'][0]['oversized']
            path.write_text(json.dumps(manifest), encoding='utf-8')
            self.run_cli('--verify', target, ok=2)
        path.write_text(json.dumps(original), encoding='utf-8')
        result = json.loads(self.run_cli('--verify', target))
        self.assertEqual(result['verification_scope'], 'parcel-bytes-and-declared-metadata')

    def test_review_duplicate_json_object_keys_rejected(self):
        target = self.root / 'review'
        self.run_cli(self.diff, '--output', target)
        path = target / 'manifest.json'
        raw = path.read_text(encoding='utf-8')
        path.write_text(raw.replace('"schema": 1', '"schema": 99, "schema": 1'), encoding='utf-8')
        self.run_cli('--verify', target, ok=2)
        data = json.loads(self.run_cli(self.diff, '--json'))
        ledger = self.root / 'reviewed.json'
        ledger.write_text('{"schema":99,"schema":1,"source_sha256":"' + data['source_sha256'] + '","reviewed":[]}', encoding='utf-8')
        self.run_cli(self.diff, '--coverage', ledger, ok=2)
    # TESTS



    def test_coverage_template_is_complete_source_summary_without_review_claims(self):
        metadata = 'diff --git a/mode b/mode\nold mode 100644\nnew mode 100755\n'
        self.diff.write_text(SAMPLE + metadata, encoding='utf-8')
        out = self.run_cli(self.diff, '--coverage-template')
        value = json.loads(out)
        self.assertEqual(value['reviewed'], [])
        self.assertEqual(value['schema'], 1)
        self.assertEqual(value['source_sha256'], hashlib.sha256((SAMPLE + metadata).encode()).hexdigest())
        summary = value['source_summary']
        self.assertEqual(summary['total_hunks'], 3)
        self.assertEqual([f['file_index'] for f in summary['files']], [1, 2, 3])
        self.assertEqual([h['id'] for f in summary['files'] for h in f['hunks']], ['1:1', '1:2', '2:1'])
        self.assertEqual(summary['files'][0]['hunks'][0]['old_range'], [1, 2])
        self.assertEqual(summary['files'][0]['hunks'][0]['added'], 1)
        self.assertEqual(summary['files'][0]['hunks'][0]['deleted'], 1)
        self.assertEqual(summary['files'][0]['hunks'][0]['header'], '@@ -1,2 +1,2 @@')
        self.assertEqual(summary['files'][2]['metadata'], ['old mode 100644', 'new mode 100755'])
        self.assertEqual(summary['metadata_only_files'], ['mode'])
        self.assertEqual(len(list(self.root.iterdir())), 1)
        ledger = self.root / 'coverage.json'
        ledger.write_text(out, encoding='utf-8')
        report = json.loads(self.run_cli(self.diff, '--coverage', ledger, ok=1))
        self.assertEqual(report['unreviewed'], ['1:1', '1:2', '2:1'])
        value['reviewed'] = ['1:1', '2:1']
        ledger.write_text(json.dumps(value), encoding='utf-8')
        self.assertEqual(json.loads(self.run_cli(self.diff, '--coverage', ledger, ok=1))['unreviewed'], ['1:2'])
        value['reviewed'].append('1:2')
        ledger.write_text(json.dumps(value), encoding='utf-8')
        self.assertTrue(json.loads(self.run_cli(self.diff, '--coverage', ledger))['complete'])
        self.diff.write_text(SAMPLE, encoding='utf-8')
        self.run_cli(self.diff, '--coverage', ledger, ok=2)

    def test_coverage_template_never_filters_source_and_matches_stdin(self):
        value = json.loads(self.run_cli(self.diff, '--coverage-template'))
        self.assertEqual(json.loads(self.run_cli('-', '--coverage-template', text=SAMPLE)), value)
        for option in (('--include', 'src/*'), ('--exclude', 'docs/*'), ('--select', 'src/a.py:1'),
                       ('--locate', 'src/a.py:old:1'), ('--fingerprints', self.root / 'ids'),
                       ('--output', self.root / 'new'), ('--context', '0'), ('--budget', '100'),
                       ('--group-depth', '1'), ('--markdown',), ('--hunks',),
                       ('--coverage', self.root / 'ledger'), ('--verify', self.root / 'parcel')):
            self.run_cli(self.diff, '--coverage-template', *option, ok=2)
        self.assertFalse((self.root / 'new').exists())
        self.diff.write_text(SAMPLE.replace('-first\n+last', '-again\n+next'), encoding='utf-8')
        summary = json.loads(self.run_cli(self.diff, '--coverage-template'))['source_summary']
        first, second = summary['files'][0]['hunks'][1], summary['files'][1]['hunks'][0]
        self.assertEqual(first['fingerprint'], second['fingerprint'])
        self.assertNotEqual(first['id'], second['id'])
        self.diff.write_text('diff --git a/mode b/mode\nold mode 100644\nnew mode 100755\n', encoding='utf-8')
        ledger = self.root / 'empty-ledger.json'
        ledger.write_text(self.run_cli(self.diff, '--coverage-template'), encoding='utf-8')
        report = json.loads(self.run_cli(self.diff, '--coverage', ledger))
        self.assertTrue(report['complete'])
        self.assertEqual(report['metadata_only_files'], ['mode'])

if __name__ == '__main__':
    unittest.main()
