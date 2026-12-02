"""Guarded inspection, refresh, and clone of independent tool checkouts."""

import os
import shlex
import subprocess
from pathlib import Path


class Skipped(Exception):
    """The checkout or installed state must be preserved."""


class Failed(Exception):
    """An operation failed."""


def _git_env():
    """Return a non-interactive environment for git subprocesses."""
    return {**os.environ, "GIT_TERMINAL_PROMPT": "0"}


def git(project, *args):
    return subprocess.run(
        ["git", "-C", str(project), *args],
        check=False,
        capture_output=True,
        text=True,
        env=_git_env(),
    )


def expected_origin(url, github):
    return url in {
        f"https://github.com/{github}",
        f"https://github.com/{github}.git",
        f"git@github.com:{github}",
        f"git@github.com:{github}.git",
    }


def inspect(project, github=None):
    """Read-only guards shared by update and status; raise Skipped or Failed."""
    if project.is_symlink() or not (project / ".git").is_dir():
        raise Skipped("requires an independent primary checkout")
    root = git(project, "rev-parse", "--show-toplevel")
    if root.returncode or Path(root.stdout.strip()) != project.resolve():
        raise Skipped("requires an independent primary checkout")
    status = git(project, "status", "--porcelain", "--untracked-files=all")
    if status.returncode:
        raise Failed("cannot inspect checkout")
    if status.stdout:
        raise Skipped("dirty checkout")
    branch = git(project, "symbolic-ref", "--quiet", "--short", "HEAD")
    upstream = git(project, "rev-parse", "--abbrev-ref", "@{upstream}")
    if (
        branch.returncode
        or upstream.returncode
        or branch.stdout.strip() != "main"
        or upstream.stdout.strip() != "origin/main"
    ):
        raise Skipped("requires main tracking origin/main")
    if github:
        origin = git(project, "config", "--get", "remote.origin.url")
        if origin.returncode or not expected_origin(origin.stdout.strip(), github):
            raise Skipped("unexpected origin")


def divergence(project):
    """Commits (behind, ahead) of origin/main as of the last fetch, or None."""
    result = git(project, "rev-list", "--left-right", "--count", "origin/main...HEAD")
    if result.returncode:
        return None
    behind, ahead = result.stdout.split()
    return int(behind), int(ahead)


def head(project):
    result = git(project, "rev-parse", "--verify", "HEAD")
    if result.returncode:
        raise Failed("cannot read HEAD")
    return result.stdout.strip()


def refresh(project, *, github=None, dry_run=False):
    """Fetch and fast-forward; return whether HEAD moved (None for a dry run)."""
    inspect(project, github)
    before = None if dry_run else head(project)
    commands = (
        ["git", "fetch", "--", "origin", "refs/heads/main:refs/remotes/origin/main"],
        ["git", "merge", "--ff-only", "--", "origin/main"],
    )
    for command in commands:
        print(shlex.join(command), flush=True)
        if dry_run:
            continue
        if command[1] == "merge":
            ancestor = git(project, "merge-base", "--is-ancestor", "HEAD", "origin/main")
            if ancestor.returncode == 1:
                raise Skipped("ahead or diverged checkout")
            if ancestor.returncode:
                raise Failed("cannot compare checkout with origin/main")
        if subprocess.run(command, cwd=project, check=False, env=_git_env()).returncode:
            raise Failed(f"{command[1]} failed")
    return None if dry_run else head(project) != before


def clone(url, path, *, dry_run=False):
    command = ["git", "clone", "--branch", "main", "--origin", "origin", "--", url, str(path)]
    print(shlex.join(command), flush=True)
    if dry_run:
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    if subprocess.run(command, check=False, env=_git_env()).returncode:
        raise Failed("clone failed")


def run_recipe(project, recipe, *, dry_run=False):
    """Run one local just recipe; never discover a parent justfile."""
    if not (project / "justfile").is_file():
        raise Failed("missing local justfile")
    command = ["just", "--justfile", "./justfile", recipe]
    print(shlex.join(command), flush=True)
    if dry_run:
        return
    result = subprocess.run(command, cwd=project, check=False)
    if result.returncode == 2 and recipe == "sync":
        raise Skipped("partial/skipped (sync exit 2)")
    if result.returncode:
        raise Failed(f"installation exited {result.returncode}")
