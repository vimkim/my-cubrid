#!/usr/bin/env bash
set -euo pipefail

database="${1:-vimkimdb}"

exec psql -d "$database" -c "SELECT name, setting, unit, source FROM pg_settings WHERE name IN (
  'max_connections',
  'shared_buffers',
  'effective_cache_size',
  'maintenance_work_mem',
  'checkpoint_completion_target',
  'wal_buffers',
  'default_statistics_target',
  'random_page_cost',
  'effective_io_concurrency',
  'work_mem',
  'huge_pages',
  'min_wal_size',
  'max_wal_size',
  'max_worker_processes',
  'max_parallel_workers_per_gather',
  'max_parallel_workers',
  'max_parallel_maintenance_workers'
);"
