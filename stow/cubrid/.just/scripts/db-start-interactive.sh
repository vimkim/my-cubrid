#!/usr/bin/env bash
set -euo pipefail

my_cubrid="${MY_CUBRID:-$HOME/my-cubrid}"
databases="$("$my_cubrid/bin/cubrid-workenv-db" list)"
if [[ -z $databases ]]; then
  echo 'No registered databases.'
  exit 0
fi
if database="$(printf '%s\n' "$databases" | fzf --height=40% --layout=reverse --border --no-multi --prompt='Start database> ')"; then
  [[ -n $database ]] || exit 0
else
  status=$?
  [[ $status == 1 || $status == 130 ]] && exit 0
  exit "$status"
fi
exec "$my_cubrid/bin/cubrid-build-coordinator.sh" runtime 0 --database "$database" -- cubrid server start "$database"
