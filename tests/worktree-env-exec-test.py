#!/usr/bin/env python3
"""Run core recipes from a shell without the direnv hook (Herdr pane, agent tool).

The recipes must load .envrc themselves, and a blocked .envrc must stop them
with a `direnv allow` hint before the coordinator runs.
"""
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest


REPO = Path(__file__).resolve().parents[1]
STOW = REPO / 'stow/cubrid'
HELPER = REPO / 'bin/cubrid-worktree-env-exec'
SCRUBBED = ('PRESET_MODE', 'PRESET_MODE_PIN', 'PRESET_MODE_PIN_ROOT', 'CUBRID', 'CUBRID_BUILD_DIR',
            'CUBRID_DATABASES', 'CUBRID_TMP', 'CUB_WORKENV_INSTALL', 'DIRENV_DIR', 'DIRENV_FILE',
            'DIRENV_DIFF', 'DIRENV_WATCHES')


@unittest.skipUnless(shutil.which('direnv') and shutil.which('just'), 'requires direnv and just')
class WorktreeEnvExecTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory(prefix='wt-env-exec-')
        tmp = Path(self.tmp.name)
        self.root = tmp / 'wt'
        self.root.mkdir()
        for name in ('justfile', '.just', '.envrc'):
            (self.root / name).symlink_to(STOW / name)
        (self.root / '.env').write_text('PRESET_MODE=pa\n')
        self.calls = tmp / 'calls.jsonl'
        # .envrc unsets every CUBRID* variable, including
        # CUBRID_BUILD_COORDINATOR_CLI, so put the fake on PATH instead.
        commands = tmp / 'commands'
        commands.mkdir()
        coordinator = commands / 'cubrid-build-coordinator'
        coordinator.write_text(
            f'#!{sys.executable}\n'
            'import json, os, sys\n'
            f'with open({str(self.calls)!r}, "a") as out:\n'
            '    out.write(json.dumps({"argv": sys.argv[1:], "preset": os.environ.get("PRESET_MODE"),\n'
            '                          "build_dir": os.environ.get("CUBRID_BUILD_DIR"),\n'
            '                          "cubrid": os.environ.get("CUBRID")}) + "\\n")\n')
        coordinator.chmod(0o755)
        self.env = {k: v for k, v in os.environ.items() if k not in SCRUBBED}
        self.env.update(MY_CUBRID=str(REPO), HOME=str(tmp / 'home'), XDG_RUNTIME_DIR=str(tmp),
                        XDG_DATA_HOME=str(tmp / 'data'), XDG_CONFIG_HOME=str(tmp / 'config'),
                        XDG_CACHE_HOME=str(tmp / 'cache'), CUB_WORKENV_CLI='/no/such/cub-workenv',
                        PATH=f'{commands}:{os.environ["PATH"]}')
        self.env.pop('CUBRID_BUILD_COORDINATOR_CLI', None)

    def tearDown(self):
        self.tmp.cleanup()

    def just(self, *args):
        return subprocess.run(['just', *args], cwd=self.root, env=self.env,
                              capture_output=True, text=True, timeout=60)

    def recorded(self):
        if not self.calls.exists():
            return []
        return [json.loads(line) for line in self.calls.read_text().splitlines()]

    def test_recipes_load_worktree_environment_without_direnv_hook(self):
        subprocess.run(['direnv', 'allow', str(self.root)], env=self.env, check=True, capture_output=True)
        build_dir = str(self.root / 'build_preset_pa')
        expected = {
            ('install',): ['install', '0'],
            ('install-wait', '5'): ['install', '5'],
            ('locks',): ['locks'],
            ('core::install-3rdparty',): ['install-target', '3rdparty/install', '0'],
            ('ctest',): ['installation-use', '300', '--', 'ctest', '--test-dir', build_dir,
                         '--output-on-failure', '--verbose'],
        }
        for recipe, argv in expected.items():
            with self.subTest(recipe=recipe):
                self.calls.unlink(missing_ok=True)
                result = self.just(*recipe)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                calls = self.recorded()
                self.assertEqual(len(calls), 1, calls)
                self.assertEqual(calls[0]['argv'], argv)
                self.assertEqual(calls[0]['preset'], 'pa')
                self.assertEqual(calls[0]['build_dir'], build_dir)
                self.assertTrue(calls[0]['cubrid'], calls[0])

    def test_blocked_envrc_stops_before_coordinator_with_allow_hint(self):
        for recipe in (('install',), ('ctest',), ('build',), ('configure',)):
            with self.subTest(recipe=recipe):
                result = self.just(*recipe)
                self.assertNotEqual(result.returncode, 0, result.stdout + result.stderr)
                self.assertIn('blocked', result.stderr)
                self.assertIn('direnv allow', result.stderr)
                self.assertIn(str(self.root), result.stderr)
                self.assertEqual(self.recorded(), [])

    def test_denied_envrc_is_reported(self):
        subprocess.run(['direnv', 'deny', str(self.root)], env=self.env, check=True, capture_output=True)
        result = self.just('install')
        self.assertNotEqual(result.returncode, 0)
        self.assertIn('denied', result.stderr)
        self.assertIn('direnv allow', result.stderr)
        self.assertEqual(self.recorded(), [])


class HelperUsageTest(unittest.TestCase):
    @unittest.skipUnless(shutil.which('direnv'), 'requires direnv')
    def test_without_envrc_keeps_caller_environment(self):
        with tempfile.TemporaryDirectory() as tmp:
            env = {k: v for k, v in os.environ.items() if k not in SCRUBBED}
            env.update(PRESET_MODE='explicit', XDG_DATA_HOME=str(Path(tmp) / 'data'))
            result = subprocess.run([str(HELPER), 'sh', '-c', 'printf %s "$PRESET_MODE"'],
                                    capture_output=True, text=True, env=env, cwd=tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, 'explicit')

    def test_requires_a_command(self):
        result = subprocess.run([str(HELPER)], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn('Usage', result.stderr)

    def test_unreadable_status_falls_through_to_direnv_exec(self):
        with tempfile.TemporaryDirectory() as tmp:
            direnv = Path(tmp) / 'direnv'
            direnv.write_text('#!/bin/sh\n[ "$1" = exec ] || exit 0\nshift 2; exec "$@"\n')
            direnv.chmod(0o755)
            env = dict(os.environ, PATH=f'{tmp}:{os.environ["PATH"]}')
            result = subprocess.run([str(HELPER), 'printf', '%s', 'ran'], capture_output=True,
                                    text=True, env=env, cwd=tmp)
            self.assertEqual(result.returncode, 0, result.stderr)
            self.assertEqual(result.stdout, 'ran')


if __name__ == '__main__':
    unittest.main()
