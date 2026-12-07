"""Exercise index publication through the real single-file CLI."""
from concurrent.futures import ThreadPoolExecutor
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


PROGRAM = Path(__file__).resolve().with_name('hunkparcel.py')

# Audit the real system calls in the child, without replacing rename or link.
HOOK = """
import os, runpy, sys, time
from pathlib import Path
mode, target, token = sys.argv[1:4]
sys.argv = sys.argv[4:]
target = Path(target)
handles = []
def audit(event, args):
    if mode == 'mkdir' and event == 'tempfile.mkdtemp' and Path(args[0]).name.startswith('.hunkparcel-save-'):
        raise PermissionError('private temporary directory detail')
    if mode == 'write' and event == 'open' and isinstance(args[0], str):
        if Path(args[0]).parent.name.startswith('.hunkparcel-save-') and args[1] == 'w':
            raise OSError('private temporary write detail')
    if event in ('os.rename', 'os.link') and Path(args[1]) == target:
        source = Path(args[0])
        if mode == 'lock':
            handles.append(open(source.with_name('busy'), 'wb'))
        if mode == 'refuse':
            raise PermissionError('private publication detail')
        if mode == 'race':
            target.with_suffix('.ready' + token).touch()
            deadline = time.monotonic() + 15
            while len(list(target.parent.glob('*.ready*'))) < 2:
                if time.monotonic() > deadline:
                    raise RuntimeError('second writer did not arrive')
                time.sleep(0.01)
    if mode == 'cleanup-entry' and event == 'shutil.rmtree' and target.exists():
        if Path(args[0]).name.startswith('.hunkparcel-save-'):
            raise PermissionError('private cleanup entry detail')
    if mode == 'cleanup' and event == 'os.rmdir' and target.exists():
        if Path(args[0]).name.startswith('.hunkparcel-save-'):
            raise OSError('private cleanup detail')
sys.addaudithook(audit)
runpy.run_path(sys.argv[0], run_name='__main__')
"""


class IndexCommitTests(unittest.TestCase):
    def setUp(self):
        directory = tempfile.TemporaryDirectory()
        self.addCleanup(directory.cleanup)
        self.root = Path(directory.name)
        self.target = self.root / 'index.json'
        self.diff = self.root / 'changes.diff'
        self.diff.write_text('--- a/file\n+++ b/file\n@@ -1 +1 @@\n-old\n+new\n', encoding='utf-8')

    def invoke(self, mode='', token='0', stdout=subprocess.PIPE):
        policy = self.root / ('policy' + token + '.json')
        policy.write_text(json.dumps({'schema': 1, 'groups': [{'name': token, 'prefix': 'file'}]}),
                          encoding='utf-8')
        command = [sys.executable]
        if mode:
            command.extend(['-c', HOOK, mode, str(self.target), token])
        command.extend([str(PROGRAM), str(self.diff), '--policy', str(policy),
                        '--save-index', str(self.target)])
        return subprocess.run(command, stdout=stdout, stderr=subprocess.PIPE, timeout=30)

    def committed(self, result):
        saved = self.target.read_bytes()
        self.assertEqual(json.loads(saved)['artifact_kind'], 'hunkparcel-index')
        self.assertEqual(result.returncode, 0, (result.stderr, 'complete destination already present'))
        self.assertEqual(json.loads(result.stdout), json.loads(saved))
        self.assertEqual(result.stdout.replace(b'\r\n', b'\n'), saved)
        self.assertEqual(result.stderr, b'')
        return saved

    def rejected(self, result):
        self.assertEqual(result.returncode, 2)
        self.assertEqual(result.stdout, b'')
        self.assertIn(b'error:', result.stderr)
        for private in (b'Traceback', b'private', str(self.root).encode()):
            self.assertNotIn(private, result.stderr)

    @unittest.skipUnless(os.name == 'nt', 'Windows open handles deny temporary-file deletion')
    def test_real_windows_lock_during_cleanup(self):
        saved = self.committed(self.invoke('lock'))
        self.assertEqual(len(list(self.root.glob('.hunkparcel-save-*/busy'))), 1)
        self.rejected(self.invoke())
        self.assertEqual(self.target.read_bytes(), saved)

    def test_cleanup_error_after_commit(self):
        for mode in ('cleanup', 'cleanup-entry'):
            with self.subTest(mode=mode):
                self.target = self.root / (mode + '.json')
                saved = self.committed(self.invoke(mode))
                self.rejected(self.invoke())
                self.assertEqual(self.target.read_bytes(), saved)

    def test_publication_error_then_retry_then_preserve_existing_bytes(self):
        for mode in ('mkdir', 'write', 'refuse'):
            with self.subTest(mode=mode):
                self.rejected(self.invoke(mode))
                self.assertFalse(self.target.exists())
                self.assertFalse(list(self.root.glob('.hunkparcel-save-*')))
        self.committed(self.invoke())
        self.target.write_bytes(b'user-owned bytes\x00\xff')
        self.rejected(self.invoke())
        self.assertEqual(self.target.read_bytes(), b'user-owned bytes\x00\xff')

    def test_simultaneous_real_publishers(self):
        with ThreadPoolExecutor(max_workers=2) as executor:
            results = list(executor.map(lambda token: self.invoke('race', token), ['A', 'B']))
        self.assertEqual(sorted(result.returncode for result in results), [0, 2])
        winner = next(i for i, result in enumerate(results) if result.returncode == 0)
        saved = json.loads(self.committed(results[winner]))
        self.assertEqual(saved['policy']['groups'][0]['name'], ['A', 'B'][winner])
        self.rejected(results[1 - winner])
        self.assertFalse(list(self.root.glob('.hunkparcel-save-*')))

    def test_broken_output_pipe_leaves_complete_index(self):
        reader, writer = os.pipe()
        os.close(reader)
        with os.fdopen(writer, 'wb') as closed_pipe:
            result = self.invoke(stdout=closed_pipe)
        self.assertNotEqual(result.returncode, 0)
        saved = self.target.read_bytes()
        self.assertEqual(json.loads(saved)['policy']['groups'][0]['name'], '0')
        self.rejected(self.invoke())
        self.assertEqual(self.target.read_bytes(), saved)
