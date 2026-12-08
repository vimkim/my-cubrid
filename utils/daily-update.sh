#!/usr/bin/env bash
set -uo pipefail

install_missing=0
if [[ "${DAILY_UPDATE_INSTALL_MISSING:-0}" == 1 ]]; then
  install_missing=1
fi
for arg in "$@"; do
  case "$arg" in
    --install-missing) install_missing=1 ;;
    *)
      printf 'daily-update.sh: unknown option: %s\n' "$arg" >&2
      exit 2
      ;;
  esac
done

install_dir="${DAILY_UPDATE_CUBRID_BIN_DIR:-$HOME/.local/bin}"
cubrid_args=(update --skip-dotfiles)
if ((install_missing)); then
  cubrid_args+=(--install-missing)
fi
# Run both even when the first fails; report the worse result (failure > skip > success).
"$install_dir/daily-update-cubrid" "${cubrid_args[@]}"
cubrid=$?
# dev2 sites are server-specific; never auto-clone them from general daily-update.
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
