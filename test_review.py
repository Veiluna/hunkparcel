import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parent / 'hunkparcel.py'


class ReviewAcceptance(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *args, ok=0):
        result = subprocess.run([sys.executable, str(CLI), *map(str, args)],
                                cwd=self.root, capture_output=True, encoding='utf-8')
        self.assertEqual(result.returncode, ok, result.stderr + result.stdout)
        return result

    def report(self, *args):
        return json.loads(self.cli('--demo', '--analyze', 'file-workload', *args).stdout)

    def test_source_scope_and_same_size_selection(self):
        full = self.report()
        self.assertEqual(full['scope'], {'kind': 'full-source', 'file_occurrence_ids': [1, 2, 3, 4, 5, 6],
                                        'hunk_occurrence_ids': ['1:1', '1:2', '2:1', '3:1']})
        matched_all = self.report('--include', '*')
        self.assertEqual(matched_all['scope']['kind'], 'filtered-selected')
        self.assertEqual(full['scope']['hunk_occurrence_ids'], matched_all['scope']['hunk_occurrence_ids'])
        first = self.report('--select', 'src/app.py:1')
        second = self.report('--select', 'src/app.py:2')
        self.assertEqual(first['known_added'] + first['known_deleted'], second['known_added'] + second['known_deleted'])
        self.assertEqual(first['scope']['hunk_occurrence_ids'], ['1:1'])
        self.assertEqual(second['scope']['hunk_occurrence_ids'], ['1:2'])
        empty = self.report('--include', 'PRIVATE_QUERY_UNMATCHED')
        self.assertEqual(empty['scope'], {'kind': 'filtered-selected', 'file_occurrence_ids': [], 'hunk_occurrence_ids': []})
        self.assertNotIn('PRIVATE_QUERY_UNMATCHED', json.dumps(empty))

    def test_demo_legacy_json_provenance_and_user_format(self):
        for flag in ('--json', '--coverage-template'):
            report = json.loads(self.cli('--demo', flag).stdout)
            self.assertEqual(report['input_kind'], 'synthetic-demo')
        target = self.root / 'parcels'
        report = json.loads(self.cli('--demo', '--output', target).stdout)
        self.assertEqual(report['input_kind'], 'synthetic-demo')
        self.assertEqual(json.loads((target / 'manifest.json').read_text(encoding='utf-8'))['input_kind'], 'synthetic-demo')
        source = self.root / 'user.diff'
        source.write_text('--- x\n+++ x\n@@ -1 +1 @@\n-a\n+b\n'.replace('\n', '\n'), encoding='utf-8')
        legacy = json.loads(self.cli(source, '--json').stdout)
        self.assertNotIn('input_kind', legacy)
        self.assertEqual(set(legacy), {'schema', 'version', 'source_sha256', 'files', 'parcels'})
        template = json.loads(self.cli(source, '--coverage-template').stdout)
        self.assertNotIn('input_kind', template)

    def test_source_hash_line_ending_basis(self):
        source = self.root / 'input.diff'
        patch = '--- x\n+++ x\n@@ -1 +1 @@\n-a\n+b\n'.replace('\n', '\n')
        reports = []
        for value in (patch, patch.replace('\n', '\r\n')):
            source.write_bytes(value.encode('utf-8'))
            reports.append(json.loads(self.cli(source, '--analyze', 'file-workload').stdout))
        self.assertEqual(reports[0]['source_sha256'], reports[1]['source_sha256'])
        self.assertEqual(reports[0]['source_sha256_basis'], 'UTF-8-input-with-CRLF-normalized-to-LF')

    def test_rename_old_locator_uses_displayed_destination(self):
        source = self.root / 'rename.diff'
        source.write_text('diff --git a/old.py b/new.py\nsimilarity index 50%\nrename from old.py\nrename to new.py\n--- a/old.py\n+++ b/new.py\n@@ -1 +1 @@\n-a\n+b\n'.replace('\n', '\n'), encoding='utf-8')
        result = json.loads(self.cli(source, '--analyze', 'changed-lines', '--locate', 'new.py:old:1').stdout)
        self.assertEqual(result['scope']['hunk_occurrence_ids'], ['1:1'])
        self.assertEqual(result['analyses']['changed-lines']['locations'][0]['path'], 'old.py')
        self.cli(source, '--analyze', 'changed-lines', '--locate', 'old.py:old:1', ok=2)

    def test_duplicate_fingerprints_normalize_crlf_body(self):
        source = self.root / 'duplicate.diff'
        patch = '--- x\n+++ x\n@@ -1 +1 @@\n-a\n+b\n--- y\n+++ y\n@@ -1 +1 @@\n-a\n+b\n'.replace('\n', '\n')
        reports = []
        for value in (patch, patch.replace('\n', '\r\n')):
            source.write_bytes(value.encode('utf-8'))
            reports.append(json.loads(self.cli(source, '--analyze', 'duplicate-hunks').stdout))
        self.assertEqual(reports[0]['source_sha256'], reports[1]['source_sha256'])
        self.assertEqual(reports[0]['analyses'], reports[1]['analyses'])
        self.assertEqual(reports[0]['analyses']['duplicate-hunks']['fingerprint_basis'],
                         'UTF-8-hunk-body-with-CRLF-normalized-to-LF-and-final-LF')

    def test_budget_gate_scope_records_actual_occurrences(self):
        full = json.loads(self.cli('--demo', '--analyze', 'change-budget', ok=1).stdout)
        self.assertEqual(full['analyses']['change-budget']['gate_scope'], full['scope'])
        self.assertEqual(full['scope']['kind'], 'full-source')
        one = json.loads(self.cli('--demo', '--analyze', 'change-budget', '--select', 'src/app.py:1').stdout)
        two = json.loads(self.cli('--demo', '--analyze', 'change-budget', '--select', 'src/app.py:2').stdout)
        self.assertEqual(one['analyses']['change-budget']['known_changed_lines'], two['analyses']['change-budget']['known_changed_lines'])
        self.assertNotEqual(one['analyses']['change-budget']['gate_scope'], two['analyses']['change-budget']['gate_scope'])

    def test_analysis_error_omits_malformed_patch_text(self):
        source = self.root / 'broken.diff'
        source.write_text('--- x\n+++ x\n@@ -1 +1 @@\n-a\n+b\nSECRET_RAW_BODY_TOKEN\n'.replace('\n', '\n'), encoding='utf-8')
        result = self.cli(source, '--analyze', 'handoff', ok=2)
        self.assertEqual(result.stdout, '')
        self.assertNotIn('SECRET_RAW_BODY_TOKEN', result.stderr)
        self.assertIn('invalid analysis input', result.stderr)
        result = json.loads(self.cli('--demo', '--analyze', 'handoff').stdout)
        self.assertEqual(result['analyses']['handoff']['fingerprint_basis'],
                         'UTF-8-hunk-body-with-CRLF-normalized-to-LF-and-final-LF')
