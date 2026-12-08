#!/usr/bin/env bash
set -euo pipefail

database="${1:-vimkimdb}"

for dim in 256 768 1536; do
  for rows in 75000 150000 300000; do
    psql -tAqd "$database" -c "select count(*) from tbl_${dim}_${rows};"
  done
done
