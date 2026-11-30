set minimum-version := "1.55.0"
set no-cd
set shell := ["sh", "-cu"]

# Read the preset from .env once per run. Nested `just` processes inherit
# both values, and .envrc keeps PRESET_MODE_PIN for this worktree, so a .env
# change during a configure, build or install run cannot switch its preset or
# build directory between steps.
export PRESET_MODE_PIN_ROOT := justfile_directory()
export PRESET_MODE_PIN := if env('PRESET_MODE_PIN_ROOT', '') == justfile_directory() { env('PRESET_MODE_PIN', '') } else { shell('''sed -nE "s/^[[:space:]]*(export[[:space:]]+)?PRESET_MODE[[:space:]]*=[[:space:]]*[\"']?([A-Za-z0-9_][A-Za-z0-9_.-]*)[\"']?[[:space:]]*(#.*)?$/\2/p" "$1/.env" 2>/dev/null | tail -n 1''', justfile_directory()) }

# Recipes that need PRESET_MODE, CUBRID or CUBRID_BUILD_DIR load them through
# bin/cubrid-worktree-env-exec (`direnv exec .` plus a `direnv allow` hint for a
# blocked .envrc). They then work from shells without a direnv hook, such as
# Herdr panes and agent tool shells.

# Running the module name alone lists its recipes instead of running the first one.
[private]
[working-directory(justfile_directory())]
default:
    @just --list core

# Prepare this worktree's personal tooling.
[working-directory(justfile_directory())]
prepare: stow-create
    git submodule update --init cubrid-cci
    direnv allow
    lefthook install

# Reuse JAVA_HOME at the build-tree path required by CUBRID's CMake files.
[private]
[working-directory(justfile_directory())]
ensure-build-jdk:
    #!/usr/bin/env bash
    set -euo pipefail

    build_dir="$("${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" bash -c 'printf "%s" "${CUBRID_BUILD_DIR:?set PRESET_MODE / allow direnv first}"')"
    java_home="$("${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" bash -c 'printf "%s" "${JAVA_HOME:-}"')"
    jdk_dir="$build_dir/vm"
    jdk_home="$jdk_dir/jdk8"
    jdk_archive="$jdk_dir/jdk8.tar.gz"

    cmake -E make_directory "$jdk_dir"

    if [[ -n "$java_home" ]]; then
      for required_path in bin/java bin/javac include/jni.h; do
        if [[ ! -e "$java_home/$required_path" ]]; then
          printf 'JAVA_HOME is not a usable JDK (missing %s): %s\n' "$required_path" "$java_home" >&2
          exit 1
        fi
      done

      java_home="$(realpath -e -- "$java_home")"
      current_jdk=""
      if [[ -L "$jdk_home" ]]; then
        current_jdk="$(realpath -e -- "$jdk_home" 2>/dev/null || true)"
      fi

      if [[ "$current_jdk" != "$java_home" ]]; then
        if [[ -L "$jdk_home" ]]; then
          cmake -E remove "$jdk_home"
        elif [[ -d "$jdk_home" ]]; then
          cmake -E remove_directory "$jdk_home"
        fi
        cmake -E create_symlink "$java_home" "$jdk_home"
      fi

      # pl_install_jdk checks the archive before the JDK directory. Keep a
      # marker so its always-run custom target does not download needlessly.
      cmake -E touch "$jdk_archive"
      printf 'Using JAVA_HOME JDK: %s\n' "$java_home"
      exit 0
    fi

    if [[ -d "$jdk_home" ]]; then
      cmake -E touch "$jdk_archive"
      printf 'Using existing build JDK: %s\n' "$jdk_home"
      exit 0
    fi

    if [[ -L "$jdk_home" ]]; then
      cmake -E remove "$jdk_home"
    fi
    if [[ -e "$jdk_archive" && ! -s "$jdk_archive" ]]; then
      cmake -E remove "$jdk_archive"
    fi

    printf 'JAVA_HOME is not set; downloading the bundled Temurin JDK 8\n'
    cmake -DJDK_DIR="$jdk_dir" -P pl_engine/cmake/install_jdk.cmake

# Configure the selected CMake preset.
[working-directory(justfile_directory())]
configure: ensure-build-jdk
    #!/usr/bin/env bash
    set -euo pipefail
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" configure
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-clangd.py" auto-refresh

# Select a preset interactively. Autonomous workflows should use the bootstrap script instead.
[working-directory(justfile_directory())]
preset-select:
    #!/usr/bin/env bash
    set -euo pipefail

    available_presets="$(
        cmake --list-presets=configure |
        sed -n 's/^[[:space:]]*"\([^"]*\)".*/\1/p'
    )"

    if [[ -z "$available_presets" ]]; then
        printf 'No configure presets found.\n' >&2
        exit 1
    fi

    if ! command -v fzf >/dev/null 2>&1; then
        printf 'fzf is not installed or not in PATH.\n' >&2
        exit 1
    fi

    selected="$(printf '%s\n' "$available_presets" | fzf --prompt='Choose preset:')" || {
        printf 'Preset selection cancelled.\n' >&2
        exit 1
    }

    if [[ -z "$selected" ]]; then
        printf 'No preset selected.\n' >&2
        exit 1
    fi

    just core::preset-set "$selected"

# Set a configure preset non-interactively for this worktree.
[working-directory(justfile_directory())]
preset-set $preset:
    #!/usr/bin/env bash
    set -euo pipefail

    available_presets="$(
        cmake --list-presets=configure |
        sed -n 's/^[[:space:]]*"\([^"]*\)".*/\1/p'
    )"

    if ! grep -Fxq "$preset" <<<"$available_presets"; then
        printf 'Unknown configure preset: %s\n' "$preset" >&2
        printf 'Available presets:\n' >&2
        sed 's/^/  /' <<<"$available_presets" >&2
        exit 2
    fi

    # A running configure, build, install or runtime command reads .env again
    # in later steps. Refuse while any of this worktree's locks is held.
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-preset-guard.py" "$PWD"
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-clangd.py" preset "$preset"

# Select the native command mode for clangd.
[working-directory(justfile_directory())]
clangd mode:
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-clangd.py" select "{{mode}}"

# Refresh the selected mode after an external configure.
[working-directory(justfile_directory())]
clangd-refresh:
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-clangd.py" refresh

# Show the selected mode and database freshness.
[working-directory(justfile_directory())]
clangd-status:
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-clangd.py" status

# Build artifacts and capture the complete log without installing.
[working-directory(justfile_directory())]
build: ensure-build-jdk
    #!/usr/bin/env bash
    set -euo pipefail
    build_dir="$("${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" bash -c 'echo "${CUBRID_BUILD_DIR:?set PRESET_MODE / allow direnv first}"')"
    mkdir -p "$build_dir"
    log_file="$build_dir/build.log"
    echo "Logging build output to: $log_file"
    {
      "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" build
    } 2>&1 | tee "$log_file"

# Build artifacts without log capture or installation.
[working-directory(justfile_directory())]
build-without-log: ensure-build-jdk
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" build

# Install existing build artifacts when the installation is idle.
[working-directory(justfile_directory())]
install:
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" install 0

# Build and install without log capture.
[working-directory(justfile_directory())]
[positional-arguments]
build-and-install-without-log *args: ensure-build-jdk
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" build-and-install "$@"

# Build and install with log capture; --stop-runtime explicitly stops services before installation.
[working-directory(justfile_directory())]
[positional-arguments]
build-and-install *args: ensure-build-jdk
    #!/usr/bin/env bash
    set -euo pipefail
    build_dir="$("${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" bash -c 'echo "${CUBRID_BUILD_DIR:?set PRESET_MODE / allow direnv first}"')"
    mkdir -p "$build_dir"
    log_file="$build_dir/build.log"
    echo "Logging build and installation output to: $log_file"
    {
      "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" build-and-install "$@"
    } 2>&1 | tee "$log_file"

# Configure, then build and install with log capture under one preset.
[working-directory(justfile_directory())]
[positional-arguments]
configure-build-and-install *args: configure
    just core::build-and-install "$@"

# Build first, then wait up to `timeout` seconds for an idle installation and install.
[working-directory(justfile_directory())]
build-and-install-wait timeout='300': ensure-build-jdk
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" build-and-install {{ timeout }}

# Wait up to `timeout` seconds for an idle runtime, then install.
[working-directory(justfile_directory())]
install-wait timeout='300':
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" install {{ timeout }}

# Inspect the selected build and runtime locks without acquiring them.
[working-directory(justfile_directory())]
locks:
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" locks

# Inspect held locks in the current user's runtime namespace.
[working-directory(justfile_directory())]
locks-all:
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" locks --all

# Export the selected build and runtime lock owners as JSON.
[working-directory(justfile_directory())]
locks-json:
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" locks --json

# Run configured ctest tests while holding the runtime lock.
[working-directory(justfile_directory())]
ctest:
    #!/usr/bin/env bash
    set -euo pipefail
    # Load the worktree environment first, so shells without a direnv hook work.
    exec "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" bash -c '
    set -euo pipefail
    build_dir="${CUBRID_BUILD_DIR:?set PRESET_MODE / allow direnv first}"
    socket_tmp="$(bash "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-test-socket-preflight.sh" "$build_dir")"
    if [[ -n "$socket_tmp" ]]; then
      mkdir -p -m 700 "$socket_tmp"
      export CUBRID_TMP="$socket_tmp"
    fi
    exec "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" installation-use 300 -- ctest --test-dir "$build_dir" --output-on-failure --verbose
    '

# Run the currently configured test suite. This is intentionally ctest-only.
[working-directory(justfile_directory())]
test: ctest

# Build artifacts, then run the currently configured test suite.
[working-directory(justfile_directory())]
build-test: build test

# Build, install, then run the currently configured test suite.
[working-directory(justfile_directory())]
build-and-install-test: build-and-install test

# Install the third-party target.
[working-directory(justfile_directory())]
install-3rdparty:
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" install-target 3rdparty/install 0

# Install third-party dependencies and csql utilities.
[working-directory(justfile_directory())]
install-csql-util: install-3rdparty
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" install-target util/install 0

# Choose and build one CMake target interactively.
[working-directory(justfile_directory())]
target:
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" sh -c 'cmake --build --preset "${PRESET_MODE:?set PRESET_MODE / allow direnv first}" --target help | awk -F": " "{print \$1}" | fzf | xargs -r -I {} "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" target {}'

# Choose and build one CMake target with the external fuzzy helper.
[working-directory(justfile_directory())]
target-fuzzy:
    just core::target

# Remove CMake's configure cache after explicit confirmation.
[working-directory(justfile_directory())]
clear-cache: confirm-no
    #!/usr/bin/env bash
    set -euo pipefail
    build_dir="$("${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" bash -c 'printf "%s" "${CUBRID_BUILD_DIR:?set PRESET_MODE / allow direnv first}"')"
    /bin/rm -rf "${build_dir:?}/CMakeCache.txt" "${build_dir:?}/CMakeFiles"

# Remove the selected build directory after explicit confirmation.
[working-directory(justfile_directory())]
delete-build: confirm-no
    #!/usr/bin/env bash
    set -euo pipefail
    build_dir="$("${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" bash -c 'printf "%s" "${CUBRID_BUILD_DIR:?set PRESET_MODE / allow direnv first}"')"
    /bin/rm -rf "${build_dir:?}"

# Remove the selected install directory after explicit confirmation.
[working-directory(justfile_directory())]
delete-install: confirm-no
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" installation-delete 300

# Restow shared CUBRID and GDB files into the current worktree.
[working-directory(justfile_directory())]
stow-shared:
    stow --dir="${MY_CUBRID:-$HOME/my-cubrid}/stow" --target=. cubrid
    stow --dir="${MY_CUBRID:-$HOME/my-cubrid}/stow" --target=. gdb

# Restow shared files and create the worktree-local just module.
[working-directory(justfile_directory())]
stow-create: stow-shared
    CUBRID_SKIP_SHARED_STOW=1 "${MY_CUBRID:-$HOME/my-cubrid}/stow-create.sh"

# Remove shared stowed CUBRID and GDB files from the current worktree.
[working-directory(justfile_directory())]
stow-delete:
    stow -D --dir="${MY_CUBRID:-$HOME/my-cubrid}/stow" --target=. cubrid
    stow -D --dir="${MY_CUBRID:-$HOME/my-cubrid}/stow" --target=. gdb

# Stow the shared cb directory layout.
[working-directory(justfile_directory())]
stow-cb:
    stow -d ~/my-cubrid -t ~/gh/cb stow-cb

# Preserve the former `just core csql CORE` command shape.
[private]
[working-directory(justfile_directory())]
csql CORE:
    just debug core-csql {{ CORE }}

[private]
[working-directory(justfile_directory())]
confirm-no:
    @gum confirm --default=false
