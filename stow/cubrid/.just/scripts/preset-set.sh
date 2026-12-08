#!/usr/bin/env bash
set -euo pipefail

preset="${1:?Usage: preset-set.sh <preset>}"
my_cubrid="${MY_CUBRID:-$HOME/my-cubrid}"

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
"$my_cubrid/bin/cubrid-preset-guard.py" "$PWD"
"$my_cubrid/bin/cubrid-clangd.py" preset "$preset"
