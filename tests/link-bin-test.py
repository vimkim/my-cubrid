#!/usr/bin/env python3
"""Verify bin/my-cubrid-link-bin keeps idempotent, conflict-safe command links."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]
TOOL = REPO / 'bin/my-cubrid-link-bin'


class LinkBinTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='link-bin-')
        root = Path(self.tmp.name)
        self.source = root / 'repo/bin'
        self.dest = root / 'local/bin'
        self.source.mkdir(parents=True)
        for name, mode in {'cubrid-pr-status': 0o755, 'cubrid-pr-tc-base-check': 0o755,
                           'helper.json': 0o755, '_module.py': 0o755, 'data.txt': 0o644,
                           'copied-tool': 0o755}.items():
            path = self.source / name
            path.write_text('#!/bin/sh\necho ' + name + '\n')
            path.chmod(mode)
        (self.source / '__pycache__').mkdir()

    def tearDown(self):
        self.tmp.cleanup()

    def run_tool(self, *args):
        return subprocess.run([str(TOOL), '--source', str(self.source), '--dest', str(self.dest),
                               '--exclude', 'copied-tool', *args], capture_output=True, text=True)

    def names(self):
        return sorted(p.name for p in self.dest.iterdir())

    def test_links_only_executables_and_is_idempotent(self):
        self.assertEqual(self.run_tool('--check').returncode, 1)
        first = self.run_tool()
        self.assertEqual(first.returncode, 0, first.stderr)
        self.assertEqual(self.names(), ['cubrid-pr-status', 'cubrid-pr-tc-base-check'])
        for name in self.names():
            self.assertEqual(os.readlink(self.dest / name), str(self.source / name))
        second = self.run_tool()
        self.assertEqual(second.returncode, 0, second.stderr)
        self.assertNotIn('link ', second.stdout)
        check = self.run_tool('--check')
        self.assertEqual(check.returncode, 0, check.stderr)
        self.assertIn('2 command link(s)', check.stdout)

    def test_preserves_foreign_entries_repoints_and_prunes_managed_links(self):
        self.dest.mkdir(parents=True)
        (self.dest / 'cubrid-pr-status').write_text('installed copy\n')
        (self.dest / 'gone-tool').symlink_to(self.source / 'gone-tool')
        (self.dest / 'cubrid-pr-tc-base-check').symlink_to('../../repo/bin/cubrid-pr-tc-base-check')
        (self.dest / 'unrelated').symlink_to('/usr/bin/true')
        result = self.run_tool()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertIn('skip', result.stderr)
        self.assertEqual((self.dest / 'cubrid-pr-status').read_text(), 'installed copy\n')
        self.assertFalse((self.dest / 'gone-tool').is_symlink())
        self.assertEqual(os.readlink(self.dest / 'cubrid-pr-tc-base-check'),
                         str(self.source / 'cubrid-pr-tc-base-check'))
        self.assertEqual(os.readlink(self.dest / 'unrelated'), '/usr/bin/true')
        self.assertEqual(self.run_tool('--check').returncode, 0)

    def test_scrubbed_non_login_bash_resolves_linked_commands(self):
        self.assertEqual(self.run_tool().returncode, 0)
        bash = shutil.which('bash')
        result = subprocess.run(
            ['env', '-i', f'HOME={self.tmp.name}', f'PATH={self.dest}:/usr/bin:/bin', bash, '-c',
             'command -v cubrid-pr-status cubrid-pr-tc-base-check && cubrid-pr-status'],
            capture_output=True, text=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(),
                         [str(self.dest / 'cubrid-pr-status'), str(self.dest / 'cubrid-pr-tc-base-check'),
                          'cubrid-pr-status'])


class RepositoryBinTest(unittest.TestCase):
    def test_repository_exposes_skill_commands(self):
        with tempfile.TemporaryDirectory() as tmp:
            result = subprocess.run([str(TOOL), '--dest', tmp, '--exclude', 'cubrid-dev2-members'],
                                    capture_output=True, text=True)
            self.assertEqual(result.returncode, 0, result.stderr)
            for name in ('cubrid-pr-status', 'cubrid-pr-tc-base-check', 'cubrid-worktree-env-exec'):
                self.assertEqual(os.readlink(Path(tmp) / name), str(REPO / 'bin' / name))
            self.assertFalse((Path(tmp) / 'cubrid-pr-status.json').exists())
            self.assertFalse((Path(tmp) / 'cubrid-dev2-members').exists())


if __name__ == '__main__':
    unittest.main()
