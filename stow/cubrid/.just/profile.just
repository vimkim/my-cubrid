set minimum-version := "1.55.0"
set no-cd
set shell := ["sh", "-cu"]

host := env_var_or_default("HOST", "0.0.0.0")
dev2_host := "192.168.4.2"
port := env_var_or_default("PORT", "9001")

# Running the module name alone lists its recipes instead of running the first one.
[private]
[working-directory(justfile_directory())]
default:
    @just --list profile

# Dump the current uftrace data as a Perfetto-compatible JSON trace.
[working-directory(justfile_directory())]
uftrace-dump-chrome:
    uftrace dump --chrome >"uftrace/uftrace-chrome-$(date '+%Y%m%d_%H%M%S').json"

# Dump the current uftrace data as folded stacks.
[working-directory(justfile_directory())]
uftrace-dump-flamegraph:
    uftrace dump --flame-graph --sample-time=1us >"uftrace/uftrace-flame-$(date '+%Y%m%d_%H%M%S').log"

# Preview the current uftrace data as a flame graph.
[working-directory(justfile_directory())]
uftrace-preview:
    uftrace dump --flame-graph --sample-time=1us | flamelens

# Serve generated trace JSON through trace_processor.
[working-directory(justfile_directory())]
uftrace-serve:
    trace_processor --httpd --http-ip-address "{{ host }}" --http-port "{{ port }}" ./uftrace/uftrace-chrome-*.json

# Serve generated trace JSON through trace_processor on dev2.
[working-directory(justfile_directory())]
uftrace-serve-dev2:
    trace_processor --httpd --http-ip-address "{{ dev2_host }}" --http-port "{{ port }}" ./uftrace/uftrace-chrome-*.json

# Record system-wide samples for a selected testdb server from this worktree and installation.
[working-directory(justfile_directory())]
perf-record-server:
    exec "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" runtime 300 --database testdb -- bash -euc 'pid="$(${MY_CUBRID:-$HOME/my-cubrid}/bin/my-cubrid-process-select server --interactive)" && exec sudo perf record -F max -g -a -p "$pid"'

# Open the current perf recording.
[working-directory(justfile_directory())]
perf-report:
    sudo perf report -M intel

# Preview the current perf recording as a flame graph.
[working-directory(justfile_directory())]
perf-flamegraph:
    sudo perf script | inferno-collapse-perf | flamelens

# Check whether the installed cosine metric contains native AVX instructions.
[working-directory(justfile_directory())]
check-simd-native:
    "${MY_CUBRID:-$HOME/my-cubrid}/bin/cubrid-build-coordinator.sh" runtime 300 -- objdump -d "$CUBRID/lib/libcubrid.so" | rg metric_cos_gt -A 5 | rg ymm | wc -l
