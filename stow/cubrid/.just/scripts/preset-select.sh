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

exec "$(dirname -- "$0")/preset-set.sh" "$selected"
