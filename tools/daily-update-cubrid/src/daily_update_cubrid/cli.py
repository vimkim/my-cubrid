"""Command routing: update (default), setup, and status."""

import argparse
import json
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

from . import inventory
from .checkout import Failed, Skipped, clone, divergence, inspect, refresh, run_recipe

COMMANDS = ("update", "setup", "status")


def parser():
    cli = argparse.ArgumentParser(
        prog="daily-update-cubrid",
        description="Set up, inspect, and update personal CUBRID tool checkouts.",
        epilog=(
            "Without a command, runs update (so daily-update-cubrid [DIRECTORY...] "
            "keeps working). Checkouts must be clean primary repositories on main "
            "tracking origin/main. Exit status: 0 success, 2 skipped or partial, "
            "1 failure."
        ),
    )
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument(
        "--inventory",
        type=Path,
        metavar="PATH",
        help="TOML inventory to use instead of the bundled one",
    )
    commands = cli.add_subparsers(dest="command", metavar="COMMAND")

    update = commands.add_parser(
        "update",
        parents=[common],
        help="refresh dotfiles, then fast-forward and install existing checkouts (default)",
        description=(
            "Refresh and apply dotfiles, then fetch, fast-forward, and install "
            "existing checkouts. Missing inventory checkouts are reported as not "
            "installed; this command never clones."
        ),
    )
    update.add_argument(
        "projects",
        nargs="*",
        type=Path,
        metavar="DIRECTORY",
        help="project directories (replaces the inventory; their recipe is sync)",
    )
    action = update.add_mutually_exclusive_group()
    action.add_argument("--list", action="store_true", help="list selected checkouts")
    action.add_argument(
        "-n", "--dry-run", action="store_true", help="show commands without running them"
    )
    update.add_argument(
        "--skip-dotfiles",
        action="store_true",
        help="update CUBRID projects after the caller has handled dotfiles",
    )

    setup = commands.add_parser(
        "setup",
        parents=[common],
        help="clone missing inventory checkouts and install them",
        description=(
            "Clone each missing inventory checkout from GitHub on main, then run "
            "its recipe. Existing paths are left unchanged; rerunning is safe."
        ),
    )
    setup.add_argument("names", nargs="*", metavar="NAME", help="inventory names (default: all)")
    setup.add_argument(
        "-n", "--dry-run", action="store_true", help="show commands without running them"
    )

    status = commands.add_parser(
        "status",
        parents=[common],
        help="show each inventory checkout's state without network access",
        description=(
            "Report installed, not installed, and preserved (skipped) checkouts. "
            "Behind/ahead counts use the last fetched origin/main; nothing is fetched."
        ),
    )
    status.add_argument("names", nargs="*", metavar="NAME", help="inventory names (default: all)")
    status.add_argument("--json", action="store_true", help="print one JSON array")
    return cli


def normalize(argv):
    """Keep the historical form: no command means update."""
    if argv and (argv[0] in COMMANDS or argv[0] in ("-h", "--help")):
        return argv
    return ["update", *argv]


def select(cli, projects, names):
    known = {project.name: project for project in projects}
    unknown = [name for name in names if name not in known]
    if unknown:
        cli.error(f"unknown inventory name: {', '.join(unknown)} (see daily-update-cubrid status)")
    return [known[name] for name in dict.fromkeys(names)] if names else projects


def require(*tools):
    for tool in tools:
        if not shutil.which(tool):
            print(f"daily-update-cubrid: {tool} is not installed or not on PATH", file=sys.stderr)
            return False
    return True


def setup_hint(names):
    return "  → daily-update-cubrid setup " + " ".join(names)


def update_dotfiles(*, dry_run=False):
    print("\n── dotfiles ──", flush=True)
    command = ["daily-update", "--dotfiles-only"]
    print(shlex.join(command), flush=True)
    if dry_run:
        print("# git fetch + git merge --ff-only, then chezmoi-apply-unmodified", flush=True)
        return
    if not shutil.which(command[0]):
        raise Failed("daily-update is not installed or not on PATH; install it from dotfiles")
    result = subprocess.run(command, check=False)
    if result.returncode == 2:
        raise Skipped("partial/skipped (daily-update --dotfiles-only exit 2)")
    if result.returncode:
        raise Failed(f"daily-update --dotfiles-only exited {result.returncode}")


def update(args, projects):
    known = {project.path: project for project in projects}
    paths = args.projects or list(known)
    paths = list(dict.fromkeys(path.expanduser().absolute() for path in paths))

    if args.list:
        for path in paths:
            print(path)
        return 0
    if (not args.dry_run and not require("just")) or not require("git"):
        return 1

    failed, skipped, missing = [], [], []
    if not args.skip_dotfiles:
        try:
            update_dotfiles(dry_run=args.dry_run)
        except Skipped as error:
            print(f"SKIPPED: {error}", flush=True)
            skipped.append("dotfiles")
        except (Failed, OSError) as error:
            print(f"FAILED: {error}", flush=True)
            failed.append("dotfiles")
    for path in paths:
        project = known.get(path)
        print(f"\n── {path.name} ──", flush=True)
        if project and not path.exists() and not path.is_symlink():
            print("NOT INSTALLED: no checkout (setup clones it)", flush=True)
            missing.append(project.name)
            continue
        if not path.is_dir() or not (path / "justfile").is_file():
            print(f"FAILED: missing project directory or local justfile: {path}", flush=True)
            failed.append(path)
            continue
        print(f"cd {shlex.quote(str(path))}", flush=True)
        try:
            refresh(path, github=project.github if project else None, dry_run=args.dry_run)
            # Refresh can remove the recipe. Never discover a parent justfile.
            if not (path / "justfile").is_file():
                raise Failed("missing local justfile after refresh")
            run_recipe(path, project.recipe if project else "sync", dry_run=args.dry_run)
        except Skipped as error:
            print(f"SKIPPED: {error}", flush=True)
            skipped.append(path)
            continue
        except (Failed, OSError) as error:
            print(f"FAILED: {error}", flush=True)
            failed.append(path)
            continue
        if not args.dry_run:
            print(f"{path.name}: updated", flush=True)

    if missing:
        print("\nNot installed: " + ", ".join(missing))
        print(setup_hint(missing))
    if skipped:
        print("\nSkipped steps: " + ", ".join(str(path) for path in skipped))
    if failed:
        print("\nFailed steps: " + ", ".join(str(path) for path in failed), file=sys.stderr)
        return 1
    print("\nPreview complete." if args.dry_run else "\nCUBRID tool upkeep complete.")
    return 2 if skipped else 0


def setup(args, projects):
    if not require("git") or (not args.dry_run and not require("just")):
        return 1
    failed, skipped, installed = [], [], []
    for project in projects:
        print(f"\n── {project.name} ──", flush=True)
        if project.path.exists() or project.path.is_symlink():
            try:
                inspect(project.path, project.github)
                print(f"present: {project.path} (daily-update-cubrid update refreshes it)", flush=True)
            except Skipped as error:
                print(f"SKIPPED: {project.path} exists and is preserved ({error})", flush=True)
                skipped.append(project.name)
            except (Failed, OSError) as error:
                print(f"FAILED: {error}", flush=True)
                failed.append(project.name)
            continue
        try:
            clone(project.url, project.path, dry_run=args.dry_run)
            if args.dry_run:
                print(shlex.join(["just", "--justfile", "./justfile", project.recipe]), flush=True)
                continue
            run_recipe(project.path, project.recipe)
        except Skipped as error:
            print(f"SKIPPED: {error}", flush=True)
            skipped.append(project.name)
            continue
        except (Failed, OSError) as error:
            print(f"FAILED: {error}", flush=True)
            failed.append(project.name)
            continue
        print(f"{project.name}: installed", flush=True)
        installed.append(project.name)

    if installed:
        print("\nInstalled: " + ", ".join(installed))
    if skipped:
        print("\nSkipped: " + ", ".join(skipped))
    if failed:
        print("\nFailed: " + ", ".join(failed), file=sys.stderr)
        return 1
    print("\nPreview complete." if args.dry_run else "\nCUBRID tool setup complete.")
    return 2 if skipped else 0


def describe(project):
    row = {"name": project.name, "path": str(project.path), "github": project.github}
    if not project.path.exists() and not project.path.is_symlink():
        return row | {"state": "not-installed", "detail": "no checkout"}
    try:
        inspect(project.path, project.github)
    except (Skipped, Failed, OSError) as error:
        return row | {"state": "preserved", "detail": str(error)}
    counts = divergence(project.path)
    if counts is None:
        return row | {"state": "installed", "detail": "cannot compare with origin/main"}
    behind, ahead = counts
    detail = ", ".join(
        part for part in (f"{behind} behind" if behind else "", f"{ahead} ahead" if ahead else "")
        if part
    )
    return row | {"state": "installed", "detail": detail or "current as of last fetch",
                  "behind": behind, "ahead": ahead}


def status(args, projects):
    if not require("git"):
        return 1
    rows = [describe(project) for project in projects]
    if args.json:
        print(json.dumps(rows, indent=2))
        return 0
    width = max((len(row["name"]) for row in rows), default=0)
    for row in rows:
        print(f"{row['name']:<{width}}  {row['state']:<13}  {row['detail']}")
    missing = [row["name"] for row in rows if row["state"] == "not-installed"]
    if missing:
        print(f"\n{len(missing)} not installed")
        print(setup_hint(missing))
    return 0


def main(argv=None):
    cli = parser()
    args = cli.parse_args(normalize(list(sys.argv[1:] if argv is None else argv)))
    try:
        projects = inventory.load(args.inventory)
    except (OSError, ValueError) as error:
        source = args.inventory or "bundled inventory"
        print(f"daily-update-cubrid: invalid inventory {source}: {error}", file=sys.stderr)
        return 1
    if args.command == "update":
        return update(args, projects)
    projects = select(cli, projects, args.names)
    return setup(args, projects) if args.command == "setup" else status(args, projects)


def entry():
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print("\ndaily-update-cubrid: interrupted", file=sys.stderr)
        sys.exit(130)
