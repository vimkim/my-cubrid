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
