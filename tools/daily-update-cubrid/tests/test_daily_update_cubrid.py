"""Exercise the updater with real Git remotes and Just in disposable homes."""

import json
import os
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

TOOL = Path(__file__).resolve().parents[1]
ROOT = TOOL.parents[1]
SOURCE = TOOL / "src"
GIT = shutil.which("git")
UV = shutil.which("uv")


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
            PYTHONPATH=str(SOURCE),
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

    def run_cli(self, *args, env=None, dev2=False):
        command = (["-c", "from daily_update_cubrid.cli import entry_dev2; entry_dev2()"]
                   if dev2 else ["-m", "daily_update_cubrid"])
        return subprocess.run(
            [sys.executable, "-B", *command, *map(str, args)],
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
            str(self.home / "gh/my-cubrid-workflow"),
            str(self.home / "gh/cubrid-teams-dev2-vimkim-bot"),
            str(self.home / "gh/my-cubrid-inbox"),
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
            "my-cubrid-workflow": "gh/my-cubrid-workflow",
            "cubrid-teams-dev2-vimkim-bot": "gh/cubrid-teams-dev2-vimkim-bot",
            "my-cubrid-inbox": "gh/my-cubrid-inbox",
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
        shutil.copytree(ROOT / "utils", source / "utils")
        shutil.copyfile(ROOT / "justfile", source / "justfile")
        (source / "tools/daily-update-cubrid").mkdir(parents=True)
        updater = self.root / "fake-updater"
        updater.write_text(
            '#!/bin/sh\n[ "$*" = --help ] && exit 0\n'
            'name=$(basename "$0")\n'
            'printf "%s %s\\n" "$name" "$*" >> "$DAILY_UPDATE_TEST_LOG"\n'
            'case "$name" in\n'
            '  *-dev2) exit "${DAILY_UPDATE_TEST_DEV2_RESULT:-0}" ;;\n'
            '  *) exit "${DAILY_UPDATE_TEST_RESULT:-0}" ;;\n'
            'esac\n'
        )
        updater.chmod(0o755)
        # Contained uv: installs the fake updater where the recipe asks.
        (self.root / "bin/uv").write_text(
            '#!/bin/sh\n'
            '[ "$*" = "tool install --reinstall --force ./tools/daily-update-cubrid" ] || exit 9\n'
            '[ -d tools/daily-update-cubrid ] || exit 9\n'
            f'cp {shlex.quote(str(updater))} "$UV_TOOL_BIN_DIR/daily-update-cubrid"\n'
            f'cp {shlex.quote(str(updater))} "$UV_TOOL_BIN_DIR/daily-update-cubrid-dev2"\n'
        )
        install_dir = self.home / "custom bin"
        install_dir.mkdir()
        installed = install_dir / "daily-update-cubrid"
        installed.write_text('#!/bin/sh\nexit 91\n')
        installed.chmod(0o755)
        # (CUBRID result, dev2 result) -> combined result: failure > skip > success.
        cases = ((0, 0, 0), (2, 0, 2), (0, 2, 2), (1, 0, 1), (0, 1, 1), (2, 1, 1))
        for cubrid, dev2, expected in cases:
            with self.subTest(cubrid=cubrid, dev2=dev2):
                result = subprocess.run(
                    [shutil.which("just"), "--justfile", "./justfile", "daily-update"],
                    cwd=source,
                    env=dict(self.env, DAILY_UPDATE_CUBRID_BIN_DIR=str(install_dir),
                             DAILY_UPDATE_TEST_RESULT=str(cubrid),
                             DAILY_UPDATE_TEST_DEV2_RESULT=str(dev2)),
                    text=True, capture_output=True, timeout=20,
                )
                self.assertEqual(result.returncode, expected, result.stdout + result.stderr)
                self.assertEqual(installed.read_bytes(), updater.read_bytes())
                self.assertEqual((install_dir / "daily-update-cubrid-dev2").read_bytes(),
                                 updater.read_bytes())
        # Both updaters run every time, CUBRID first, even after a failure.
        self.assertEqual(
            self.log.read_text(),
            "daily-update-cubrid update --skip-dotfiles\ndaily-update-cubrid-dev2 update\n"
            * len(cases),
        )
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


    # Setup, status, and inventory: GitHub URLs resolve to local bare remotes.

    def published(self, name):
        """A remote reachable as https://github.com/vimkim/NAME.git, never cloned locally."""
        project = self.project(name)
        shutil.rmtree(project)
        gitconfig = self.root / "gitconfig"
        with gitconfig.open("a") as out:
            out.write(f'[url "{self.remotes[project]}"]\n'
                      f'    insteadOf = https://github.com/vimkim/{name}.git\n')
        self.env["GIT_CONFIG_GLOBAL"] = str(gitconfig)
        return project

    def inventory(self, *names, recipe=None):
        path = self.root / "inventory.toml"
        path.write_text("".join(
            f'[[projects]]\nname = "{name}"\npath = "~/gh/{name}"\ngithub = "vimkim/{name}"\n'
            + (f'recipe = "{recipe}"\n' if recipe else "")
            for name in names
        ))
        return path

    def test_update_reports_missing_inventory_checkouts_as_not_installed(self):
        installed = self.project("present", relative="gh/present")
        inventory = self.inventory("present", "absent", "also-absent")
        result = self.run_cli("--skip-dotfiles", "--inventory", inventory)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text(), "present\n")
        self.assertIn("NOT INSTALLED", result.stdout)
        self.assertIn("Not installed: absent, also-absent", result.stdout)
        self.assertIn("daily-update-cubrid setup absent also-absent", result.stdout)
        self.assertNotIn("FAILED", result.stdout + result.stderr)
        self.assertTrue(installed.is_dir())
        # Explicit directories still fail when missing.
        result = self.run_cli("--skip-dotfiles", self.root / "nowhere")
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)

    def test_setup_clones_missing_checkouts_on_main_and_installs_them(self):
        for name in ("alpha", "beta"):
            self.published(name)
        inventory = self.inventory("alpha", "beta")
        result = self.run_cli("setup", "--inventory", inventory)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text(), "alpha\nbeta\n")
        self.assertIn("Installed: alpha, beta", result.stdout)
        for name in ("alpha", "beta"):
            checkout = self.home / "gh" / name
            self.assertEqual(self.git(checkout, "rev-parse", "--abbrev-ref", "@{upstream}"),
                             "origin/main")
            self.assertEqual(self.git(checkout, "config", "remote.origin.url"),
                             f"https://github.com/vimkim/{name}.git")
        # Rerunning converges: present checkouts are neither cloned nor synced again.
        self.log.unlink()
        result = self.run_cli("setup", "--inventory", inventory)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("present:", result.stdout)
        self.assertFalse(self.log.exists())
        # The cloned checkouts satisfy every update guard.
        result = self.run_cli("--skip-dotfiles", "--inventory", inventory)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text(), "alpha\nbeta\n")

    def test_setup_selects_names_and_uses_the_inventory_recipe(self):
        self.published("alpha")
        self.published("beta")
        inventory = self.inventory("alpha", "beta", recipe="install")
        result = self.run_cli("setup", "--inventory", inventory, "beta", "beta")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("./justfile install", result.stdout)
        self.assertEqual(self.log.read_text(), "beta\n")
        self.assertFalse((self.home / "gh/alpha").exists())

    def test_setup_preserves_existing_paths_and_isolates_failures(self):
        self.published("works")
        occupied = self.home / "gh/occupied"
        occupied.mkdir(parents=True)
        (occupied / "notes").write_text("keep")
        dirty = self.project("dirty", relative="gh/dirty")
        (dirty / "scratch").write_text("local work")
        inventory = self.inventory("occupied", "dirty", "unpublished", "works")
        result = self.run_cli("setup", "--inventory", inventory)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("exists and is preserved", result.stdout)
        self.assertIn("clone failed", result.stdout)
        self.assertIn("Failed: unpublished", result.stderr)
        self.assertEqual((occupied / "notes").read_text(), "keep")
        self.assertEqual((dirty / "scratch").read_text(), "local work")
        self.assertEqual(self.log.read_text(), "works\n")
        self.assertFalse((self.home / "gh/unpublished").exists())

    def test_setup_partial_recipe_and_dry_run(self):
        self.published("preview")
        inventory = self.inventory("preview")
        result = self.run_cli("setup", "--dry-run", "--inventory", inventory)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("git clone --branch main --origin origin -- "
                      "https://github.com/vimkim/preview.git", result.stdout)
        self.assertIn("./justfile sync", result.stdout)
        self.assertFalse((self.home / "gh").exists())
        self.assertFalse(self.log.exists())
        partial = self.project("partial", exit_code=2)
        shutil.rmtree(partial)
        with (self.root / "gitconfig").open("a") as out:
            out.write(f'[url "{self.remotes[partial]}"]\n'
                      "    insteadOf = https://github.com/vimkim/partial.git\n")
        result = self.run_cli("setup", "--inventory", self.inventory("partial"))
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("partial/skipped", result.stdout)

    def test_status_is_offline_and_reports_each_state(self):
        current = self.project("current", relative="gh/current")
        behind = self.project("behind", relative="gh/behind")
        self.advance(behind)
        self.git(behind, "fetch")
        stale = self.project("stale", relative="gh/stale")
        self.advance(stale)  # not fetched: status must not discover it
        dirty = self.project("dirty", relative="gh/dirty")
        (dirty / "scratch").write_text("x")
        inventory = self.inventory("current", "behind", "stale", "dirty", "absent")
        result = self.run_cli("status", "--inventory", inventory, "--json")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        rows = {row["name"]: row for row in json.loads(result.stdout)}
        self.assertEqual(rows["current"]["state"], "installed")
        self.assertEqual(rows["behind"]["behind"], 1)
        self.assertEqual(rows["stale"]["behind"], 0)
        self.assertEqual(rows["dirty"]["state"], "preserved")
        self.assertIn("dirty checkout", rows["dirty"]["detail"])
        self.assertEqual(rows["absent"]["state"], "not-installed")
        self.assertEqual(self.git(stale, "rev-parse", "HEAD"),
                         self.git(stale, "rev-parse", "origin/main"))
        self.assertTrue(current.is_dir())
        result = self.run_cli("status", "--inventory", inventory)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("1 behind", result.stdout)
        self.assertIn("1 not installed", result.stdout)
        self.assertIn("daily-update-cubrid setup absent", result.stdout)
        self.assertFalse(self.log.exists())
        self.assertFalse(self.dotfiles_log.exists())

    def test_bundled_inventory_status_lists_every_tool(self):
        result = self.run_cli("status", "--json")
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        rows = json.loads(result.stdout)
        self.assertEqual(len(rows), 18)
        self.assertTrue(all(row["state"] == "not-installed" for row in rows))
        self.assertNotIn("cubrid-dev2-pr-calendar", {row["name"] for row in rows})
        qahome = next(row for row in rows if row["name"] == "cubrid-qahome")
        self.assertEqual(qahome["github"], "vimkim/cubrid-qahome")
        self.assertEqual(qahome["path"], str(self.home / "gh/cubrid-qahome-fetcher"))

    def test_usage_and_inventory_errors_change_nothing(self):
        inventory = self.inventory("alpha")
        for args in (("setup", "--inventory", inventory, "nosuch"),
                     ("status", "--inventory", inventory, "nosuch"),
                     ("status", "--list"), ("setup", "--skip-dotfiles")):
            with self.subTest(args=args):
                result = self.run_cli(*args)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        bad = self.root / "bad.toml"
        base = inventory.read_text()
        for content in ("{broken", base + "extra = 1\n", base.replace('github = "vimkim/alpha"', 'github = "alpha"'),
                        base + 'recipe = "sync; rm -rf"\n', base + 'unknown = true\n',
                        base.replace("~/gh/alpha", "relative/alpha"), base + base):
            with self.subTest(content=content):
                bad.write_text(content)
                for command in ("update", "setup", "status"):
                    result = self.run_cli(command, "--inventory", bad)
                    self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
                    self.assertIn("invalid inventory", result.stderr)
        self.assertFalse(self.log.exists())
        self.assertFalse(self.dotfiles_log.exists())
        self.assertFalse((self.home / "gh").exists())

    def test_dev2_inventory_lists_dev2_sites_in_order(self):
        result = self.run_cli("--list", dev2=True)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(result.stdout.splitlines(), [
            str(self.home / "gh/cubrid-dev2-site"),
            str(self.home / "gh/cubrid-dev2-pr-calendar"),
            str(self.home / "gh/cubrid-dev2-ai-monitor"),
            str(self.home / "gh/cubrid-gha-monitor"),
            str(self.home / "gh/dev2.vimkim.dev"),
            str(self.home / "gh/cubrid-teams-dev2bot"),
            str(self.home / "gh/my-cubrid-prs"),
            str(self.home / "gh/cubrid-tc-health"),
            str(self.home / "gh/cubrid-dev2-sos"),
            str(self.home / "gh/cubrid-dev2-menu-reco"),
            str(self.home / "gh/hc-commander"),
            str(self.home / "gh/hc-commander-cubrid"),
            str(self.home / "gh/hermes-notify"),
            str(self.home / "gh/my-gh-review"),
            str(self.home / "gh/cubrid-2027-roadmap"),
            str(self.home / "gh/my-cubrid-wiki"),
        ])
        status = self.run_cli("status", dev2=True)
        self.assertEqual(status.returncode, 0, status.stderr)
        self.assertIn("16 not installed", status.stdout)
        self.assertIn("→ daily-update-cubrid-dev2 setup cubrid-dev2-site", status.stdout)

    def test_dev2_update_syncs_sites_without_dotfiles(self):
        tools = {
            "cubrid-dev2-site": "gh/cubrid-dev2-site",
            "cubrid-dev2-pr-calendar": "gh/cubrid-dev2-pr-calendar",
            "cubrid-dev2-ai-monitor": "gh/cubrid-dev2-ai-monitor",
            "cubrid-gha-monitor": "gh/cubrid-gha-monitor",
            "dev2.vimkim.dev": "gh/dev2.vimkim.dev",
            "cubrid-teams-dev2bot": "gh/cubrid-teams-dev2bot",
            "my-cubrid-prs": "gh/my-cubrid-prs",
            "cubrid-tc-health": "gh/cubrid-tc-health",
            "cubrid-dev2-sos": "gh/cubrid-dev2-sos",
            "cubrid-dev2-menu-reco": "gh/cubrid-dev2-menu-reco",
            "hc-commander": "gh/hc-commander",
            "hc-commander-cubrid": "gh/hc-commander-cubrid",
            "hermes-notify": "gh/hermes-notify",
            "my-gh-review": "gh/my-gh-review",
            "cubrid-2027-roadmap": "gh/cubrid-2027-roadmap",
            "my-cubrid-wiki": "gh/my-cubrid-wiki",
        }
        for tool, relative in tools.items():
            self.advance(self.project(tool, relative=relative))
        result = self.run_cli(env=dict(self.env, DAILY_UPDATE_TEST_REVISION="after"), dev2=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text().splitlines(), list(tools))
        self.assertIn("dev2 site upkeep complete.", result.stdout)
        self.assertNotIn("dotfiles", result.stdout)
        self.assertFalse(self.dotfiles_log.exists())

    def test_dev2_inventory_update_skips_recipe_when_head_is_unchanged(self):
        moved = self.project("moved", relative="gh/moved")
        still = self.project("still", relative="gh/still")
        self.advance(moved)
        inventory = self.inventory("moved", "still")
        result = self.run_cli("--inventory", inventory, dev2=True,
                              env=dict(self.env, DAILY_UPDATE_TEST_REVISION="after"))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text(), "moved\n")
        self.assertIn("moved: updated", result.stdout)
        self.assertIn("still: unchanged; sync not run", result.stdout)
        self.assertEqual((moved / "revision").read_text(), "after")
        # A second run finds nothing new and runs no recipe.
        self.log.unlink()
        result = self.run_cli("--inventory", inventory, dev2=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertFalse(self.log.exists())
        self.assertIn("moved: unchanged; sync not run", result.stdout)
        self.assertIn("dev2 site upkeep complete.", result.stdout)

    def test_dev2_unchanged_checkout_still_honors_guards(self):
        still = self.project("still", relative="gh/still")
        (still / "untracked").write_text("x")
        result = self.run_cli("--inventory", self.inventory("still"), dev2=True)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("dirty checkout", result.stdout)
        self.assertNotIn("unchanged", result.stdout)
        self.assertFalse(self.log.exists())

    def test_dev2_explicit_directories_always_run_sync(self):
        still = self.project("still", relative="gh/still")
        inventory = self.inventory("still")
        result = self.run_cli("--inventory", inventory, still, dev2=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text(), "still\n")
        self.assertNotIn("unchanged", result.stdout)

    def test_dev2_dry_run_shows_recipe_and_condition(self):
        still = self.project("still", relative="gh/still")
        self.advance(still)
        result = self.run_cli("--dry-run", "--inventory", self.inventory("still"), dev2=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("./justfile sync", result.stdout)
        self.assertIn("runs only if the fast-forward moves HEAD", result.stdout)
        self.assertEqual((still / "revision").read_text(), "before")
        self.assertFalse(self.log.exists())

    def test_cubrid_inventory_update_runs_recipe_even_when_unchanged(self):
        self.project("still", relative="gh/still")
        result = self.run_cli("--skip-dotfiles", "--inventory", self.inventory("still"))
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text(), "still\n")
        self.assertNotIn("unchanged", result.stdout)

    def test_update_install_missing_clones_missing_updates_present_and_preserves_dirty(self):
        present = self.project("present", relative="gh/present")
        self.advance(present)
        dirty = self.project("dirty", relative="gh/dirty")
        (dirty / "scratch").write_text("keep")
        missing = self.published("missing")
        self.advance(missing)
        inventory = self.inventory("present", "missing", "dirty")
        result = self.run_cli(
            "--skip-dotfiles", "--install-missing", "--inventory", inventory,
            env=dict(self.env, DAILY_UPDATE_TEST_REVISION="after"),
        )
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text().splitlines(), ["present", "missing"])
        self.assertIn("Installed: missing", result.stdout)
        self.assertIn("dirty checkout", result.stdout)
        self.assertEqual((dirty / "scratch").read_text(), "keep")
        cloned = self.home / "gh/missing"
        self.assertEqual(self.git(cloned, "rev-parse", "--abbrev-ref", "@{upstream}"), "origin/main")
        self.assertEqual((cloned / "revision").read_text(), "after")

    def test_update_install_missing_dry_run_previews_without_mutating(self):
        self.published("preview")
        inventory = self.inventory("preview")
        result = self.run_cli("--skip-dotfiles", "--install-missing", "--dry-run", "--inventory", inventory)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertIn("git clone --branch main --origin origin -- https://github.com/vimkim/preview.git", result.stdout)
        self.assertIn("./justfile sync", result.stdout)
        self.assertFalse((self.home / "gh").exists())
        self.assertFalse(self.log.exists())

    def test_update_install_missing_preserves_occupied_and_isolates_failures(self):
        occupied = self.home / "gh/occupied"
        occupied.mkdir(parents=True)
        (occupied / "notes").write_text("keep")
        broken_link = self.home / "gh/broken"
        broken_link.symlink_to(self.root / "nonexistent")
        self.published("works")
        inventory = self.inventory("occupied", "broken", "unpublished", "works")
        result = self.run_cli("--skip-dotfiles", "--install-missing", "--inventory", inventory)
        self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
        self.assertIn("missing project directory or local justfile", result.stdout)
        self.assertIn("clone failed", result.stdout)
        self.assertIn("Installed: works", result.stdout)
        self.assertEqual((occupied / "notes").read_text(), "keep")
        self.assertTrue(broken_link.is_symlink())
        self.assertEqual(self.log.read_text(), "works\n")
        self.assertFalse((self.home / "gh/unpublished").exists())

    def test_update_install_missing_dev2_runs_recipe_for_fresh_clone(self):
        self.project("still", relative="gh/still")
        self.published("newsite")
        inventory = self.inventory("still", "newsite")
        result = self.run_cli("--install-missing", "--inventory", inventory, dev2=True)
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        self.assertEqual(self.log.read_text(), "newsite\n")
        self.assertIn("still: unchanged; sync not run", result.stdout)
        self.assertIn("Installed: newsite", result.stdout)

    def test_update_install_missing_rejected_on_setup_and_status(self):
        inventory = self.inventory("alpha")
        for command in ("setup", "status"):
            with self.subTest(command=command):
                result = self.run_cli(command, "--install-missing", "--inventory", inventory)
                self.assertEqual(result.returncode, 2, result.stdout + result.stderr)

    def test_daily_update_wrapper_propagates_install_missing_only_to_cubrid(self):
        wrapper = ROOT / "utils/daily-update.sh"
        bin_dir = self.root / "wrapper-bin"
        bin_dir.mkdir()
        call_log = self.root / "wrapper-calls.log"
        for name in ("daily-update-cubrid", "daily-update-cubrid-dev2"):
            stub = bin_dir / name
            stub.write_text(f'#!/bin/sh\nprintf "%s:%s\\n" {shlex.quote(name)} "$*" >> "$WRAPPER_LOG"\n')
            stub.chmod(0o755)
        base_env = dict(self.env, DAILY_UPDATE_CUBRID_BIN_DIR=str(bin_dir), WRAPPER_LOG=str(call_log))
        cases = (
            ("default", {}, []),
            ("env-zero", {"DAILY_UPDATE_INSTALL_MISSING": "0"}, []),
            ("env-one", {"DAILY_UPDATE_INSTALL_MISSING": "1"}, []),
            ("cli-flag", {}, ["--install-missing"]),
        )
        for label, extra_env, args in cases:
            with self.subTest(label=label):
                call_log.unlink(missing_ok=True)
                env = dict(base_env)
                env.pop("DAILY_UPDATE_INSTALL_MISSING", None)
                env.update(extra_env)
                result = subprocess.run([str(wrapper), *args], env=env, capture_output=True, text=True, timeout=10)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
                expected_cubrid = (
                    "daily-update-cubrid:update --skip-dotfiles --install-missing"
                    if label in ("env-one", "cli-flag")
                    else "daily-update-cubrid:update --skip-dotfiles"
                )
                self.assertEqual(call_log.read_text().splitlines(), [
                    expected_cubrid,
                    "daily-update-cubrid-dev2:update",
                ])

    def test_dev2_has_no_dotfiles_option_and_names_itself(self):

        result = self.run_cli("--skip-dotfiles", dev2=True)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("daily-update-cubrid-dev2", result.stderr)
        result = self.run_cli("setup", "nosuch", dev2=True)
        self.assertEqual(result.returncode, 2, result.stdout + result.stderr)
        self.assertIn("see daily-update-cubrid-dev2 status", result.stderr)
        self.assertFalse((self.home / "gh").exists())

    @unittest.skipUnless(UV, "uv is required")
    def test_uv_installs_the_project_offline_with_its_entry_point(self):
        bin_dir = self.root / "uv-bin"
        env = dict(self.env, PATH=os.environ["PATH"], UV_TOOL_DIR=str(self.root / "uv-tools"),
                   UV_TOOL_BIN_DIR=str(bin_dir))
        env.pop("PYTHONPATH")
        subprocess.run([UV, "tool", "install", "--offline", "--reinstall", str(TOOL)],
                       env=env, check=True, capture_output=True, text=True, timeout=120)
        for name, count in (("daily-update-cubrid", 18), ("daily-update-cubrid-dev2", 16)):
            installed = bin_dir / name
            for args in (["--help"], ["status", "--json"]):
                result = subprocess.run([str(installed), *args], env=env, cwd=self.root,
                                        capture_output=True, text=True, timeout=20)
                self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertEqual(len(json.loads(result.stdout)), count, name)


if __name__ == "__main__":
    unittest.main()
