#!/usr/bin/env bash
set -euo pipefail

repo_root="$(cd -- "$(dirname -- "$0")/.." && pwd -P)"
cd "$repo_root"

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

exec "$repo_root/utils/link-bin.sh"
