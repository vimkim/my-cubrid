# Show the personal tooling recipes.
default:
    @just --list

# Install the daily CUBRID and dev2 updaters (one uv tool), cubrid-static-check, and cubrid-dev2-members, then link bin/ commands.
sync:
    #!/usr/bin/env bash
    set -euo pipefail
    install_dir="${DAILY_UPDATE_CUBRID_BIN_DIR:-$HOME/.local/bin}"
    install -d -- "$install_dir"
    # --force replaces the pre-uv copy installed with install(1).
    UV_TOOL_BIN_DIR="$install_dir" uv tool install --reinstall --force ./tools/daily-update-cubrid
    for updater in daily-update-cubrid daily-update-cubrid-dev2; do
      "$install_dir/$updater" --help >/dev/null
      printf 'Installed %s/%s\n' "$install_dir" "$updater"
    done
    install -m 755 -- static-analysis/static-check/cubrid-static-check "$install_dir/cubrid-static-check"
    "$install_dir/cubrid-static-check" --help >/dev/null
    printf 'Installed %s/cubrid-static-check\n' "$install_dir"
    install -m 755 -- bin/cubrid-dev2-members "$install_dir/cubrid-dev2-members"
    "$install_dir/cubrid-dev2-members" --help >/dev/null
    printf 'Installed %s/cubrid-dev2-members\n' "$install_dir"
    "{{ just_executable() }}" --justfile "{{ justfile() }}" --working-directory "{{ justfile_directory() }}" link-bin

# Link the primary checkout's bin/ executables into ~/.local/bin for non-login agent shells.
link-bin:
    #!/usr/bin/env bash
    set -euo pipefail
    # Link the primary checkout, not a linked task worktree that is removed later.
    primary="$PWD"
    if [[ "$(git rev-parse --show-toplevel 2>/dev/null)" == "$(pwd -P)" ]]; then
      primary="$(dirname -- "$(git rev-parse --path-format=absolute --git-common-dir)")"
    fi
    exec bin/my-cubrid-link-bin --source "$primary/bin" \
      --dest "${DAILY_UPDATE_CUBRID_BIN_DIR:-$HOME/.local/bin}" --exclude cubrid-dev2-members

# Verify that ~/.local/bin links every executable in the primary checkout's bin/.
check:
    #!/usr/bin/env bash
    set -euo pipefail
    primary="$PWD"
    if [[ "$(git rev-parse --show-toplevel 2>/dev/null)" == "$(pwd -P)" ]]; then
      primary="$(dirname -- "$(git rev-parse --path-format=absolute --git-common-dir)")"
    fi
    exec bin/my-cubrid-link-bin --source "$primary/bin" \
      --dest "${DAILY_UPDATE_CUBRID_BIN_DIR:-$HOME/.local/bin}" --exclude cubrid-dev2-members --check

# Refresh the installed updaters, then run the CUBRID and dev2 parts of general daily upkeep.
daily-update: sync
    #!/usr/bin/env bash
    set -uo pipefail
    install_dir="${DAILY_UPDATE_CUBRID_BIN_DIR:-$HOME/.local/bin}"
    # Run both even when the first fails; report the worse result (failure > skip > success).
    "$install_dir/daily-update-cubrid" update --skip-dotfiles; cubrid=$?
    "$install_dir/daily-update-cubrid-dev2" update; dev2=$?
    for code in "$cubrid" "$dev2"; do
      case "$code" in 0|2) ;; *) exit "$code" ;; esac
    done
    [[ "$cubrid" == 2 || "$dev2" == 2 ]] && exit 2
    exit 0

# Run the daily-update-cubrid tests against the current source.
test-daily-update-cubrid:
    python3 -B -m unittest discover -s tools/daily-update-cubrid/tests -v
