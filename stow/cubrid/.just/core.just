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
    "{{ source_directory() }}/scripts/ensure-build-jdk.sh"

# Configure the selected CMake preset.
[working-directory(justfile_directory())]
configure: ensure-build-jdk
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" configure
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-clangd.py" auto-refresh

# Select a preset interactively. Autonomous workflows should use the bootstrap script instead.
[working-directory(justfile_directory())]
preset-select:
    "{{ source_directory() }}/scripts/preset-select.sh"

# Set a configure preset non-interactively for this worktree.
[working-directory(justfile_directory())]
preset-set $preset:
    "{{ source_directory() }}/scripts/preset-set.sh" "{{ preset }}"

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
    "{{ source_directory() }}/scripts/logged-build.sh" build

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
    "{{ source_directory() }}/scripts/logged-build.sh" build-and-install "$@"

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
    "{{ source_directory() }}/scripts/run-ctest.sh"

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
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" sh -eu -c '/bin/rm -rf "${CUBRID_BUILD_DIR:?set PRESET_MODE / allow direnv first}/CMakeCache.txt" "${CUBRID_BUILD_DIR:?}/CMakeFiles"'

# Remove the selected build directory after explicit confirmation.
[working-directory(justfile_directory())]
delete-build: confirm-no
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-worktree-env-exec" sh -eu -c '/bin/rm -rf "${CUBRID_BUILD_DIR:?set PRESET_MODE / allow direnv first}"'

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
