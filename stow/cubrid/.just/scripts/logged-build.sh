#!/usr/bin/env bash
set -euo pipefail

action="${1:?Usage: logged-build.sh <build|build-and-install> [args...]}"
shift

my_cubrid="${MY_CUBRID:-$HOME/my-cubrid}"
build_dir="$("$my_cubrid/bin/cubrid-worktree-env-exec" bash -c 'echo "${CUBRID_BUILD_DIR:?set PRESET_MODE / allow direnv first}"')"
mkdir -p "$build_dir"
log_file="$build_dir/build.log"

case "$action" in
  build) echo "Logging build output to: $log_file" ;;
  build-and-install) echo "Logging build and installation output to: $log_file" ;;
  *)
    printf 'Unknown action: %s\n' "$action" >&2
    exit 2
    ;;
esac

{
  "$my_cubrid/bin/cubrid-worktree-env-exec" "$my_cubrid/bin/cubrid-build-coordinator.sh" "$action" "$@"
} 2>&1 | tee "$log_file"
