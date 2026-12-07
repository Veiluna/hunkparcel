import contextlib
from html.parser import HTMLParser
import io
import json
from pathlib import Path
import tempfile
import unittest
import hunkparcel as hp


class ReviewRoundOne(unittest.TestCase):
    def cli(self, *args):
        output, errors = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(output), contextlib.redirect_stderr(errors):
            try:
                code = hp.main(list(map(str, args)))
            except SystemExit as error:
                code = error.code
        return code, output.getvalue(), errors.getvalue()

    def index(self, rules, kind='user-diff'):
        files = hp.parse_diff(hp.DEMO_DIFF)
        report = hp.group_report(files, hp.DEMO_DIFF, {'schema': 1, 'groups': rules}, kind)
        return hp.build_index(files, report)

    def detail(self, report, path='assets/icon.bin'):
        return next(row for row in report['details'] if row['path'] == path)

    def test_save_preencodes_all_strings_and_retries_same_target(self):
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            source, policy, target = root/'c.diff', root/'p.json', root/'saved.json'
            source.write_text(hp.DEMO_DIFF, encoding='utf-8')
            value = {'schema': 1, 'groups': [{'name': '\ud800', 'prefix': 'src/'}]}
            policy.write_text(json.dumps(value), encoding='utf-8')
            code, output, error = self.cli(source, '--policy', policy, '--save-index', target)
            self.assertEqual(code, 2)
            self.assertEqual(output, '')
            self.assertNotIn('Traceback', error)
            self.assertFalse(target.exists(), 'encoding errors must leave no final path')
            self.assertEqual({p.name for p in root.iterdir()}, {'c.diff', 'p.json'})
            value['groups'][0]['name'] = 'safe'
            policy.write_text(json.dumps(value), encoding='utf-8')
            self.assertEqual(self.cli(source, '--policy', policy, '--save-index', target)[0], 0)
            saved = target.read_bytes()
            self.assertEqual(json.loads(saved)['policy'], value)
            self.assertEqual(self.cli(source, '--policy', policy, '--save-index', target)[0], 2)
            self.assertEqual(target.read_bytes(), saved)
            self.assertEqual({p.name for p in root.iterdir()}, {'c.diff', 'p.json', 'saved.json'})

    def test_nested_bad_text_is_rejected_before_final_path(self):
        with tempfile.TemporaryDirectory() as folder:
            target = Path(folder)/'index.json'
            document = self.index([{'name': 'safe', 'prefix': 'src/'}])
            document['future_text'] = [{'text': '\udfff'}]
            with self.assertRaises((UnicodeError, hp.DiffError)):
                hp.save_new_document(target, document)
            self.assertFalse(target.exists())


    def test_unknown_membership_is_not_definite_addition_or_removal(self):
        left = self.index([{'name': 'team', 'min_changed': 0}])
        right = self.index([{'name': 'team', 'prefix': 'assets/'}])
        for before, after, first, last in [(left, right, 'unknown', 'assigned'),
                                           (right, left, 'assigned', 'unknown')]:
            change = self.detail(hp.compare_indexes(before, after))['groups_change']
            self.assertEqual(change['status'], 'uncertain')
            self.assertEqual(change['added'], [])
            self.assertEqual(change['removed'], [])
            self.assertIn({'name': 'team', 'before': first, 'after': last},
                          change['uncertain_transitions'])
        left['files'][3].pop('unknown_groups')
        change = self.detail(hp.compare_indexes(left, right))['groups_change']
        self.assertEqual(change['added'], [])
        self.assertEqual(change['status'], 'uncertain')


    def test_group_summary_requires_same_predicate(self):
        left = self.index([{'name': 'same', 'prefix': 'src/'}])
        right = self.index([{'name': 'same', 'suffix': '.py'}])
        summary = hp.compare_indexes(left, right)['group_changes']['same']
        self.assertEqual(summary['comparison'], 'rule_changed')
        self.assertTrue(summary['rule_changed'])
        self.assertFalse(summary['comparable'])
        self.assertIsNone(summary['fingerprint_changes'])
        self.assertIsNone(summary['known_positive_added_delta'])
        right['policy'] = json.loads(json.dumps(left['policy']))
        summary = hp.compare_indexes(left, right)['group_changes']['same']
        self.assertEqual(summary['comparison'], 'comparable')
        self.assertTrue(summary['comparable'])
        self.assertEqual(summary['fingerprint_changes'], 0)
        right.pop('policy')
        summary = hp.compare_indexes(left, right)['group_changes']['same']
        self.assertEqual(summary['comparison'], 'unknown_rule')
        self.assertFalse(summary['comparable'])
        self.assertIsNone(summary['paired_files'])


    def test_gate_only_blocks_possible_new_unassigned_paths(self):
        def row(state, occurrence):
            item = json.loads(json.dumps(self.index([{'name': 'team', 'prefix': 'src/'}])['files'][0]))
            item['file_index'] = occurrence
            item['groups'] = ['team'] if state == 'assigned' else []
            item['unknown_groups'] = ['team'] if state == 'unknown' else []
            return item
        cases = [
            ('resolved assigned', ['unknown'], ['assigned'], 0, [], []),
            ('old duplicate removed', ['assigned', 'unknown'], [], 0, [], []),
            ('new duplicates all assigned', ['unknown'], ['assigned', 'assigned'], 0, [], []),
            ('newly unassigned', ['assigned'], ['unassigned'], 1, ['src/app.py'], []),
            ('old unknown unresolved', ['unknown'], ['unassigned'], 1, [], ['src/app.py']),
            ('new unknown path', [], ['unknown'], 1, [], ['src/app.py']),
            ('current unknown', ['assigned'], ['unknown'], 1, [], ['src/app.py']),
            ('already unassigned', ['unassigned'], ['unknown'], 0, [], []),
            ('old duplicates all assigned', ['assigned', 'assigned'], ['unassigned'], 1, ['src/app.py'], []),
            ('path already contains unassigned', ['assigned', 'unassigned'], ['unassigned'], 0, [], []),
        ]
        for label, old_states, new_states, expected, newly, unknown in cases:
            with self.subTest(label=label), tempfile.TemporaryDirectory() as folder:
                left = self.index([{'name': 'team', 'prefix': 'src/'}])
                right = json.loads(json.dumps(left))
                left['files'] = [row(state, i+1) for i, state in enumerate(old_states)]
                right['files'] = [row(state, i+1) for i, state in enumerate(new_states)]
                before, after = Path(folder)/'before.json', Path(folder)/'after.json'
                before.write_text(json.dumps(left), encoding='utf-8')
                after.write_text(json.dumps(right), encoding='utf-8')
                code, output, errors = self.cli('--compare-index', before, after, '--fail-new-unassigned')
                self.assertEqual(errors, '')
                self.assertEqual(code, expected)
                report = json.loads(output)
                self.assertEqual(report['new_unassigned_paths'], newly)
                self.assertEqual(report['unknown_assignment_paths'], unknown)


    def test_markdown_labels_are_literal_and_provenance_is_neutral(self):
        path = 'src/[notes](guide)|`<img src=x>&.py'
        name = '[team](guide)|`<img src=x>&'
        left = self.index([{'name': name, 'prefix': 'src/'}])
        right = json.loads(json.dumps(left))
        left['files'][0]['path'] = path
        right['files'][0]['path'] = path
        report = hp.compare_indexes(left, right)
        text = hp.index_markdown(report)
        self.assertNotIn('Synthetic inputs:', text)
        self.assertIn('Input kinds (before, after):', text)
        self.assertNotIn('[notes](guide)', text)
        self.assertNotIn('[team](guide)', text)
        class Codes(HTMLParser):
            def __init__(self):
                super().__init__()
                self.values = []
                self.current = None
            def handle_starttag(self, tag, attributes):
                if tag == 'code':
                    self.current = ''
            def handle_endtag(self, tag):
                if tag == 'code' and self.current is not None:
                    self.values.append(self.current)
                    self.current = None
            def handle_data(self, data):
                if self.current is not None:
                    self.current += data
        parsed = Codes()
        parsed.feed(text)
        self.assertIn(path, parsed.values)
        self.assertIn(name, parsed.values)
        self.assertIn('user-diff', parsed.values)
        right.pop('input_kind')
        parsed = Codes()
        parsed.feed(hp.index_markdown(hp.compare_indexes(left, right)))
        self.assertIn('unknown', parsed.values)
        with tempfile.TemporaryDirectory() as folder:
            before, after = Path(folder)/'a.json', Path(folder)/'b.json'
            before.write_text(json.dumps(left), encoding='utf-8')
            after.write_text(json.dumps(right), encoding='utf-8')
            code, output, errors = self.cli('--compare-index', before, after, '--index-markdown')
            self.assertEqual((code, errors), (0, ''))
            self.assertNotIn('Synthetic inputs:', output)

