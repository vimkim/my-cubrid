set shell := ["nu", "-c"]

host := env_var_or_default("HOST", "0.0.0.0")
dev2_host := "192.168.4.2"
port := env_var_or_default("PORT", "9001")

# List available toast profiling recipes.
[private]
default:
    @just --list

# Run gpt-select.sql via csql.
gpt-select:
    csql -u dba testdb -i ./gpt-select.sql

# Run gpt-insert.sql via csql.
gpt-insert:
    csql -u dba testdb -i ./gpt-insert.sql

# Record standalone gpt-select.sql execution with rr.
rr-record-select:
    rr record csql -u dba testdb -S -i gpt-select.sql

# Replay recorded rr trace with cgdb.
rr-replay:
    rr replay -d cgdb

# Record uftrace for insert-large.sql in standalone mode.
uftrace-record-insert-large:
    csql -u dba testdb -i prepare.sql -S
    uftrace record -N 'linux:schedule' -N db_restart_ex -F db_execute_statement -- csql -u dba testdb -S -i ./insert-large.sql

# Dump Chrome trace JSON for insert-large.
uftrace-dump-chrome-insert-large:
    uftrace dump --chrome o> ./uftrace/uftrace-chrome-insert-large.json

# Serve insert-large Chrome trace via trace_processor.
uftrace-serve-trace-insert-large:
    trace_processor --httpd --http-ip-address {{ host }} --http-port {{ port }} ./uftrace/uftrace-chrome-insert-large.json

# Record uftrace for select-large.sql in standalone mode.
uftrace-record-select-large:
    csql -u dba testdb -i prepare.sql -S
    csql -u dba testdb -i insert-large.sql -S
    uftrace record -N 'linux:schedule' -N db_restart_ex -F db_execute_statement -- csql -u dba testdb -S -i ./select-large.sql

# Dump Chrome trace JSON for select-large.
uftrace-dump-chrome-select-large:
    uftrace dump --chrome o> ./uftrace/uftrace-chrome-select-large.json

# Serve select-large Chrome trace via trace_processor.
uftrace-serve-trace-select-large:
    trace_processor --httpd --http-ip-address {{ host }} --http-port {{ port }} ./uftrace/uftrace-chrome-select-large.json

# Record uftrace for update-large.sql in standalone mode.
uftrace-record-update-large:
    csql -u dba testdb -i prepare.sql -S
    csql -u dba testdb -i insert-large.sql -S
    uftrace record -N 'linux:schedule' -N db_restart_ex -F db_execute_statement -- csql -u dba testdb -S -i ./update-large.sql

# Dump Chrome trace JSON for update-large.
uftrace-dump-chrome-update-large:
    uftrace dump --chrome o> ./uftrace/uftrace-chrome-update-large.json

# Serve update-large Chrome trace via trace_processor.
uftrace-serve-trace-update-large:
    trace_processor --httpd --http-ip-address {{ host }} --http-port {{ port }} ./uftrace/uftrace-chrome-update-large.json
