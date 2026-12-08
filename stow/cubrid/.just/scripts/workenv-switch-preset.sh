#!/usr/bin/env bash
set -euo pipefail

p="${1:-${PRESET_MODE:-}}"
i="${2:-${CUBRID:-}}"
if [ -z "$p" ] || [ -z "$i" ]; then
  printf 'Usage: just workenv::switch-preset <preset> <install> (or load PRESET_MODE and CUBRID via direnv)\n' >&2
  exit 2
fi
exec "${CUB_WORKENV_CLI:-cub-workenv}" switch-preset --worktree "$PWD" --preset "$p" --install "$i"
