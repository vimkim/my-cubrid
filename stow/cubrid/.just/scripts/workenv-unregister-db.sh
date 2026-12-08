#!/usr/bin/env bash
set -euo pipefail

target="${1:-}"
if [ -z "$target" ]; then
  printf 'Usage: just workenv::unregister-db <db-name|--prune-missing>\n' >&2
  exit 2
fi
exec "${CUB_WORKENV_CLI:-cub-workenv}" unregister-db --worktree "$PWD" "$target"
