#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd -- "$(dirname -- "$0")/.." && pwd -P)"
# Link the primary checkout, not a linked task worktree that is removed later.
primary="$repo_root"
if [[ "$(git -C "$repo_root" rev-parse --show-toplevel 2>/dev/null || true)" == "$repo_root" ]]; then
  primary="$(dirname -- "$(git -C "$repo_root" rev-parse --path-format=absolute --git-common-dir)")"
fi

exec "$repo_root/bin/my-cubrid-link-bin" \
  --source "$primary/bin" \
  --dest "${DAILY_UPDATE_CUBRID_BIN_DIR:-$HOME/.local/bin}" \
  --exclude cubrid-dev2-members \
  "$@"
