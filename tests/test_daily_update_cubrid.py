"""Exercise the updater with real Git remotes and Just in disposable homes."""

import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "daily-update-cubrid.py"
GIT = shutil.which("git")


@unittest.skipUnless(GIT and shutil.which("just"), "git and just are required")
class DailyUpdateTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.home = self.root / "home"
        self.home.mkdir()
        self.log = self.root / "sync.log"
        self.dotfiles_log = self.root / "dotfiles.log"
        self.env = dict(
            os.environ,
            HOME=str(self.home),
            DAILY_UPDATE_TEST_LOG=str(self.log),
            DAILY_UPDATE_DOTFILES_LOG=str(self.dotfiles_log),
            GIT_CONFIG_NOSYSTEM="1",
            GIT_CONFIG_GLOBAL="/dev/null",
            GIT_AUTHOR_NAME="Test",
            GIT_AUTHOR_EMAIL="test@example.invalid",
            GIT_COMMITTER_NAME="Test",
            GIT_COMMITTER_EMAIL="test@example.invalid",
        )
        self.seeds = {}
        self.remotes = {}
        tool_bin = self.root / "bin"
        tool_bin.mkdir()
        updater = tool_bin / "daily-update"
        updater.write_text(
            '#!/bin/sh\n'
            '[ "$*" = --dotfiles-only ] || exit 9\n'
            'printf "%s\\n" "$*" >> "$DAILY_UPDATE_DOTFILES_LOG"\n'
            'printf "TEST: dotfiles attempted\\n"\n'
            'exit "${DAILY_UPDATE_TEST_DOTFILES_RESULT:-0}"\n'
        )
        updater.chmod(0o755)
        # Contain command discovery: never fall through to the live daily updater.
        for name in ("git", "just"):
            (tool_bin / name).symlink_to(shutil.which(name))
        uv = tool_bin / "uv"
        uv.write_text(
            '#!/bin/sh\n'
            '[ "$*" = "tool install --reinstall ." ] || exit 9\n'
            'test "$(cat revision)" = "${DAILY_UPDATE_TEST_REVISION:-before}" || exit 9\n'
            'printf "cubrid-qahome\\n" >> "$DAILY_UPDATE_TEST_LOG"\n'
            'exit "${DAILY_UPDATE_TEST_UV_RESULT:-0}"\n'
        )
        uv.chmod(0o755)
        self.env["PATH"] = str(tool_bin) + os.pathsep + "/usr/bin:/bin"

    def git(self, project, *args):
        return subprocess.run(
            [GIT, "-C", str(project), *map(str, args)],
            env=self.env,
            capture_output=True,
            text=True,
            check=True,
        ).stdout.strip()

    def commit(self, project, message="change"):
        self.git(project, "add", ".")
        self.git(project, "commit", "-m", message)

    def run_cli(self, *args, env=None):
        return subprocess.run(
            [sys.executable, str(SCRIPT), *map(str, args)],
            cwd=self.root,
            env=self.env if env is None else env,
            capture_output=True,
            text=True,
            timeout=20,
        )

    def project(self, name, exit_code=0, relative=None):
        number = len(self.seeds)
        remote = self.root / f"remote-{number}.git"
        seed = self.root / f"seed-{number}"
        self.git(self.root, "init", "--bare", "--initial-branch=main", remote)
        self.git(self.root, "clone", remote, seed)
        (seed / "revision").write_text("before")
        (seed / "justfile").write_text(
            "sync:\n"
            f"    @printf '%s\\n' {shlex.quote(name)} >> \"$DAILY_UPDATE_TEST_LOG\"\n"
            '    @test "$(cat revision)" = "${DAILY_UPDATE_TEST_REVISION:-before}"\n'
            f"    @exit {exit_code}\n"
            "\ninstall: sync\n"
        )
        self.commit(seed, "initial")
        self.git(seed, "push", "-u", "origin", "main")
        project = self.home / relative if relative else self.root / name
        project.parent.mkdir(parents=True, exist_ok=True)
        self.git(self.root, "clone", remote, project)
        self.seeds[project] = seed
        self.remotes[project] = remote
        if relative:
            official = f"https://github.com/vimkim/{name}.git"
            self.git(project, "config", f"url.{remote}.insteadOf", official)
            self.git(project, "config", "remote.origin.url", official)
        return project

    def advance(self, project):
        seed = self.seeds[project]
        (seed / "revision").write_text("after")
        self.commit(seed, "advance")
        self.git(seed, "push")

    def test_default_list_contains_all_registered_tools(self):
        result = self.run_cli("--list")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [
            str(self.home / "gh/my-cubrid-skills"),
            str(self.home / "gh/cubrid-tc-chronicle"),
            str(self.home / "gh/cubrid-conf-tui"),
            str(self.home / "gh/cubrid-build-coordinator"),
            str(self.home / "gh/cubrid-workenv"),
            str(self.home / "gh/cubrid-worktree"),
            str(self.home / "gh/cubrid-jira"),
            str(self.home / "gh/cubrid-jira-duplicate"),
            str(self.home / "gh/cubrid-xref"),
            str(self.home / "gh/cubrid-ci"),
            str(self.home / "gh/cubrid-ci-watch"),
            str(self.home / "gh/cubrid-pr-flow"),
            str(self.home / "gh/cubrid-qahome-fetcher"),
            str(self.home / "gh/cubrid-oos-context"),
            str(self.home / "gh/csql-future"),
            str(self.home / "gh/cubrid-dev2-pr-calendar"),
            str(self.home / "gh/my-cubrid-workflow"),
            str(self.home / "gh/herdr-commander"),
            str(self.home / "gh/cubrid-teams-dev2-vimkim-bot"),
        ])
        self.assertFalse(self.log.exists())
        self.assertFalse(self.dotfiles_log.exists())

    def test_default_run_syncs_all_registered_tools(self):
        tools = {
            "my-cubrid-skills": "gh/my-cubrid-skills",
            "cubrid-tc-chronicle": "gh/cubrid-tc-chronicle",
            "cubrid-conf-tui": "gh/cubrid-conf-tui",
            "cubrid-build-coordinator": "gh/cubrid-build-coordinator",
            "cubrid-workenv": "gh/cubrid-workenv",
            "cubrid-worktree": "gh/cubrid-worktree",
            "cubrid-jira": "gh/cubrid-jira",
            "cubrid-jira-duplicate": "gh/cubrid-jira-duplicate",
            "cubrid-xref": "gh/cubrid-xref",
            "cubrid-ci": "gh/cubrid-ci",
            "cubrid-ci-watch": "gh/cubrid-ci-watch",
            "cubrid-pr-flow": "gh/cubrid-pr-flow",
            "cubrid-qahome": "gh/cubrid-qahome-fetcher",
            "cubrid-oos-context": "gh/cubrid-oos-context",
            "csql-future": "gh/csql-future",
            "cubrid-dev2-pr-calendar": "gh/cubrid-dev2-pr-calendar",
            "my-cubrid-workflow": "gh/my-cubrid-workflow",
            "herdr-commander": "gh/herdr-commander",
            "cubrid-teams-dev2-vimkim-bot": "gh/cubrid-teams-dev2-vimkim-bot",
        }
        for tool, relative in tools.items():
            project = self.project(tool, relative=relative)
            self.advance(project)
        result = self.run_cli(env=dict(self.env, DAILY_UPDATE_TEST_REVISION="after"))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text().splitlines(), list(tools))
        for relative in tools.values():
            project = self.home / relative
            self.assertEqual(self.git(project, "rev-parse", "HEAD"),
                             self.git(self.seeds[project], "rev-parse", "HEAD"))
        self.assertEqual(self.dotfiles_log.read_text(), "--dotfiles-only\n")
        self.assertLess(result.stdout.index("TEST: dotfiles attempted"),
                        result.stdout.index("── cubrid-conf-tui ──"))

    def test_dotfiles_skip_or_failure_is_reported_and_tools_still_update(self):
        project = self.project("tool")
        for code in (1, 2):
            with self.subTest(code=code):
                self.log.unlink(missing_ok=True)
                result = self.run_cli(
                    project, env=dict(self.env, DAILY_UPDATE_TEST_DOTFILES_RESULT=str(code))
                )
                self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                self.assertIn("daily-update --dotfiles-only", result.stdout)
                self.assertIn("dotfiles", result.stdout + result.stderr)
                self.assertEqual(self.log.read_text(), "tool\n")

    def test_skip_dotfiles_updates_projects_without_general_updater(self):
        project = self.project("delegated")
        (self.root / "bin/daily-update").unlink()
        result = self.run_cli("--skip-dotfiles", project)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text(), "delegated\n")
        self.assertFalse(self.dotfiles_log.exists())
        self.assertNotIn("daily-update --dotfiles-only", result.stdout)

    def test_daily_update_recipe_installs_before_running_and_preserves_results(self):
        source = self.root / "my-cubrid"
        static = source / "static-analysis/static-check/cubrid-static-check"
        static.parent.mkdir(parents=True)
        static.write_text('#!/bin/sh\nexit 0\n')
        members = source / "bin/cubrid-dev2-members"
        members.parent.mkdir(parents=True)
        members.write_text('#!/bin/sh\nexit 0\n')
        status = source / "bin/cubrid-pr-status"
        status.write_text('#!/bin/sh\nexit 0\n')
        status.chmod(0o755)
        shutil.copy2(ROOT / "bin/my-cubrid-link-bin", source / "bin/my-cubrid-link-bin")
        shutil.copyfile(ROOT / "justfile", source / "justfile")
        updater = source / "daily-update-cubrid.py"
        updater.write_text(
            '#!/bin/sh\n[ "$*" = --help ] && exit 0\n'
            'printf "%s\\n" "$*" >> "$DAILY_UPDATE_TEST_LOG"\n'
            'exit "${DAILY_UPDATE_TEST_RESULT:-0}"\n'
        )
        install_dir = self.home / "custom bin"
        install_dir.mkdir()
        installed = install_dir / "daily-update-cubrid"
        installed.write_text('#!/bin/sh\nexit 91\n')
        installed.chmod(0o755)
        for code in (0, 2, 1):
            with self.subTest(code=code):
                result = subprocess.run(
                    [shutil.which("just"), "--justfile", "./justfile", "daily-update"],
                    cwd=source,
                    env=dict(self.env, DAILY_UPDATE_CUBRID_BIN_DIR=str(install_dir),
                             DAILY_UPDATE_TEST_RESULT=str(code)),
                    text=True, capture_output=True, timeout=20,
                )
                self.assertEqual(result.returncode, code, result.stdout + result.stderr)
                self.assertEqual(installed.read_bytes(), updater.read_bytes())
        self.assertEqual(self.log.read_text(), "--skip-dotfiles\n" * 3)
        self.assertFalse(self.dotfiles_log.exists())
        # sync also links bin/ executables, except the installed copy of cubrid-dev2-members.
        self.assertEqual(os.readlink(install_dir / "cubrid-pr-status"), str(status))
        self.assertFalse((install_dir / "cubrid-dev2-members").is_symlink())

    def test_missing_daily_update_is_reported_and_tools_still_update(self):
        project = self.project("tool")
        (self.root / "bin/daily-update").unlink()
        result = self.run_cli(project)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("daily-update is not installed or not on PATH", result.stdout)
        self.assertEqual(self.log.read_text(), "tool\n")
        self.assertFalse(self.dotfiles_log.exists())

    def test_qahome_sync_error_is_a_failure_and_other_tools_continue(self):
        project = self.project("cubrid-qahome", exit_code=3, relative="gh/cubrid-qahome-fetcher")
        other = self.project("other")
        result = self.run_cli(project, other)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("installation exited 3", result.stdout)
        self.assertEqual(self.log.read_text(), "cubrid-qahome\nother\n")

    def test_runs_in_each_checkout_and_deduplicates_directories(self):
        first = self.project("first project")
        second = self.project("second; literal")
        result = self.run_cli(first, first, second)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text(), "first project\nsecond; literal\n")

    def test_failure_and_missing_directory_do_not_stop_remaining_projects(self):
        first = self.project("fails", 7)
        second = self.project("works")
        result = self.run_cli(first, self.root / "missing", second)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text(), "fails\nworks\n")
        self.assertIn("fails", result.stderr)
        self.assertIn("missing", result.stderr)
        self.assertIn("works: updated", result.stdout)

    def test_never_falls_back_to_a_parent_justfile(self):
        self.project("parent")
        child = self.root / "parent/child"
        child.mkdir()
        result = self.run_cli(child)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("local justfile", result.stdout)
        self.assertFalse(self.log.exists())

    def test_missing_sync_recipe_is_a_failure(self):
        project = self.project("no sync")
        (project / "justfile").write_text("other:\n    @true\n")
        self.commit(project)
        self.git(project, "push")
        result = self.run_cli(project)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("Failed steps:", result.stderr)
        self.assertFalse(self.log.exists())

    def test_fetch_and_fast_forward_precede_installation(self):
        project = self.project("tool")
        self.advance(project)
        result = self.run_cli(project, env=dict(self.env, DAILY_UPDATE_TEST_REVISION="after"))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual((project / "revision").read_text(), "after")
        self.assertEqual(self.git(project, "rev-parse", "HEAD"), self.git(self.seeds[project], "rev-parse", "HEAD"))
        self.assertEqual(self.log.read_text(), "tool\n")

    def test_dirty_checkouts_are_preserved_and_other_tools_continue(self):
        for tracked in (True, False):
            with self.subTest(tracked=tracked):
                project = self.project(f"dirty-{tracked}")
                filename = "revision" if tracked else "scratch"
                (project / filename).write_text("local work")
                self.advance(project)
                other = self.project(f"other-{tracked}")
                result = self.run_cli(project, other)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn("dirty checkout", result.stdout)
                self.assertEqual((project / filename).read_text(), "local work")
                self.assertNotIn(f"{project.name}\n", self.log.read_text())
                self.assertIn(f"{other.name}\n", self.log.read_text())

    def test_ahead_and_diverged_checkouts_are_never_installed(self):
        for diverged in (True, False):
            with self.subTest(diverged=diverged):
                project = self.project(f"local-{diverged}")
                (project / "local").write_text("preserve me")
                self.commit(project)
                before = self.git(project, "rev-parse", "HEAD")
                if diverged:
                    self.advance(project)
                result = self.run_cli(project)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn("ahead or diverged", result.stdout)
                self.assertEqual(self.git(project, "rev-parse", "HEAD"), before)
                self.assertFalse(self.log.exists())

    def test_topic_detached_and_untracked_branches_are_skipped(self):
        changes = (
            ("topic", ("switch", "-c", "topic")),
            ("detached", ("checkout", "--detach")),
            ("no-upstream", ("branch", "--unset-upstream")),
        )
        for name, command in changes:
            with self.subTest(name=name):
                project = self.project(name)
                self.git(project, *command)
                result = self.run_cli(project)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn("main tracking origin/main", result.stdout)
                self.assertFalse(self.log.exists())

    def test_linked_and_symlinked_checkouts_are_skipped(self):
        primary = self.project("primary")
        linked = self.root / "linked"
        self.git(primary, "worktree", "add", "--detach", linked)
        symlink = self.root / "symlink"
        symlink.symlink_to(primary, target_is_directory=True)
        for project in (linked, symlink):
            with self.subTest(project=project):
                result = self.run_cli(project)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
                self.assertIn("independent primary checkout", result.stdout)
                self.assertFalse(self.log.exists())

    def test_default_checkout_with_wrong_origin_is_skipped(self):
        name = "cubrid-teams-dev2-vimkim-bot"
        project = self.project(name, relative=f"gh/{name}")
        self.git(project, "config", "remote.origin.url", "https://github.com/someone/other.git")
        result = self.run_cli(project)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("unexpected origin", result.stdout)
        self.assertFalse(self.log.exists())

    def test_missing_remote_main_prevents_installation_from_stale_ref(self):
        project = self.project("stale")
        self.git(self.remotes[project], "update-ref", "-d", "refs/heads/main")
        result = self.run_cli(project)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("fetch failed", result.stdout)
        self.assertFalse(self.log.exists())

    def test_fetch_failure_does_not_stop_other_projects(self):
        project = self.project("offline")
        self.git(project, "config", "remote.origin.url", str(self.root / "missing.git"))
        other = self.project("working")
        result = self.run_cli(project, other)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("fetch failed", result.stdout)
        self.assertEqual(self.log.read_text(), "working\n")

    def test_non_checkout_never_installs(self):
        directory = self.root / "not-git"
        directory.mkdir()
        (directory / "justfile").write_text("sync:\n    @touch forbidden\n")
        result = self.run_cli(directory)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertFalse((directory / "forbidden").exists())

    def test_recipe_removed_upstream_never_falls_back_to_parent(self):
        project = self.project("removed-recipe")
        seed = self.seeds[project]
        (seed / "justfile").unlink()
        self.commit(seed)
        self.git(seed, "push")
        (self.root / "justfile").write_text("sync:\n    @touch forbidden\n")
        result = self.run_cli(project)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("missing local justfile after refresh", result.stdout)
        self.assertFalse((self.root / "forbidden").exists())

    def test_dry_run_does_not_fetch_merge_or_install(self):
        project = self.project("preview-update")
        before = self.git(project, "rev-parse", "origin/main")
        self.advance(project)
        result = self.run_cli("--dry-run", project)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("git fetch", result.stdout)
        self.assertIn("git merge --ff-only", result.stdout)
        self.assertEqual((project / "revision").read_text(), "before")
        self.assertEqual(self.git(project, "rev-parse", "origin/main"), before)
        self.assertFalse(self.log.exists())
        self.assertIn("daily-update --dotfiles-only", result.stdout)
        self.assertIn("chezmoi-apply-unmodified", result.stdout)
        self.assertFalse(self.dotfiles_log.exists())

    def test_partial_sync_returns_two_and_continues(self):
        partial = self.project("partial", 2)
        other = self.project("complete")
        result = self.run_cli(partial, other)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("partial/skipped", result.stdout)
        self.assertEqual(self.log.read_text(), "partial\ncomplete\n")

    def test_dry_run_does_not_execute_recipes(self):
        project = self.project("preview")
        result = self.run_cli("--dry-run", project)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("./justfile sync", result.stdout)
        self.assertFalse(self.log.exists())

    def test_missing_just_reports_an_actionable_error(self):
        project = self.project("tool")
        result = self.run_cli(project, env=dict(self.env, PATH=str(self.root)))
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("just is not installed or not on PATH", result.stderr)
        self.assertNotIn("Traceback", result.stderr)


if __name__ == "__main__":
    unittest.main()
