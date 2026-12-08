"""Command routing: update (default), setup, and status."""

import argparse
import json
import shlex
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path

from . import inventory
from .checkout import Failed, Skipped, clone, divergence, inspect, refresh, run_recipe

COMMANDS = ("update", "setup", "status")


@dataclass(frozen=True)
class Variant:
    """One command name with its own bundled inventory."""

    prog: str
    subject: str
    resource: str
    dotfiles: bool
    # Inventory updates skip the recipe when the fast-forward leaves HEAD unchanged.
    skip_unchanged: bool = False


CUBRID = Variant("daily-update-cubrid", "CUBRID tool", "inventory.toml", dotfiles=True)
DEV2 = Variant(
    "daily-update-cubrid-dev2", "dev2 site", "inventory-dev2.toml", dotfiles=False,
    skip_unchanged=True,
)


def parser(variant=CUBRID):
    prog = variant.prog
    first = (
        "refresh dotfiles, then fast-forward and install existing checkouts (default)"
        if variant.dotfiles
        else "fast-forward and install existing checkouts (default)"
    )
    cli = argparse.ArgumentParser(
        prog=prog,
        description=f"Set up, inspect, and update personal {variant.subject} checkouts.",
        epilog=(
            f"Without a command, runs update (so {prog} [DIRECTORY...] "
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
        help=first,
        description=(
            ("Refresh and apply dotfiles, then fetch" if variant.dotfiles else "Fetch")
            + ", fast-forward, and install existing checkouts. Missing inventory "
            "checkouts are reported as not installed unless --install-missing is given, "
            "in which case they are cloned on main and their recipe is run."
            + (
                " Inventory checkouts whose HEAD the fast-forward leaves unchanged "
                "skip their recipe; DIRECTORY arguments always run sync."
                if variant.skip_unchanged
                else ""
            )
        ),
    )
    update.add_argument(
        "projects",
        nargs="*",
        type=Path,
        metavar="DIRECTORY",
        help="project directories (replaces the inventory; their recipe is sync)",
    )
    update.add_argument(
        "--install-missing",
        action="store_true",
        help="clone missing inventory checkouts on main and run their recipe instead of skipping",
    )
    action = update.add_mutually_exclusive_group()
    action.add_argument("--list", action="store_true", help="list selected checkouts")
    action.add_argument(
        "-n", "--dry-run", action="store_true", help="show commands without running them"
    )
    if variant.dotfiles:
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
        cli.error(f"unknown inventory name: {', '.join(unknown)} (see {cli.prog} status)")
    return [known[name] for name in dict.fromkeys(names)] if names else projects


def require(variant, *tools):
    for tool in tools:
        if not shutil.which(tool):
            print(f"{variant.prog}: {tool} is not installed or not on PATH", file=sys.stderr)
            return False
    return True


def setup_hint(variant, names):
    return f"  → {variant.prog} setup " + " ".join(names)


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


def _clone_and_install(project, *, dry_run=False):
    """Clone a missing project on main and run its installation recipe."""
    clone(project.url, project.path, dry_run=dry_run)
    if dry_run:
        print(shlex.join(["just", "--justfile", "./justfile", project.recipe]), flush=True)
        return False
    run_recipe(project.path, project.recipe)
    print(f"{project.name}: installed", flush=True)
    return True


def update(args, projects, variant):
    known = {project.path: project for project in projects}
    paths = args.projects or list(known)
    paths = list(dict.fromkeys(path.expanduser().absolute() for path in paths))

    if args.list:
        for path in paths:
            print(path)
        return 0
    if (not args.dry_run and not require(variant, "just")) or not require(variant, "git"):
        return 1

    # Explicit DIRECTORY runs always run their recipe.
    skip_unchanged = variant.skip_unchanged and not args.projects
    failed, skipped, missing, installed = [], [], [], []
    if variant.dotfiles and not args.skip_dotfiles:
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
            if not args.install_missing:
                print("NOT INSTALLED: no checkout (setup clones it)", flush=True)
                missing.append(project.name)
                continue
            try:
                if _clone_and_install(project, dry_run=args.dry_run):
                    installed.append(project.name)
            except Skipped as error:
                print(f"SKIPPED: {error}", flush=True)
                skipped.append(path)
            except (Failed, OSError) as error:
                print(f"FAILED: {error}", flush=True)
                failed.append(path)
            continue
        if not path.is_dir() or not (path / "justfile").is_file():
            print(f"FAILED: missing project directory or local justfile: {path}", flush=True)
            failed.append(path)
            continue
        print(f"cd {shlex.quote(str(path))}", flush=True)
        try:
            changed = refresh(path, github=project.github if project else None,
                              dry_run=args.dry_run)
            # Refresh can remove the recipe. Never discover a parent justfile.
            if not (path / "justfile").is_file():
                raise Failed("missing local justfile after refresh")
            recipe = project.recipe if project else "sync"
            if skip_unchanged and changed is False:
                print(f"{path.name}: unchanged; {recipe} not run", flush=True)
                continue
            run_recipe(path, recipe, dry_run=args.dry_run)
            if skip_unchanged and args.dry_run:
                print(f"# {recipe} runs only if the fast-forward moves HEAD", flush=True)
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

    if installed:
        print("\nInstalled: " + ", ".join(installed))
    if missing:
        print("\nNot installed: " + ", ".join(missing))
        print(setup_hint(variant, missing))
    if skipped:
        print("\nSkipped steps: " + ", ".join(str(path) for path in skipped))
    if failed:
        print("\nFailed steps: " + ", ".join(str(path) for path in failed), file=sys.stderr)
        return 1
    print("\nPreview complete." if args.dry_run else f"\n{variant.subject} upkeep complete.")
    return 2 if skipped else 0


def setup(args, projects, variant):
    if not require(variant, "git") or (not args.dry_run and not require(variant, "just")):
        return 1
    failed, skipped, installed = [], [], []
    for project in projects:
        print(f"\n── {project.name} ──", flush=True)
        if project.path.exists() or project.path.is_symlink():
            try:
                inspect(project.path, project.github)
                print(f"present: {project.path} ({variant.prog} update refreshes it)", flush=True)
            except Skipped as error:
                print(f"SKIPPED: {project.path} exists and is preserved ({error})", flush=True)
                skipped.append(project.name)
            except (Failed, OSError) as error:
                print(f"FAILED: {error}", flush=True)
                failed.append(project.name)
            continue
        try:
            if _clone_and_install(project, dry_run=args.dry_run):
                installed.append(project.name)
        except Skipped as error:
            print(f"SKIPPED: {error}", flush=True)
            skipped.append(project.name)
            continue
        except (Failed, OSError) as error:
            print(f"FAILED: {error}", flush=True)
            failed.append(project.name)
            continue

    if installed:
        print("\nInstalled: " + ", ".join(installed))
    if skipped:
        print("\nSkipped: " + ", ".join(skipped))
    if failed:
        print("\nFailed: " + ", ".join(failed), file=sys.stderr)
        return 1
    print("\nPreview complete." if args.dry_run else f"\n{variant.subject} setup complete.")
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


def status(args, projects, variant):
    if not require(variant, "git"):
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
        print(setup_hint(variant, missing))
    return 0


def main(argv=None, variant=CUBRID):
    cli = parser(variant)
    args = cli.parse_args(normalize(list(sys.argv[1:] if argv is None else argv)))
    try:
        projects = inventory.load(args.inventory, variant.resource)
    except (OSError, ValueError) as error:
        source = args.inventory or "bundled inventory"
        print(f"{variant.prog}: invalid inventory {source}: {error}", file=sys.stderr)
        return 1
    if args.command == "update":
        return update(args, projects, variant)
    projects = select(cli, projects, args.names)
    if args.command == "setup":
        return setup(args, projects, variant)
    return status(args, projects, variant)


def run(variant):
    try:
        sys.exit(main(variant=variant))
    except KeyboardInterrupt:
        print(f"\n{variant.prog}: interrupted", file=sys.stderr)
        sys.exit(130)


def entry():
    run(CUBRID)


def entry_dev2():
    run(DEV2)
