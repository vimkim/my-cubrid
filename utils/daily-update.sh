#!/usr/bin/env bash
set -uo pipefail

install_dir="${DAILY_UPDATE_CUBRID_BIN_DIR:-$HOME/.local/bin}"
# Run both even when the first fails; report the worse result (failure > skip > success).
"$install_dir/daily-update-cubrid" update --skip-dotfiles
cubrid=$?
"$install_dir/daily-update-cubrid-dev2" update
dev2=$?

for code in "$cubrid" "$dev2"; do
  case "$code" in
    0|2) ;;
    *) exit "$code" ;;
  esac
done

[[ "$cubrid" == 2 || "$dev2" == 2 ]] && exit 2
exit 0
