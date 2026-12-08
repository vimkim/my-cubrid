#!/usr/bin/env bash
set -euo pipefail

my_cubrid="${MY_CUBRID:-$HOME/my-cubrid}"
server_status="$("$my_cubrid/bin/cubrid-build-coordinator.sh" runtime 0 -- cubrid server status)"
databases="$(awk '($1 == "Server" || $1 == "HA-Server") && !seen[$2]++ {print $2}' <<<"$server_status")"
if [[ -z $databases ]]; then
  echo 'No running database servers.'
  exit 0
fi
if database="$(printf '%s\n' "$databases" | fzf --height=40% --layout=reverse --border --no-multi --prompt='Stop database> ')"; then
  [[ -n $database ]] || exit 0
else
  status=$?
  [[ $status == 1 || $status == 130 ]] && exit 0
  exit "$status"
fi
exec "$my_cubrid/bin/cubrid-build-coordinator.sh" runtime 0 --database "$database" -- cubrid server stop "$database"
