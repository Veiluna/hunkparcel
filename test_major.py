import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
import hunkparcel as hp

class MajorAcceptance(unittest.TestCase):
    def call(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = hp.main(list(args))
            except SystemExit as e:
                code = e.code
        return code, out.getvalue(), err.getvalue()

    def groups(self, rules):
        return hp.group_report(hp.parse_diff(hp.DEMO_DIFF), hp.DEMO_DIFF,
                               {'schema': 1, 'groups': rules}, 'synthetic-demo')

    def indexes(self):
        return hp.revision_demo()

    def detail(self, report, path='src/app.py'):
        return next(row for row in report['details'] if row['path'] == path)

    def test_group_prefix(self):
        code, out, err = self.call('--group-demo')
        self.assertEqual((code, err), (0, ''))
        report = self.groups([{'name':'source','prefix':'src/'},{'name':'overlap','prefix':'src/app'}])
        self.assertEqual(report['groups'][0]['file_occurrence_ids'], [1, 2])
        self.assertEqual(report['overlap'], [1])
        self.assertEqual(report['unassigned'], [3, 4, 5, 6])
        self.assertEqual(report['human_review'], 'not_recorded')
        for bad in [{'schema': 1, 'groups': [{'name': 'x', 'prefix': 4}]},
                    {'schema': 1, 'groups': [{'name': 'x', 'prefix': '../a'}]},
                    {'schema': True, 'groups': []}]:
            with self.assertRaises(hp.DiffError):
                hp.policy_validate(bad)
        with tempfile.TemporaryDirectory() as d:
            folder = Path(d)
            policy = folder / 'policy.json'
            diff = folder / 'change.diff'
            policy.write_text('{"schema":1,"groups":[{"name":"src","prefix":"src/"}]}', encoding='utf-8')
            diff.write_text(hp.DEMO_DIFF, encoding='utf-8')
            code, out, err = self.call(str(diff), '--policy', str(policy))
            self.assertEqual((code, err), (0, ''))
            self.assertEqual(json.loads(out)['input_kind'], 'user-diff')
            self.assertEqual(self.call(str(diff), '--policy', str(policy), '--include', 'src/*')[0], 2)
            diff.write_text('PRIVATE_INVALID_PATCH', encoding='utf-8')
            code, out, err = self.call(str(diff), '--policy', str(policy))
            self.assertEqual(code, 2)
            self.assertNotIn('PRIVATE_INVALID_PATCH', err)

    def test_policy_path(self):
        self.assertEqual(self.groups([{'name':'x','path':'src/app.py'}])['groups'][0]['file_occurrence_ids'], [1])

    def test_policy_suffix(self):
        self.assertEqual(self.groups([{'name':'x','suffix':'.py'}])['groups'][0]['file_occurrence_ids'], [1,2])

    def test_policy_kind(self):
        self.assertEqual(self.groups([{'name':'x','kind':'binary'}])['groups'][0]['file_occurrence_ids'], [4])
        with self.assertRaises(hp.DiffError):
            self.groups([{'name':'x','kind':'unknown'}])

    def test_policy_min_changed(self):
        r = self.groups([{'name':'x','min_changed':3}])
        self.assertEqual(r['groups'][0]['file_occurrence_ids'], [1])
        self.assertEqual(r['groups'][0]['unknown_occurrence_ids'], [4])
        with self.assertRaises(hp.DiffError):
            self.groups([{'name':'x','min_changed':True}])

    def test_policy_max_changed(self):
        r = self.groups([{'name':'x','max_changed':2}])
        self.assertEqual(r['groups'][0]['file_occurrence_ids'], [2,3,5,6])
        self.assertEqual(r['groups'][0]['unknown_occurrence_ids'], [4])
        with self.assertRaises(hp.DiffError):
            self.groups([{'name':'x','min_changed':4,'max_changed':2}])

    def test_policy_min_hunks(self):
        self.assertEqual(self.groups([{'name':'x','min_hunks':2}])['groups'][0]['file_occurrence_ids'], [1])

    def test_policy_exclude_prefix(self):
        self.assertEqual(self.groups([{'name':'x','prefix':'src/','exclude_prefix':'src/helper'}])['groups'][0]['file_occurrence_ids'], [1])

    def test_group_summary(self):
        r = self.groups([{'name':'x','prefix':'src/'}])
        s = r['groups'][0]['summary']
        self.assertEqual(s, {'file_occurrences':2, 'text_hunks':3, 'known_changed_lines':6, 'unknown_changed_occurrences':0})
        r = self.groups([{'name':'x','kind':'binary'}])
        self.assertEqual(r['groups'][0]['summary']['unknown_changed_occurrences'], 1)

    def test_unassigned_gate(self):
        self.assertEqual(self.call('--group-demo', '--fail-unassigned')[0], 1)
        self.assertEqual(self.call('--fail-unassigned')[0], 2)
        with tempfile.TemporaryDirectory() as d:
            p, f = Path(d)/'p.json', Path(d)/'c.diff'
            p.write_text('{"schema":1,"groups":[{"name":"all","exclude_prefix":"unused/"}]}')
            f.write_text(hp.DEMO_DIFF)
            self.assertEqual(self.call(str(f), '--policy', str(p), '--fail-unassigned')[0], 0)

    def test_index_compare(self):
        code, out, err = self.call('--revision-demo')
        self.assertEqual((code, err), (0, ''))
        report = json.loads(out)
        self.assertEqual(report['added_paths'], ['docs/new.md'])
        self.assertEqual(report['removed_paths'], ['docs/old.md'])
        self.assertIn('src/app.py', report['fingerprint_changed_paths'])
        with tempfile.TemporaryDirectory() as d:
            left, right = Path(d)/'left.json', Path(d)/'right.json'
            self.assertEqual(self.call('--group-demo', '--save-index', str(left))[0], 0)
            self.assertEqual(self.call('--group-demo', '--save-index', str(right))[0], 0)
            original = left.read_bytes()
            self.assertEqual(self.call('--group-demo', '--save-index', str(left))[0], 2)
            self.assertEqual(left.read_bytes(), original)
            code, out, err = self.call('--compare-index', str(left), str(right))
            self.assertEqual((code, err), (0, ''))
            self.assertEqual(json.loads(out)['fingerprint_changed_paths'], [])
            self.assertEqual(self.call('--compare-index', str(left), str(right), '--group-demo')[0], 2)
            self.assertEqual(self.call('--compare-index', str(left), str(right), '--fail-unassigned')[0], 2)
            right.write_text('{"artifact_kind":"PRIVATE"}')
            code, out, err = self.call('--compare-index', str(left), str(right))
            self.assertEqual(code, 2)
            self.assertNotIn('PRIVATE', err)

    def test_compare_groups(self):
        a,b = self.indexes()
        b['files'][0]['groups'] = ['handoff']
        r = hp.compare_indexes(a,b)
        self.assertEqual(self.detail(r)['groups_change']['status'], 'changed')
        a['files'][0].pop('groups')
        r = hp.compare_indexes(a,b)
        self.assertEqual(self.detail(r)['groups_change']['status'], 'unknown')

    def test_compare_kind(self):
        a,b = self.indexes()
        b['files'][0]['kind'] = 'delete'
        r=hp.compare_indexes(a,b)
        self.assertEqual(self.detail(r)['kind_change']['after'], 'delete')
        a['files'][0].pop('kind')
        self.assertEqual(self.detail(hp.compare_indexes(a,b))['kind_change']['status'], 'unknown')

    def test_compare_added(self):
        a,b=self.indexes()
        self.assertGreaterEqual(self.detail(hp.compare_indexes(a,b))['added_delta'], 2)
        a['files'][0].pop('added')
        self.assertIsNone(self.detail(hp.compare_indexes(a,b))['added_delta'])
        self.assertIsNone(hp.compare_indexes(*self.indexes())['details'][0]['added_delta'])

    def test_compare_deleted(self):
        a,b=self.indexes()
        self.assertGreaterEqual(self.detail(hp.compare_indexes(a,b))['deleted_delta'], 1)
        a['files'][0].pop('deleted')
        self.assertIsNone(self.detail(hp.compare_indexes(a,b))['deleted_delta'])

    def test_compare_hunks(self):
        a,b=self.indexes()
        self.assertEqual(self.detail(hp.compare_indexes(a,b))['hunks_delta'], 1)
        a['files'][0].pop('hunks')
        self.assertIsNone(self.detail(hp.compare_indexes(a,b))['hunks_delta'])

    def test_duplicate_paths(self):
        a,b=self.indexes()
        extra=json.loads(json.dumps(a['files'][0]))
        extra['file_index']=90
        a['files'].append(extra)
        r=hp.compare_indexes(a,b)
        self.assertEqual(r['ambiguities'][0], {'path':'src/app.py','before_occurrences':[1,90],'after_occurrences':[1]})
        self.assertNotIn('src/app.py', [x['path'] for x in r['details']])

    def test_group_regressions(self):
        a,b=self.indexes()
        r=hp.compare_indexes(a,b)
        self.assertIn('source', r['group_changes'])
        self.assertFalse(r['group_changes']['source']['comparable'])
        self.assertIsNone(r['group_changes']['source']['fingerprint_changes'])
        b['policy'] = json.loads(json.dumps(a['policy']))
        r = hp.compare_indexes(a,b)
        self.assertGreaterEqual(r['group_changes']['source']['fingerprint_changes'], 1)
        self.assertIn('known_positive_added_delta', r['group_changes']['source'])

    def test_new_unassigned_gate(self):
        a,b=self.indexes()
        b['files'][0]['groups']=[]
        r=hp.compare_indexes(a,b)
        self.assertIn('src/app.py',r['new_unassigned_paths'])
        b['files'][0].pop('groups')
        r=hp.compare_indexes(a,b)
        self.assertIn('src/app.py',r['unknown_assignment_paths'])
        a,b=self.indexes()
        b['files'][0]['groups']=[]
        b['files'][0]['unknown_groups']=['possible']
        self.assertIn('src/app.py',hp.compare_indexes(a,b)['unknown_assignment_paths'])
        b['files'][0].pop('unknown_groups')
        self.assertIn('src/app.py',hp.compare_indexes(a,b)['unknown_assignment_paths'])
        self.assertEqual(self.call('--revision-demo', '--fail-new-unassigned')[0],1)
        self.assertEqual(self.call('--fail-new-unassigned')[0],2)

    def test_markdown_handoff(self):
        a,b=self.indexes()
        b['files'][0]['path']='src/<img src=x>`[x](evil)|.py'
        report=hp.compare_indexes(a,b)
        output=hp.index_markdown(report)
        self.assertNotIn('<img',output)
        self.assertIn('&#60;',output)
        self.assertIn('&#124;',output)
        self.assertEqual(self.call('--revision-demo','--index-markdown')[0],0)
        self.assertEqual(self.call('--index-markdown')[0],2)

