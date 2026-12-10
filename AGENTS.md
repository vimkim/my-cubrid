## Agent skills

### Issue tracker

Issues and specs are tracked in GitHub Issues for `vimkim/my-cubrid`. See `docs/agents/issue-tracker.md`.

### Triage labels

Use the five default triage labels. See `docs/agents/triage-labels.md`.

### Domain docs

This is a single-context repository. See `docs/agents/domain.md`.

### CMake user presets

Before editing `stow/cubrid/CMakeUserPresets.json`, read `docs/cmake-presets.md` for design intent and invariants. Update `docs/cmake-presets.md` in the same commit as any preset change and run `just test-cmake-presets`.
