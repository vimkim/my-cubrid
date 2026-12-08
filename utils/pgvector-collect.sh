#!/usr/bin/env bash
set -euo pipefail

database="${1:?Usage: pgvector-collect.sh <database> <table> <dim> <start> <step> <end>}"
table="${2:?Usage: pgvector-collect.sh <database> <table> <dim> <start> <step> <end>}"
dim="${3:?Usage: pgvector-collect.sh <database> <table> <dim> <start> <step> <end>}"
start="${4:?Usage: pgvector-collect.sh <database> <table> <dim> <start> <step> <end>}"
step="${5:?Usage: pgvector-collect.sh <database> <table> <dim> <start> <step> <end>}"
end="${6:?Usage: pgvector-collect.sh <database> <table> <dim> <start> <step> <end>}"

for ((n = start; n <= end; n += step)); do
  ./enn-bench-pgvector.sh 10 "$n" "$database" "$table" "$dim"
done
