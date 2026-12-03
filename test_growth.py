import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

CLI = Path(__file__).resolve().parent / 'hunkparcel.py'


class GrowthAcceptance(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name)
        self.diff = self.root / 'input.diff'

    def tearDown(self):
        self.tmp.cleanup()

    def cli(self, *args, ok=0):
        result = subprocess.run([sys.executable, str(CLI), *map(str, args)],
                                cwd=self.root, capture_output=True, encoding='utf-8')
        self.assertEqual(result.returncode, ok, result.stderr + result.stdout)
        return result

    def demo(self, *modes):
        args = ['--demo']
        for mode in modes:
            args.extend(['--analyze', mode])
        return json.loads(self.cli(*args).stdout)


    def test_file_workload(self):
        report = self.demo('file-workload')
        rows = report['analyses']['file-workload']['files']
        self.assertEqual((report['file_occurrences'], report['text_hunks']), (6, 4))
        self.assertEqual((report['known_added'], report['known_deleted']), (4, 4))
        self.assertEqual(rows[0]['changed'], 4)
        self.assertIsNone(rows[3]['added'])
        self.assertIsNone(rows[3]['changed'])
        self.assertEqual(rows[4]['changed'], 0)
        self.assertEqual(report['input_kind'], 'synthetic-demo')
        self.assertEqual(report['human_review'], 'not_recorded')
        self.assertTrue(report['next_steps'])
        self.cli('--demo', 'other.diff', ok=2)
        self.cli('--demo', '--analyze', 'file-workload', '--markdown', ok=2)
        self.cli('--demo', '--verify', self.root, ok=2)
        self.cli('--demo', '--analyze', 'file-workload', '--coverage-template', ok=2)
        empty = self.cli('--demo', '--analyze', 'file-workload', '--include', 'absent/*')
        self.assertEqual(json.loads(empty.stdout)['file_occurrences'], 0)
        self.assertEqual(self.demo()['analyses'], report['analyses'])
        self.assertIn('src/app.py', self.cli('--demo', '--hunks').stdout)
        self.assertEqual(json.loads(self.cli('--demo', '--json').stdout)['schema'], 1)
        self.diff.write_text('--- x\n+++ x\n@@ -1 +1 @@\n-a\n+b\n' * 2, encoding='utf-8')
        repeated = json.loads(self.cli(self.diff, '--analyze', 'file-workload').stdout)
        self.assertEqual([r['file_index'] for r in repeated['analyses']['file-workload']['files']], [1, 2])
        self.assertEqual(repeated['input_kind'], 'user-diff')
        self.diff.write_text('', encoding='utf-8')
        self.cli(self.diff, '--analyze', 'file-workload', ok=2)

    def test_directory_workload(self):
        groups = self.demo('directory-workload')['analyses']['directory-workload']['groups']
        rows = {r['group']: r for r in groups}
        self.assertEqual(rows['src']['known_added'], 4)
        self.assertEqual(rows['assets']['unknown_binary_files'], 1)
        self.assertEqual(rows['.']['file_occurrences'], 1)
        self.assertEqual(self.demo('file-workload', 'directory-workload')['file_occurrences'], 6)

    def test_extension_workload(self):
        rows = {r['group']: r for r in self.demo('extension-workload')['analyses']['extension-workload']['groups']}
        self.assertEqual(rows['.py']['known_added'], 4)
        self.assertEqual(rows['.bin']['unknown_binary_files'], 1)
        self.assertEqual(rows['(none)']['file_occurrences'], 1)
        self.diff.write_text('--- .gitignore\n+++ .gitignore\n@@ -1 +1 @@\n-a\n+b\n', encoding='utf-8')
        rows = json.loads(self.cli(self.diff, '--analyze', 'extension-workload').stdout)['analyses']['extension-workload']['groups']
        self.assertEqual(rows[0]['group'], '(none)')

    def test_change_types(self):
        analysis = self.demo('change-types')['analyses']['change-types']
        self.assertEqual(analysis['counts'], {'modify': 2, 'delete': 1, 'binary': 1, 'mode': 1, 'add': 1})
        self.assertEqual(sum(analysis['counts'].values()), analysis['denominator'])
        self.diff.write_text('diff --git a/old b/new\nsimilarity index 100%\nrename from old\nrename to new\n', encoding='utf-8')
        result = json.loads(self.cli(self.diff, '--analyze', 'change-types').stdout)
        self.assertEqual(result['analyses']['change-types']['counts'], {'rename': 1})

    def test_hunk_sizes(self):
        self.assertEqual(self.demo('hunk-sizes')['analyses']['hunk-sizes']['buckets'], [{'changed': 2, 'hunks': 4}])
        empty = json.loads(self.cli('--demo', '--analyze', 'hunk-sizes', '--include', 'missing').stdout)
        self.assertEqual(empty['analyses']['hunk-sizes']['buckets'], [])

    def test_hunk_bias(self):
        rows = self.demo('hunk-bias')['analyses']['hunk-bias']['hunks']
        self.assertEqual([r['bias'] for r in rows], ['balanced', 'addition-heavy', 'balanced', 'deletion-heavy'])
        self.assertEqual([r['addition_share'] for r in rows], [0.5, 1, 0.5, 0])

    def test_context_share(self):
        result = self.demo('context-share')['analyses']['context-share']
        self.assertEqual((result['context_lines'], result['body_lines']), (2, 10))
        self.assertEqual(result['context_share'], 0.2)
        empty = json.loads(self.cli('--demo', '--analyze', 'context-share', '--include', 'assets/*').stdout)
        self.assertIsNone(empty['analyses']['context-share']['context_share'])
        self.diff.write_text('--- x\n+++ x\n@@ -1 +1 @@\n-a\n\\ No newline at end of file\n+b\n\\ No newline at end of file\n', encoding='utf-8')
        result = json.loads(self.cli(self.diff, '--analyze', 'context-share').stdout)['analyses']['context-share']
        self.assertEqual(result['body_lines'], 2)

    def test_largest_hunks(self):
        rows = self.demo('largest-hunks')['analyses']['largest-hunks']['hunks']
        self.assertEqual([r['rank'] for r in rows], [1, 2, 3, 4])
        self.assertEqual([r['id'] for r in rows], ['1:1', '1:2', '2:1', '3:1'])
        selected = json.loads(self.cli('--demo', '--analyze', 'largest-hunks', '--locate', 'src/app.py:new:10').stdout)
        self.assertEqual([r['id'] for r in selected['analyses']['largest-hunks']['hunks']], ['1:2'])

    def test_mixed_hunks(self):
        rows = self.demo('mixed-hunks')['analyses']['mixed-hunks']['hunks']
        self.assertEqual([r['id'] for r in rows], ['1:1', '2:1'])

    def test_addition_hunks(self):
        rows = self.demo('addition-hunks')['analyses']['addition-hunks']['hunks']
        self.assertEqual([r['id'] for r in rows], ['1:2'])
        self.assertEqual(rows[0]['old_range'], [9, 0])

    def test_deletion_hunks(self):
        rows = self.demo('deletion-hunks')['analyses']['deletion-hunks']['hunks']
        self.assertEqual([r['id'] for r in rows], ['3:1'])
        self.assertEqual(rows[0]['new_range'], [0, 0])

    def test_large_hunks(self):
        self.assertEqual(self.demo('large-hunks')['analyses']['large-hunks']['hunks'], [])
        strict = json.loads(self.cli('--demo', '--analyze', 'large-hunks', '--hunk-threshold', '2').stdout)
        self.assertEqual(strict['analyses']['large-hunks']['hunks'], [])
        below = json.loads(self.cli('--demo', '--analyze', 'large-hunks', '--hunk-threshold', '1').stdout)
        self.assertEqual(len(below['analyses']['large-hunks']['hunks']), 4)
        self.cli('--demo', '--analyze', 'large-hunks', '--hunk-threshold', '-1', ok=2)
        self.cli('--demo', '--hunk-threshold', '1', ok=2)

    def test_path_depths(self):
        result = self.demo('path-depths')['analyses']['path-depths']
        self.assertEqual(result['buckets'], [{'depth': 0, 'file_occurrences': 1}, {'depth': 1, 'file_occurrences': 5}])

    def test_changed_lines(self):
        result = self.demo('changed-lines')['analyses']['changed-lines']
        rows = result['locations']
        self.assertEqual(len(rows), 8)
        self.assertEqual([(r['side'], r['line']) for r in rows[:4]], [('old', 1), ('new', 1), ('new', 10), ('new', 11)])
        self.assertEqual([r['id'] for r in rows[-2:]], ['3:1', '3:1'])
        self.assertFalse(result['contains_line_text'])
        self.assertNotIn('old_synthetic', json.dumps(rows))

    def test_duplicate_hunks(self):
        groups = self.demo('duplicate-hunks')['analyses']['duplicate-hunks']['groups']
        self.assertEqual(len(groups), 1)
        self.assertEqual([r['id'] for r in groups[0]['occurrences']], ['1:1', '2:1'])
        self.diff.write_text('--- x\n+++ x\n@@ -1 +1 @@\n-a\n+b\n' * 2, encoding='utf-8')
        result = json.loads(self.cli(self.diff, '--analyze', 'duplicate-hunks').stdout)
        self.assertEqual(result['analyses']['duplicate-hunks']['groups'], [])

    def test_metadata_files(self):
        rows = self.demo('metadata-files')['analyses']['metadata-files']['files']
        self.assertEqual([r['file_index'] for r in rows], [4, 5, 6])
        self.assertEqual([r['type'] for r in rows], ['binary', 'mode', 'add'])
        self.assertIsNone(rows[0]['changed'])

    def test_hunk_gaps(self):
        gaps = self.demo('hunk-gaps')['analyses']['hunk-gaps']['gaps']
        self.assertEqual(len(gaps), 1)
        self.assertEqual((gaps[0]['old_gap'], gaps[0]['new_gap']), (7, 7))
        self.diff.write_text('--- x\n+++ x\n@@ -1,0 +2 @@\n+a\n@@ -1,0 +3 @@\n+b\n', encoding='utf-8')
        result = json.loads(self.cli(self.diff, '--analyze', 'hunk-gaps').stdout)
        gap = result['analyses']['hunk-gaps']['gaps'][0]
        self.assertEqual((gap['old_gap'], gap['new_gap']), (0, 0))

    def test_change_budget(self):
        unknown = json.loads(self.cli('--demo', '--analyze', 'change-budget', '--max-changed-lines', '8', ok=1).stdout)
        self.assertEqual(unknown['analyses']['change-budget']['status'], 'unknown')
        passed = json.loads(self.cli('--demo', '--analyze', 'change-budget', '--exclude', 'assets/*', '--max-changed-lines', '8').stdout)
        self.assertEqual(passed['analyses']['change-budget']['status'], 'passed')
        exceeded = json.loads(self.cli('--demo', '--analyze', 'change-budget', '--max-changed-lines', '7', ok=1).stdout)
        self.assertEqual(exceeded['analyses']['change-budget']['status'], 'exceeded')
        self.cli('--demo', '--max-changed-lines', '1', ok=2)
        self.cli('--demo', '--analyze', 'change-budget', '--max-changed-lines', '-1', ok=2)
        empty = json.loads(self.cli('--demo', '--analyze', 'change-budget', '--include', 'absent', '--max-changed-lines', '0').stdout)
        self.assertEqual(empty['analyses']['change-budget']['status'], 'passed')

    def test_handoff(self):
        result = self.demo('handoff')
        output = json.dumps(result)
        self.assertNotIn('old_synthetic', output)
        self.assertNotIn('new_synthetic', output)
        self.assertNotIn('context_synthetic', output)
        self.assertNotIn('old mode', output)
        handoff = result['analyses']['handoff']
        self.assertEqual([r['id'] for r in handoff['priority_hunks']], ['1:1', '1:2', '2:1', '3:1'])
        self.assertEqual(handoff['human_review'], 'not_recorded')
        self.assertFalse(handoff['contains_patch_body'])
        self.assertEqual(len(handoff['duplicate_groups']), 1)
        combined = self.demo('largest-hunks', 'changed-lines', 'handoff')
        self.assertEqual(len(combined['analyses']), 3)
        self.diff.write_text('--- private.py\n+++ private.py\n@@ -1 +1 @@ SECRET_HEADER\n-SECRET_OLD\n+SECRET_NEW\n', encoding='utf-8')
        output = self.cli(self.diff, '--analyze', 'handoff').stdout
        self.assertNotIn('SECRET', output)
