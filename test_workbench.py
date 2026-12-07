"""Incremental behavior acceptance, executed before each candidate exists."""
import contextlib
import importlib.util
import io
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parent
TARGET = Path(__import__('os').environ.get('UX_TARGET', ROOT))
PRODUCT = 'hunkparcel' if 'hunkparcel' in str(TARGET) else 'shapeledger'
LEVEL = int(__import__('os').environ.get('UX_LEVEL', '29'))
spec = importlib.util.spec_from_file_location(PRODUCT, TARGET / (PRODUCT + '.py'))
tool = importlib.util.module_from_spec(spec)
spec.loader.exec_module(tool)


class WorkbenchAcceptance(unittest.TestCase):
    def call(self, *args):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                code = tool.main(list(args))
            except SystemExit as error:
                code = error.code
        return code, out.getvalue(), err.getvalue()

    def test_external_cli_and_exclusive_destination(self):
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder) / ('input.diff' if PRODUCT == 'hunkparcel' else 'input.json')
            destination = Path(folder) / 'workbench.html'
            source.write_text('--- <script>.py\n+++ <script>.py\n@@ -1 +1 @@\n-a\n+b\n' if PRODUCT == 'hunkparcel' else '[{"secret":"DO_NOT_EXPORT","a":null},{"a":2}]', encoding='utf-8')
            args = [str(source), '--workbench', str(destination)] if PRODUCT == 'hunkparcel' else ['workbench', str(source), '--label', 'api', '--save', str(destination)]
            self.assertEqual(self.call(*args)[0], 0)
            html = destination.read_text(encoding='utf-8')
            self.assertIn('textContent', html)
            self.assertNotIn('DO_NOT_EXPORT', html)
            self.assertNotIn('"path": "<script>', html)
            self.assertIn('not_recorded', html)
            self.assertIn('Content-Security-Policy', html)
            self.assertNotIn('https://', html)
            self.assertNotIn('http://', html)
            self.assertIn('feature-' + str(LEVEL), html)
            original = destination.read_bytes()
            self.assertEqual(self.call(*args)[0], 2)
            self.assertEqual(destination.read_bytes(), original)

    def test_incremental_controls(self):
        model = tool.workbench_model(tool.DEMO_DIFF, 'synthetic-demo') if PRODUCT == 'hunkparcel' else tool.workbench_model(tool.inspection_demo(), 'synthetic-demo')
        html = tool.workbench_html(model)
        for level in range(10, LEVEL + 1):
            self.assertIn('feature-' + str(level), html)
        self.assertNotIn('feature-' + str(LEVEL + 1), html)

    def test_semantics(self):
        if PRODUCT == 'hunkparcel':
            patch = '--- a.txt\n+++ a.txt\n@@ -1 +1 @@\n-x\n+y\n--- a.txt\n+++ a.txt\n@@ -2 +2 @@\n-p\n+q\n'
            model = tool.workbench_model(patch, 'user-diff')
            self.assertEqual([r['id'] for r in model['rows']], [1, 2])
            self.assertEqual([r['changed'] for r in model['rows']], [2, 2])
            self.assertEqual([r['hunks'][0]['physical'] for r in model['rows']], [[3, 5], [8, 10]])
            self.assertNotIn('lines', model['rows'][0]['hunks'][0])
        else:
            payload = tool.inspection_demo()
            model = tool.workbench_model(payload, 'synthetic-demo')
            field = next(row for row in model['rows'] if row['path'] == '$/k:optional')
            self.assertEqual((field['observations'], field['missing'], field['nulls']), (2, 1, 1))
            root = next(row for row in model['rows'] if row['path'] == '$')
            self.assertIsNone(root['missing'])
            self.assertEqual(model['samples'], 3)

    def test_invalid_or_conflicting_inputs_leave_no_output(self):
        with tempfile.TemporaryDirectory() as folder:
            source, destination = Path(folder) / 'invalid', Path(folder) / 'view.html'
            source.write_text('not valid input', encoding='utf-8')
            args = [str(source), '--workbench', str(destination)] if PRODUCT == 'hunkparcel' else ['workbench', str(source), '--label', 'api', '--save', str(destination)]
            code, out, err = self.call(*args)
            self.assertEqual(code, 2)
            self.assertFalse(destination.exists())
            self.assertNotIn('not valid input', out + err)
            if PRODUCT == 'hunkparcel':
                self.assertEqual(self.call('--demo', '--json', '--workbench', str(destination))[0], 2)
            else:
                self.assertEqual(self.call('workbench', '--demo', str(source), '--save', str(destination))[0], 2)
            self.assertFalse(destination.exists())

    def test_demo_via_normal_cli(self):
        with tempfile.TemporaryDirectory() as folder:
            output = str(Path(folder) / 'demo.html')
            args = ['--demo', '--workbench', output] if PRODUCT == 'hunkparcel' else ['workbench', '--demo', '--save', output]
            self.assertEqual(self.call(*args)[0], 0)
            self.assertIn('synthetic-demo', Path(output).read_text(encoding='utf-8'))
        self.assertIn('workbench', self.call('--help')[1])

    def test_default_user_pages_are_simplified_chinese(self):
        model = tool.workbench_model(tool.DEMO_DIFF, 'synthetic-demo') if PRODUCT == 'hunkparcel' else tool.workbench_model(tool.inspection_demo(), 'synthetic-demo')
        html = tool.workbench_html(model)
        self.assertIn('lang="zh-CN"', html)
        self.assertIn('离线工作台', html)
        self.assertIn('人工审阅：not_recorded', html)
        self.assertIn('没有匹配项', html)
        self.assertNotIn('No matching rows.', html)
        self.assertNotIn('Explore observed evidence', html)
        self.assertIn('出现项' if PRODUCT == 'hunkparcel' else '次观察', model['rows'][0]['caption'])
        if LEVEL >= 11:
            self.assertIn('按路径搜索' if PRODUCT == 'hunkparcel' else '搜索字段路径', html)


    def test_human_facing_source_and_report_labels(self):
        html = tool.WORKBENCH_TEMPLATE
        self.assertIn("用户提供的补丁" if PRODUCT == "hunkparcel" else "用户提供的样本", html)
        self.assertIn("内置合成示例", html)
        self.assertIn("没有可定位的文本 hunk 物理行", html)
        self.assertNotIn("JSON.stringify(items,null,2)", html)
        self.assertIn("筛选范围", html)


    def test_filter_recovery_and_print_boundaries(self):
        html = tool.WORKBENCH_TEMPLATE
        self.assertIn("feedback.textContent === validationMessage", html)
        self.assertIn("main > :not(#printView)", html)


if __name__ == '__main__':
    unittest.main()
