# Personal CUBRID just modules

## Ownership

`stow/cubrid` is the worktree-local interface for CUBRID server development and
maintenance. Its recipes may depend on an initialized worktree and environment,
including `$CUBRID`, `$CUBRID_BUILD_DIR`, `$CUBRID_DATABASES`, and the current
source-tree layout.

Globally accessible launchers used across CUBRID work contexts belong in
`cubrid-justfiles`. Put a recipe here when it operates on the active worktree or
runtime; put it in `cubrid-justfiles` when it helps select, initialize, or
coordinate work contexts without depending on the stowed worktree interface.

The root `justfile` intentionally exposes only the stable build contract:

- `prepare`, `prepare-vimkim-debug-gcc`, `prepare-debug-gcc`, `configure`, `build`, `install`
- `build-and-install`, `configure-build`, `configure-build-and-install`
- `ctest`, `test`, `build-test`, `build-and-install-test`
- `build-and-install-wait`, `install-wait`

`build` produces artifacts without installing. `install` copies existing artifacts;
`build-and-install` combines both. Add `--stop-runtime` to `build-and-install` only
when deliberately stopping the selected services before installation. The old
`compile`, installing `build`, and `stop-and-build` spellings have been replaced.
`build-test` runs ctest after building; use `build-and-install-test` when tests
need refreshed installed artifacts.

Running `just` lists these commands and the available namespaces. `test` is
currently an honest alias for the configured ctest suite; it does not claim to
run CTP SQL regression tests.

Before ctest starts, `ctest` checks that each test database's PL socket path
(`sp_<db>.sock`) fits the 107-byte Unix socket limit. It reads the database names
from the build directory's fixtures and checks the longest one. An explicit
`CUBRID_TMP` that is too long stops the run. When `CUBRID_TMP` is unset and the
installation path is too long, the run uses a short directory that stays the
same for the installation, `/tmp/cubrid-sock-<hash>`, as `CUBRID_TMP`. A direct
`ctest` call skips this check.

Shared recipes live in these namespaces:

- `core`: preset-aware build, install, ctest, cache, target, and stow workflows
- `db`: local database lifecycle, server control, csql, and configuration
- `workenv`: saved settings, ports/SHM keys, all-worktree reports, and diagnostics
- `ctp`: focused CTP shell-test debugging
- `debug`: cgdb, core, and rr helpers
- `github`: pull-request helpers, including dev2 review requests
- `maint`: formatting and build-tree maintenance
- `profile`: perf and uftrace helpers
- `oos`: shared OOS preparation and isolation testing

`compat.just` contains private compatibility aliases for former flat recipe
names. New callers should use namespaced commands. Remove compatibility entries
only after confirming their old names are no longer used.

Each worktree may provide an optional `local.just` directory managed by
`stow-create.sh`. Ticket-specific scripts and SQL belong there instead of in
the shared modules.

`just prepare` also stows `AGENTS.override.md`, which replaces the stale root
`AGENTS.md` for Codex and loads `/home/vimkim/my-cubrid/CUBRID.md`. Maintain the
override in `my-cubrid/stow/cubrid/AGENTS.override.md`; edits reach every linked
worktree. Optional `AGENTS.user.md` files belong in individual worktree roots.
Preparation also stows `CLAUDE.local.md`, which imports `AGENTS.override.md`
for Claude Code. Claude Code never reads `AGENTS.override.md` itself; the stale
root `CLAUDE.md`/`AGENTS.md` is dropped by `claudeMdExcludes` in
`~/.claude/settings.json`, and nested `AGENTS.md` files load through the
`claude-md-and-agents-md` instruction-files setting.
Preparation adds these root filenames to Git's local `info/exclude`, shared by
linked worktrees, without modifying the upstream `.gitignore` or `AGENTS.md`.
Nested instruction files remain applicable. Start a new Codex or Claude Code
session after preparation or instruction edits so discovery runs again.

Every module recipe explicitly uses the root `justfile` directory as its
working directory. This preserves behavior when `just` is invoked below the
worktree root even though the module sources are stowed symlinks.


## Work environment reports

Run these from a prepared CUBRID worktree (or any directory below it):

| Command | Output |
| --- | --- |
| `just workenv::status` | Complete expected isolation environment, saved allocations, disk settings, socket/info paths, and database storage registrations |
| `just workenv::all-details` | The same complete isolation reports for every Git worktree |
| `just workenv::all` | Allocation table for all Git worktrees of the current repository |
| `just workenv::json` | Current worktree's full saved state in a JSON report |
| `just workenv::all-json` | Full JSON reports for all Git worktrees, suitable for saving or processing with `jq` |
| `just workenv::config` | Actual workenv `cubrid.conf` and `cubrid_broker.conf` contents |
| `just workenv::doctor` | Public CLI's read-only diagnostics for this worktree |
| `just workenv::doctor-json` | Structured schema-1 JSON diagnostics for this worktree |
| `just workenv::doctor-all` | Read-only diagnostics for every Git worktree, continuing after failures |
| `just workenv::env` | Public CLI's environment-loading shell code, printed without executing it |
| `just workenv::clean-sockets` | Preview removal of unbound stale Unix sockets in this worktree's TMP |
| `just workenv::clean-sockets-apply` | Remove verified unbound stale Unix sockets in this worktree's TMP |
| `just workenv::switch-preset` | Switch an idle ready worktree to another dedicated installation and preset |
| `just workenv::deinit` | Preview safe allocation teardown for this worktree |
| `just workenv::unregister-db` | Preview DB registration/receipt removal (`<name>` or `--prune-missing`) |

`status` and `all` read schema-1 `.cub-workenv/state.json` snapshots. Saved
`ready` means initialization completed, not that servers are running or settings
remain healthy. SHM values are allocated keys, not kernel segment IDs or memory
sizes. Use `config` to inspect edited settings and `doctor` for live resource
evidence. Reports never initialize environments, allocate resources, start/stop
servers, or source generated shell code. Isolation details cover the managed
host master/server/broker/PL setup, including the explicit `CUBRID_TMP`,
`CUBRID_DATABASES`, configuration variables and binary/library prefixes. They
are expected values, not measurements of a running process. Disk settings are
reported separately; HA, Manager and containers require their own configuration.

All-worktree commands include uninitialized worktrees and registered paths that
are now missing; they cover the current Git repository, not unrelated clones.
Malformed/unsupported state or missing worktrees produce error entries and a
nonzero exit after reporting the remaining rows. An ordinary uninitialized
worktree is not a reporting error. `doctor-all` returns nonzero if any doctor
invocation fails. JSON reports contain `worktree`, `state` (or null), and `error`
(or null). Initialized worktrees also include `isolation`: expected environment,
current disk settings, database registrations, socket/info paths and inspection
errors. Reports retain the complete saved state.

Helpers honor `MY_CUBRID` for candidate tooling; CLI wrappers honor
`CUB_WORKENV_CLI`. After adding this module, run `just core::stow-shared` in
existing worktrees whose `.just` directory was individually stowed, so the new
module link exists. New worktrees receive it through `just prepare`.


## Release numeric allocations

| Command | Action |
| --- | --- |
| `just workenv::reset` | Preview release for this worktree, using its recorded namespace |
| `just workenv::reset-apply` | Release this idle worktree's ports and SHM assignments |
| `just workenv::reset-all` | Preview release for the default host allocation namespace |
| `just workenv::reset-all-apply` | Release all idle numeric assignments in that namespace |

These delegate to `cub-workenv reset` / `cub-workenv reset-all` and require the companion CLI's
reset support. For a custom namespace use the CLI's `--state-home PATH`.
Unlike `all` reports, `reset-all` follows the allocation registry across Git
repositories. Stop affected instances first. Occupied ports, existing SHM
segments, live sockets, uncertain processes, or a cooperating init/create-db
operation block reset. The commands never kill processes or remove kernel IPC.

Only numeric assignments are released. Unique TMP/install/configuration/storage
paths, databases, logs, registry contents and non-resource tuning remain.
Environment loading is disabled until explicit `cub-workenv init` with the same
recorded install/preset/state-home. Reinitialization reuses unique paths and
allocates the lowest available numeric values in the requested pool; its order
determines assignments after a full reset. Reload old shells after the operation.
See the CLI repository's `docs/reset.md` for the lifecycle and failure contract.

## Prune missing worktrees

```sh
just workenv::prune        # Preview missing linked Git worktrees
just workenv::prune-apply  # Apply eligible Git worktree entries
just workenv::gc           # Preview deleted/orphaned allocations across the registry
just workenv::gc-apply     # Reclaim idle allocations and clean unbound TMP sockets/dirs
just workenv::all          # Check remaining worktrees
```

Prune inspects the current Git repository's registered linked worktrees. Missing
entries without an allocation in the selected namespace need only Git metadata
cleanup. Matching allocations are released only after the allocator's deleted,
inactive-worktree checks pass. Existing and locked worktrees, symlink/uncertain
paths, occupied ports/SHM, remaining TMP entries and live/uninspectable owners
are retained with a `KEEP` reason. Safe entries can be processed even when others
are blocked; retained missing entries make the command exit nonzero.

The namespace defaults to this worktree's recorded state-home, otherwise the
host default. Use `cub-workenv prune --worktree "$PWD" --state-home PATH` for an
explicit namespace (add `--apply` to act). Prune does not search unrelated state
homes or allocation-only records whose Git registration was already removed.
It preserves branches, installations, TMP directories, external databases and
all existing worktrees. It does not kill processes, remove kernel IPC or delete
physical data. See `cubrid-workenv/docs/prune.md` for scope and recovery details.

## Select clangd compilation commands

Run `just configure` in a prepared worktree, then use `just clangd server`,
`just clangd sa`, or `just clangd cs` to select native compile commands. Server
is the default when no mode has been selected. Run `just clangd-status` to see
the selected mode, source database freshness, and fallback sources. Restart
clangd and Serena after changing or refreshing the selection so their indexes
use the selected commands.

The view prefers the selected mode but is not a single-target call graph. For
server the mode order is server, neutral, SA, CS. For SA it is SA, neutral,
server, CS. For CS it is CS, neutral, SA, server. Within each mode, the core
`cubrid`, `cubridsa`, or `cubridcs` target takes priority. Commands for sources
under `unit_tests` prefer test targets. Neutral product variants also have a
preference, in order: `cub_broker`, `cubrid_broker`, `cub_cas`,
`cas_common_lib`, `broker_monitor`, `broker_log_converter`, `cub_master`,
`cubrid-bin`, and `cmdep`. These prefer ordinary broker and CAS products to
ODBC gateway, proxy, and alternate products. Equally ranked commands with
different flags stop generation and report their targets. No flags are added to
or removed from the selected native commands.

`just configure` refreshes the view after a successful configure. Run
`just clangd-refresh` after configuring directly with CMake or the build
coordinator. `just preset` retains the selected mode but makes the database
pending until configuration or refresh for the new preset. A manual `.env`
change requires `just clangd-refresh` before editor use. The helper stores
immutable snapshots under the worktree's `.lsp/` directory and switches the
root `compile_commands.json` link only after a complete generation. It refuses
to replace a regular file or an unrecognized link. A link to a worktree build
database is migrated on the first selection. Snapshots remain available for
reuse; they are not automatically deleted.
