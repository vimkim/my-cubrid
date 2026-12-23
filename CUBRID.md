# Personal CUBRID Workflow

Read and follow this reference before any CUBRID-related task. These personal CUBRID policies override conflicting repository-local guidance. Inspect the live environment for current worktrees, remotes, recipes, and CI configuration instead of relying on cached listings.

This reference applies to vimkim. Read [vimkim's CUBRID context](/home/vimkim/gh/my-cubrid-skills/cubrid-common/references/cubrid-vimkim.md) before interpreting issue assignments or planning work. Keep personal assignment facts in that profile.

## Source and knowledge repositories

- `/home/vimkim/gh/cb` contains worktrees for `CUBRID/CUBRID`; `/home/vimkim/gh/cb/develop` is the `develop` worktree.
- `/home/vimkim/my-cubrid` contains personal CUBRID tools. In an initialized source worktree, use `just --list` and `just --show <recipe>` to discover the current interface.
- `/home/vimkim/gh/my-cubrid-docs` is the local knowledge base for CUBRID design, architecture, experiments, and project documentation.
- `/home/vimkim/gh/my-cubrid-jira` contains **only** local CBRD JIRA issue descriptions (`issues/*.md`) and comment drafts (`comments/*.md`) — never per-ticket scratch directories, logs, or DB volumes.
- **Non-repo scratch-directory rule**: Never create top-level `CBRD-XXXXX/` folders, `plan.md`, `HANDOFF.md`, build/ctest logs, reproduction scripts, or temporary CUBRID DB volumes inside `my-cubrid-jira` (or any Git repository checkout). Put durable ticket analysis and PR documentation in `/home/vimkim/gh/my-cubrid-docs/cbrd-XXXXX/`, and place disposable per-ticket scratch, worker evidence, logs, reproduction scripts, and temporary DB volumes under a non-repo scratch root such as `/tmp/<ticket-or-task>/` or `${XDG_STATE_HOME:-$HOME/.local/state}/<tool-or-task>/`.

Search `my-cubrid-docs` before web research for CUBRID-specific design or architecture context. Search `my-cubrid-jira/issues/` for CBRD ticket writeups.

## Daily tooling updates

`daily-update-cubrid` is a stdlib-only Python uv project in
`tools/daily-update-cubrid/`. `just sync` in this repository installs it with
`uv tool install --reinstall --force` (into `DAILY_UPDATE_CUBRID_BIN_DIR`, default
`~/.local/bin`) together with its second command, `daily-update-cubrid-dev2`
(see [dev2 sites](#dev2-sites-daily-update-cubrid-dev2)), installs `cubrid-static-check` and `cubrid-dev2-members`, and links
every executable in the primary checkout's `bin/` into `~/.local/bin`, so
non-login agent shells find commands such as `cubrid-pr-status` and
`cubrid-pr-tc-base-check`. `just check` reports missing or stale links.
`just test-daily-update-cubrid` runs its tests against the current source.

The tool list is the bundled TOML inventory
`tools/daily-update-cubrid/src/daily_update_cubrid/inventory.toml`. Each entry has
`name`, `path`, `github` (`owner/repository`), and an optional single `recipe`
(default `sync`). Malformed entries reject the whole inventory before any work.
`--inventory PATH` selects another file. It has three commands:

- `daily-update-cubrid [update]` first refreshes and applies dotfiles through
  `daily-update --dotfiles-only`, then fetches `origin/main`, fast-forwards each
  eligible checkout, and runs its recipe. A missing inventory checkout is
  reported as not installed with a `setup` hint; it neither fails nor clones
  unless `--install-missing` is passed (which clones missing inventory checkouts
  on `main` and runs their recipe while preserving dirty or occupied paths).
  Positional directories replace the inventory and use `just sync`; a missing
  directory there is a failure. `--list` lists checkout paths; `--dry-run`
  previews commands without fetching, merging, installing, or running dotfiles.
  `--skip-dotfiles` omits the dotfiles step.
- `daily-update-cubrid setup [NAME...]` clones each missing checkout from
  `https://github.com/OWNER/REPO.git` on `main`, then runs its recipe. Existing
  paths are never changed: clean checkouts are reported present, others are
  preserved and skipped. Rerunning is safe; `--dry-run` previews.
- `daily-update-cubrid status [NAME...] [--json]` reports each checkout as
  installed (with behind/ahead counts as of the last fetch), not installed, or
  preserved. It never fetches.

The dotfiles step requires `daily-update` on PATH and uses the configured
chezmoi source: guarded fetch, `git merge --ff-only`, then
`chezmoi-apply-unmodified`. Each command is printed to stdout before it runs.
Dirty, ahead, diverged, detached and unexpected-origin dotfiles sources are
preserved; failed refreshes prevent applying stale sources. Locally edited
deployed targets are preserved by the helper. This mode does not mark the
general daily upkeep complete or load its project inventory.
The general `daily-update` refreshes the clean primary `~/my-cubrid` checkout
and runs `just daily-update` here when its machine enables the `cubrid`
profile. That recipe installs the freshly fetched updaters through `just sync`,
then runs `daily-update-cubrid update --skip-dotfiles` (adding `--install-missing`
when `DAILY_UPDATE_INSTALL_MISSING=1`, set by `daily-update --install-missing`)
and then `daily-update-cubrid-dev2 update` (never passing `--install-missing`,
since dev2 sites are server-specific). The second runs even when the first fails;
the recipe exits with the worse result (failure, then skip, then success).
This avoids a second dotfiles application. Skips and failures propagate to the general daily
summary. Disable the `cubrid` profile on a machine (see vimkim/dotfiles
`docs/daily-update.md`) to stop this automatic integration there.

`cubrid-qahome` keeps its `~/gh/cubrid-qahome-fetcher` checkout name and
location. Every current entry uses `just sync`; `cubrid-ci` provides it as an
alias of `just install`.
`csql-future` is a standalone Python uv tool; its `just sync` runs
`uv tool install --reinstall .` and installs `csql-future` on the user PATH.
`cubrid-ci-watch` is a standalone Python uv tool; its `just sync` installs
`cubrid-ci-watch` on the user PATH, and its background poller runs as user
systemd unit `cubrid-ci-watch.service`.
`cubrid-pr-flow` is a standalone Python uv tool; its `just sync` installs
`cubrid-pr-flow` on the user PATH, and its orchestrator runs as user
systemd unit `cubrid-pr-flow.service`.
`my-cubrid-workflow` uses its `just sync` recipe.
`cubrid-worktree` uses `just sync` (aliased as `just install`) to install its Python uv tool on the user PATH.
`cubrid-xref` uses `just sync` (aliased as `just install`) to install its Python uv tool on the user PATH.
`my-cubrid-inbox` uses `just sync` (aliased as `just install`) to install its Python uv tool and its bundled `my-cubrid-inbox` skill.
`my-cubrid-skills` uses `just sync` to reconcile its skill collection.
`cubrid-tc-chronicle` uses `just sync` to reinstall the CLI. Its CI evidence
collection still requires an explicit `cubrid-tcc sync-data` invocation.
The Nushell `cs` alias calls `csql.sh`, which keeps database selection and SA/CS
verification before launching this wrapper with the active environment's `csql`.
Checkouts must be clean primary repositories on `main` tracking `origin/main`;
defaults also require the corresponding `vimkim` GitHub origin.
Dirty, ahead, diverged, detached, topic, linked, and symlinked checkouts are
preserved and skipped. A fetch failure prevents installation from stale sources.
Independent steps continue after a dotfiles or tool skip or failure. Exit status is 0 for
success, 2 for skips/partial sync, and 1 for any failure.

### dev2 sites: daily-update-cubrid-dev2

`daily-update-cubrid-dev2` is the same updater with a separate bundled
inventory, `tools/daily-update-cubrid/src/daily_update_cubrid/inventory-dev2.toml`.
It lists checkouts that serve a dev2 site or run a dev2 service:
`cubrid-dev2-site` (the portal at `http://192.168.4.2:9999/`),
`cubrid-dev2-pr-calendar` (moved here from `daily-update-cubrid` on 2026-12-01),
`cubrid-dev2-ai-monitor`, `cubrid-gha-monitor`, `dev2.vimkim.dev`,
`cubrid-teams-dev2bot` (the dev2bot status site at `http://192.168.4.2:8774/`), `my-cubrid-prs` (the 내 PR dashboard at
`http://192.168.4.2:8771/`, CLI `my-cubrid-prs`, and bundled skill `my-cubrid-prs`
installed via `just sync`; renamed from `cubrid-my-prs` on 2026-12-01), and
`cubrid-tc-health` (the CUBRID develop TC health dashboard at
`http://192.168.4.2:8772/`, REST API, CLI `cubrid-tc-health`, and bundled skill
`cubrid-tc-health` installed via `just sync`), and `cubrid-dev2-sos` (the dev2
server load and allowlisted Podman container recovery dashboard at
`http://192.168.4.2:8773/`), and `cubrid-dev2-menu-reco` (the Samseong Station
casual dinner recommender at `http://192.168.4.2:8775/`), `hc-commander`
(the `hcc auto` status site at `http://192.168.4.2:8776/`, CLI tools `hcc`,
`hc-commander`, `hcc-web`, and bundled skills; replaced `herdr-commander`),
`hc-commander-cubrid` (CUBRID companion plugin for `hc-commander`), and `hermes-notify` (the
Discord outbox status and control dashboard at `http://192.168.4.2:8777/`,
CLI tools `hermes-notify` and `hermes-notify-web`), `my-gh-review` (the
리뷰할 PR dashboard at `http://192.168.4.2:8778/` for PRs that request or got
my review, CLI `my-gh-review`, and bundled skill `my-gh-review` installed via
`just sync`), `cubrid-2027-roadmap` (the CUBRID 2027 engineering roadmap
site at `http://192.168.4.2:8779/` and `https://cubrid-2027-roadmap.pages.dev/`),
and `my-cubrid-wiki` (the Korean CUBRID engine architecture wiki at
`http://192.168.4.2:8780/`). It has the same `update` (including `--install-missing`),
`setup`, and `status` commands and checkout guards, but never runs the dotfiles step and has no
`--skip-dotfiles` option. Each entry's `just sync` installs what the running
code needs, then restarts that checkout's services only if they are already
running; stopped services stay stopped. An inventory `update` runs `just sync`
only when the fast-forward moved the checkout's HEAD, so a day with no new commits
restarts nothing; explicit `DIRECTORY` arguments and `setup` always run it.
A sync that failed after a fast-forward is not retried on the next quiet day:
run `daily-update-cubrid-dev2 update ~/gh/<site>` to rerun it. `just sync` never
rewrites unit files, bindings, or boot settings. `cubrid-teams-dev2-vimkim-bot` stays in
`daily-update-cubrid`: it is a CLI, not a dev2 site.
To register a new dev2 site on the portal and in this inventory, use the
`cubrid-dev2-site-register` skill bundled in `~/gh/cubrid-dev2-site`.

Personal workflow decision, 2026-10-22: the owner excludes `grill-tui`,
`gh-pr-comments-fetch`, `cubrid-dev2-pr`, and `volmap` from both daily updaters.
This decision reflects personal workflow, not project quality, maturity,
maintenance, or deprecation. Change these defaults only after an explicit owner
decision. `work-tracker` and `my-skills` remain managed by the general
`daily-update` command. As of 2026-11-16, `my-cubrid-skills` and
`cubrid-tc-chronicle` are managed here. The general inventory retains
`my-cubrid-skills` with `update = false` to protect its identities and skill
names from third-party maintenance and pruning.

Deprecation decision, 2026-10-22: use `cubrid-conf-tui` for interactive
configuration editing. `cubrid-ini-fzf` is deprecated and removed from
`daily-update-cubrid` and the shared `db::ini` recipe. Use
`just cubrid-conf-tui [DATABASE]` from a prepared worktree. The TUI currently
edits `[common]` only; support for `[standalone]` and `[@DATABASE]` is a required
follow-up tracked in its [README TODO](https://github.com/vimkim/cubrid-conf-tui#todo).

## Local development

For the presets—and before editing `stow/cubrid/CMakeUserPresets.json`—read [CMake user presets](docs/cmake-presets.md). Keep that guideline in sync with any preset change and run `just test-cmake-presets` in `my-cubrid`.

- Before adding a function definition under `src/`, follow the [CUBRID function reuse procedure](/home/vimkim/gh/my-cubrid-skills/cubrid-common/references/function-reuse.md).
- Use the personal `just` recipes for local development: `just configure` generates build rules, `just build` produces artifacts, and `just install` installs existing artifacts.
  - Use `just build-and-install` for both stages, or `just configure-build-and-install` to include configuration. `just configure-build` omits installation.
  - `just build-test` builds and runs configured ctest tests. Use `just build-and-install-test` when tests need refreshed installed artifacts.
  - Explicit service stops use `just build-and-install --stop-runtime`.
  - `just build-and-install` finishes within 2 min for the first build, and within 20 secs for second build (thanks to ccache).
- In CUBRID organization-facing documentation, pull-request text, reviewer instructions, and verification steps, express the workflow with project-provided scripts, CMake, or ctest rather than personal recipes.
- Preserve existing indentation exactly and keep formatting changes semantically necessary. Report unexplained indentation-only changes as possible GNU indent issues.
- Most CUBRID `.c` sources compile as C++, while legacy `.c` and `.h` files are formatted with GNU indent. Wrap C++-specific syntax added to those legacy files exactly as follows so GNU indent preserves it:

```c
/* *INDENT-OFF* */
C++ syntax code
/* *INDENT-ON* */
```

- The repository-local blanket ban on C++ exceptions is stale for throwing STL operations. Prefer new `.cpp` files for new STL code; catch exceptions at the call site and immediately translate them into CUBRID's C-style error handling, including when STL must be used in an existing `.c` file.

## Source worktrees and remotes

- Apply this naming and creation workflow to newly created worktrees; keep existing legacy worktrees and branches unchanged.
- Ticket-first naming (directory basename and matching local branch under `~/gh/cb/`):
  - `CBRD-NNNNN`: single original PR preparation, or first PR code review when `CBRD-NNNNN` is unoccupied.
  - `CBRD-NNNNN-<summary>`: derived worktrees (backports, follow-ups, experiments) and non-PR worktrees (tests, benchmarks, diagnostics, reproductions). Allowed whether or not `CBRD-NNNNN` already exists.
  - `CBRD-NNNNN-pr-<N>`: PR code review fallback when `CBRD-NNNNN` is already occupied.
  - `PR-<N>`: PR code review when the PR title contains no ticket key.
  - Keep `<summary>` in short kebab-case (`[A-Za-z0-9][A-Za-z0-9._-]*`), without `/` (which collides with `refs/heads/CBRD-NNNNN`), and without a second distinct ticket key.
- Entry is `pwd`-independent: use `cubrid-worktree` (distributed from `~/gh/cubrid-worktree` via `just sync` / `just install`) or the global recipes in `~/my-cubrid/cubrid-justfiles/justfile` (`worktree`, `worktree-open`, `worktree-list`, `pr-review`, `pr-review-all`). They resolve `~/gh/cb/develop` automatically from any starting directory, create `~/gh/cb/<name>`, run `prepare-build`, and open the target in Herdr when `HERDR_ENV=1`.
- Herdr topology follows one Space per ticket (`CBRD-NNNNN`; 1 CBRD = 1 Space Lead): create the Space if missing (`herdr-next-to-current`, falling back to `herdr workspace create`), or open a new Tab inside that existing ticket Space for derived or additional ticket worktrees.
- PR code reviews follow `cubrid-worktree` as the single source of truth for Space and Tab names. When the ticket Space already exists, the review runs in a non-primary `review-pr-<N>` Tab inside it; `cubrid-pr-flow` then sends one single-line FYI notice to that Space Lead (`tabs[0]`) only when it is `idle` or `done`. An isolated `<TICKET>-pr-<N>-review` Space (`PR-<N>-review` when the PR title has no ticket key) is the fallback when no ticket Space exists or the Space reaches its sub-tab or agent limit. Review cleanup closes the `review-pr-<N>` Tab or the `-review` Space, never `tabs[0]` or the parent ticket Space.
- `cubrid-worktree review` records both `branch.<name>.pr-url` and `branch.<name>.cubrid-role = review`. Keep review checkouts excluded from standing PR push/CI authorization.
- `origin` is the CUBRID organization remote and `vk` is the personal fork. Use `vk` for ordinary personal branches and `origin` for `feature/*` branches.

If `justfile` or environment links do not exist in a CUBRID source worktree, run this inside the worktree:

```sh
just -f ~/my-cubrid/cubrid-justfiles/justfile -d . prepare-build
```

This prepares the worktree for build-ready, and stows the personal justfile.

Remote selection is routing policy, not permission to push. Inspect the current branch and remotes before any publication action.

## Dev2 team membership

[GitHub CUBRID/dev2](https://github.com/orgs/CUBRID/teams/dev2/members) defines the current Dev2 roster. Run `cubrid-dev2-members` for one GitHub login per line or add `--json` for a JSON array. Install the command with `just sync` from this repository.

The command keeps the roster in `${XDG_CACHE_HOME:-$HOME/.cache}/my-cubrid/dev2-members.json` for 30 days. Use `--refresh` for current membership. On a failed refresh, the command exits with an error and preserves the previous cache. Use the live [PR approval gate](/home/vimkim/gh/my-cubrid-skills/cubrid-common/SKILL.md#pr-approval-gate) for merge decisions.

## Testcase repositories

| Suite | Repository root | Develop worktree |
|---|---|---|
| `test_medium`, `test_sql` | `/home/vimkim/gh/cubrid-testcases` | `/home/vimkim/gh/cubrid-testcases/develop` |
| `test_shell` | `/home/vimkim/gh/cubrid-testcases-private-ex` | `/home/vimkim/gh/cubrid-testcases-private-ex/develop` |

The private testcase repository is available locally and may be used when the task requires it. For testcase changes associated with a CUBRID pull request, use the authoritative branch name `tc/pr-<PR number>` in both testcase repositories and create corresponding worktrees as needed.

Keep `tc/pr-<N>` PRs open during development, review, and CI, and **never manually merge or close them**: `CUBRIDQA-1742` (`#9130`) enforces `tc-sync-bot: merge-guard` on `develop` of `CUBRID/cubrid-testcases` and `CUBRID/cubrid-testcases-private-ex`, so `tc-pin.yml` (`app/cubrid-tc-sync-bot`) squash-merges changed `tc/pr-<N>` PRs (appending `Co-authored-by: <engine PR author>`) and `tc-branch-finalize.yml` closes empty ones after the engine PR merges. `CUBRID/cubrid-testcases-private` is unchanged. Before recommending or performing TC or engine merge actions, follow [Testcase lifecycle](/home/vimkim/gh/my-cubrid-skills/cubrid-common/references/testcase-lifecycle.md).

For changed `tc/pr-<N>` PRs opened by `vimkim` in `CUBRID/cubrid-testcases` or `CUBRID/cubrid-testcases-private-ex`, assign `hornetmj` as the default reviewer (unless `vimkim` explicitly specifies another reviewer). Always check live `reviews`/`reviewRequests` first so you never re-request `hornetmj` when he is already requested or his latest non-`COMMENTED` review is already `APPROVED` (even on an earlier commit).

For engine PRs opened by `vimkim` in `CUBRID/cubrid`, always request `hornetmj` as a reviewer once the PR is Open (never on a Draft), in addition to any reviewer already requested, after the same live check. See [Default engine PR reviewer](/home/vimkim/gh/my-cubrid-skills/cubrid-common/references/cubrid-vimkim.md#default-engine-pr-reviewer).

Across all CUBRID PRs (`CUBRID/cubrid`, `CUBRID/cubrid-testcases`, and `CUBRID/cubrid-testcases-private-ex`) and all teammates/reviewers (`hornetmj` included), once a reviewer's latest non-`COMMENTED` (and non-`PENDING`) GitHub review is `APPROVED`, **never** re-request review from them (`gh pr edit --add-reviewer` or `POST /requested_reviewers`) after follow-up edits, rebases, or merges — even when `headRefOid` has moved since their approval, because re-requesting resets an existing GitHub approval back to pending. Re-request review from them only if `vimkim` explicitly names that reviewer and instructs a re-request, or if their latest non-`COMMENTED` review is `CHANGES_REQUESTED` or `DISMISSED`.

Across all PRs (human reviewers and Greptile), agents reply to review threads and **never** manually resolve them (`resolveReviewThread` / `unresolveReviewThread` forbidden). For replied Greptile review threads, do not manually resolve them: post `@greptileai review this` (once per round — automatically through `cubrid-pr-flow` during Option A, or via the `resolve-greptile-comments` skill outside `cubrid-pr-flow`) so Greptile re-reviews and resolves its own threads. Only threads remaining unresolved after Greptile's re-review and human reviewer threads are resolved by `vimkim` personally (see [Review thread ownership](/home/vimkim/gh/my-cubrid-skills/cubrid-common/references/cubrid-vimkim.md#review-thread-ownership)).

Final engine PR merges run **only** through `cubrid-pr-flow.service` (`auto_merge_pr = true` with `--strict-auto` fail-closed verification, no cooldown) or the user-invoked `/cubrid-pr-merge <PR>` skill (`pr-final-merge-handoff`), and only for engine PRs that `vimkim` both opened and is assigned to (`tc/pr-<N>` PRs are never merged or closed manually—`tc-pin` handles them after the engine PR merges). Both paths automatically branch between green-CI self-merge (`plan` -> `execute`, merging only the engine PR, enforcing `check_post_code_approval` and `merge_resolution_warning`) and `@mhoh3963` automated force-merge request (`force-merge-plan` -> `force-merge-request`, keeping TC PRs open, `develop`-targeted PRs only) when `Check TC PRs` passes and required CI failures are verified PR-unrelated (`cubrid-tc-health`), when the PR modifies only `unit_tests/` (GitHub lint checks + local `ctest` passed), or when only submodule pointers (`cubridmanager`, `cubrid-jdbc`, `cubrid-cci`) changed (merges without review). In ordinary interactive/Herdr sessions, status reports, or decision briefs (including `/musk` and `/decide`), keep `cubrid:no_merge` and direct the user to `/cubrid-pr-merge <PR>` once reviews and readiness pass; never propose a manual TC-close/merge sequence, ask for ad-hoc merge permission, or run `gh pr merge` directly on a `CUBRID/cubrid` engine PR.

For incoming CUBRID code reviews (`cubrid-code-review` / `cubrid-review-intake`, standing policy updated 2026-12-09), publishing the report to `my-cubrid-docs/main`, posting PR review/summary comments, and submitting a binary formal GitHub review require no user approval: submit `APPROVE` automatically when zero blocking issues remain (`blocking_count == 0` and `follow_up_required == false`, even with `P3` minor notes), or `REQUEST_CHANGES` when blocking issues or material unresolved risks remain (never `COMMENT`-only on another author's open PR at a matching snapshot).

### Standing autonomous authorization (2026-12-23)

Under [vimkim's CUBRID context](/home/vimkim/gh/my-cubrid-skills/cubrid-common/references/cubrid-vimkim.md#standing-autonomous-execution-authorization), agents execute the following routine workflow operations without pausing for human approval once all required checks pass:

- Stage 1 (`PLAN_READY`) -> Stage 2 implementation start (`confirmed-issue-flow intake` defaults to continuous `auto_pr=True`; still pause and escalate when a major design trade-off or ambiguity arises).
- External Draft PR publication (pushing personal branches to `vk` with `--force-with-lease` if rebased, creating `--draft --assignee vimkim` PRs, and updating PR descriptions after `check-pr-material.sh`, `check-shared-links.py`, and `my-cubrid-docs` Tier 1 integration).
- External JIRA publication and creation (`cubrid-jira update --yes`, `comment --yes`, and new follow-up/split `create --yes` after `validate-issue-draft.py`, `cubrid-jira-dup`, `check-shared-links.py`, `my-cubrid-jira` push, required fields, AI authorship disclosure, and `Planned Version(s)` untouched checks).
- PR Ready transition (`gh pr ready`) and requesting default reviewer `hornetmj` (Open engine PRs after `cubrid-pr-flow` gate, changed `tc/pr-<N>` PRs, and standalone TC PRs after `merge-guard` passes), never re-requesting already-`APPROVED` reviewers.
- Forward-only JIRA status transitions (`Confirmed -> Analysis -> Develop -> Handover`, never backward, never auto-triaging `Open`, never touching `Planned Version(s)`).
- Legitimate CI triggers (`/run all`, `/run <suite>`, `/run rerun <run-id>` for new heads, `stale base` refreshes, TC fixes under `cases/`/`answers/`, or dead/missing shard recovery) after `cubrid-pr-tc-base-check`, `cubrid-tc-rules-check`, and active-run checks pass (still blocking same-head flaky reruns when `likely_new == 0`).

Preserved hard-stops: manual final engine PR merges (`gh pr merge` / `/cubrid-pr-merge`), manual merge or close of `tc/pr-*` PRs, re-requesting already-`APPROVED` reviewers, manual `resolveReviewThread`/`unresolveReviewThread`, bare `git push --force`, and touching JIRA `Planned Version(s)` during creation, triage, or unmerged work (the sole narrow exception is post-merge promotion to `guava` when a `huckleberry`-tagged/planned issue merges into `develop`, updating all three fields — `Fix Version/s`, `Affects Version/s` preserving earlier `10.2..11.4` if present, and `Planned Version(s)` — via `cubrid-jira update --allow-planned-version --planned-version ...` or `pr-final-merge-handoff cleanup --jira-resolve-fixed`).

For standalone non-`tc/pr-*` TC PRs (including TC-only changes after `tc-sync-bot: merge-guard` shows `OK to merge.`) and any direct testcase merge outside `/cubrid-pr-merge`, apply the [PR approval gate](/home/vimkim/gh/my-cubrid-skills/cubrid-common/SKILL.md#pr-approval-gate) — show the current per-reviewer result before asking for permission and again immediately before each merge.

## CI and regression testing

- Pull requests targeting `develop` must pass `Check TC PRs` and CUBRID CI, or qualify for `@mhoh3963` automated force-merge request (checked every 30 minutes 24/7 including weekends; `.github`/`.circleci`/`Jenkinsfile` changes merge weekdays 07–15 KST only; contact `@mhoh3963` on Teams if urgent) via `/cubrid-pr-merge <PR>` when `Check TC PRs` passes and all failing tests are proven PR-unrelated (`cubrid-tc-health`), when only `unit_tests/` files changed (GitHub lint checks + local `ctest` passed), or when only submodule pointers (`cubridmanager`, `cubrid-jdbc`, `cubrid-cci`) changed. Automated force-merge requires zero unresolved review threads (including bots) and `develop` as the target; editing the request comment withdraws the request and pushing commits after requesting prevents merge, so always re-request with a new comment. Standing automatic `/run rerun` is disabled (`0` per head) so PR-unrelated failures are not pointlessly re-executed. The principal regression suites are `test_medium`, `test_sql`, and `test_shell`; inspect the live CI configuration for current jobs and timing. Leave `tc/pr-<N>` open for `tc-pin` to squash-merge after the engine PR merges (and if `Check TC PRs` holds a pre-2026-12-17 stale failure, push a new commit to the engine PR to re-evaluate).
- To trigger, rerun, or wait on PR `gha-ci`, follow `cubrid-ci-trigger` instead of posting `/run` ad hoc or polling with timers. It enforces testcase baseline checks, concurrency guards, `cubrid-ci-watch` registration, and event-driven waiting (`cubrid-ci-watch wait` in-session, or the host `cubrid-ci-watch.service` background poller when returning the session).
- The QA team's separate regression runs may also cover replication, isolation, and other suites. Their testcases can span the public and private testcase repositories.

## Reproducing TC failure locally

- For focused personal reproduction, use `cubrid-test-sql-run`, `cubrid-test-medium-run`, or `cubrid-test-shell-run` from `my-cubrid-skills`. These workflows explicitly select the suite's native `cubrid-testkit` runner under containment and prove verdict-bearing artifacts; CTP may supply assets but is not an implicit runner fallback.
- Keep full QA/organization regressions on the live project or CI workflow appropriate to that suite. A focused shell run does not establish whole-corpus shell equivalence.
- Use the legacy CTP runner only when the user explicitly requests a separate CTP run or comparison.

## Host work environment selection

For source-worktree initialization, direnv loading, preset/install selection, host
DB tests, or environment diagnosis, read [host work environments](docs/host-workenv.md).
It defines the explicit build/install → `cub-workenv init` boundary, ordinary
`cubrid`/`csql` execution, and the independent container workflow.

## Daemon startup from agent tools

Before starting CUBRID daemons, read
[daemon startup and captured output](docs/host-workenv.md#daemon-startup-and-captured-output).
Redirect stdin from `/dev/null` and both stdout and stderr to regular files.
Wait for the startup command with a deadline, then read the files.
Use a separate launcher session when the tool cleans up its process group.
[CBRD-27443](https://jira.cubrid.org/browse/CBRD-27443) can leave output pipes open
after the startup command exits. This also affects wrappers and subprocess capture.
Use a pipe only when the task explicitly requires reproducing this defect.
Stop helper processes only by a recorded PID checked with `ps -p <pid>`, never by
`pkill -f` patterns; see
[stop helper processes by verified PID](docs/host-workenv.md#stop-helper-processes-by-verified-pid).

## Teams integration

Before working on Microsoft Teams bots, channels, PR calendar sync, or Graph API permissions, read [/home/vimkim/gh/my-cubrid-docs/cubrid-teams/README.md](/home/vimkim/gh/my-cubrid-docs/cubrid-teams/README.md) and [access-and-permissions.md](/home/vimkim/gh/my-cubrid-docs/cubrid-teams/access-and-permissions.md) for verified CUBRID tenant permissions, repository boundaries, and Playwright/RSC architecture rules.
