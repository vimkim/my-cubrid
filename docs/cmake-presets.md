# CMake user presets

`stow/cubrid/CMakeUserPresets.json` has two groups of presets.

- Presets with plain names match what `build.sh` passes to CMake on `develop`.
- Presets whose names start with `vimkim_` add personal settings that `build.sh` does not pass.

## build.sh presets

| Preset | Matches |
| --- | --- |
| `debug_gcc` | `build.sh -C gcc -m debug` |
| `release_gcc` | `build.sh -C gcc -m release` |
| `optdebug_gcc` | `build.sh -C gcc -m optdebug` |
| `coverage_gcc` | `build.sh -C gcc -m coverage` |
| `profile_gcc` | `build.sh -C gcc -m profile` |
| `debug_clang` | `build.sh -C clang -m debug` |
| `release_clang` | `build.sh -C clang -m release` |

They set what `build.sh` sets: the build type, `WITH_CCI=true`, `SUPPORT_XA=true`, the Ninja generator, and the compiler. The GCC presets set `CC=gcc` and `CXX=g++`. The Clang presets set `CC=clang` and `CXX=clang++`, plus the four Clang warning flags that `build.sh` adds through `CFLAGS` and `CXXFLAGS`.

`SUPPORT_XA=true` makes CMake define `CCI_XA`. Without it, the DBLink 2PC sources (`src/query/dblink_2pc*.c`, `dblink_global_tran_catalog.c`) are not built, and `log_2pc_attach_global_tran` returns `ER_LOG_2PC_UNKNOWN_GTID` for a prepared branch whose CAS connection is still open. XA/2PC shell testcases then fail locally but pass in CI. Upstream `CMakePresets.json` does not set it yet (CBRD-28789).

They differ from `build.sh` only where the worktree tooling or the local compilers need it:

| Setting | build.sh | Presets | Reason |
| --- | --- | --- | --- |
| Install prefix | `<build_dir>/_install/CUBRID` | `$env{CUBRID}` | The worktree environment selects the install directory |
| Build directory | `build_<target>_<mode>` | `build_preset_<preset>` | The worktree environment derives it from the preset |
| `CMAKE_EXPORT_COMPILE_COMMANDS` | not set | `ON` | clangd needs `compile_commands.json` |
| Unit-test options | not set | listed options `OFF` | Clears values left in an existing cache. A fresh configure gets the same result |
| `release_gcc` C++ RelWithDebInfo flags | CMake default | adds `-Wno-error=stringop-truncation`, `maybe-uninitialized`, `format-overflow`, `format-truncation` | GCC 11.5 fails the `-Werror` release build on `develop` without them |
| `release_clang` C++ RelWithDebInfo flags | CMake default | adds `-Wno-error=tautological-constant-out-of-range-compare`, `pointer-bool-conversion`, `tautological-pointer-compare`, `constant-conversion` | Clang 23.1 fails the release build in the bundled CCI without them |

The warning exceptions keep the diagnostics visible; they only stop them from failing the build. They were reproduced on `develop` 4adcd4090 (see commit b3fca5d).

## vimkim presets

| Preset | Use |
| --- | --- |
| `vimkim_debug_gcc` | GCC Debug, the default for new worktrees |
| `vimkim_debug_gcc_unit` | `vimkim_debug_gcc` with the unit tests on |
| `vimkim_release_gcc` | GCC RelWithDebInfo for benchmarks (`-O2 -ggdb3 -finline-functions`) |
| `vimkim_release_gcc_unit` | `vimkim_release_gcc` with the unit tests on |
| `vimkim_asan_debug_gcc` | GCC Debug with AddressSanitizer |
| `vimkim_asan_noscope_debug_gcc` | `vimkim_asan_debug_gcc` with stack use-after-scope checks off |
| `vimkim_asan_ubsan_debug_gcc` | GCC Debug with AddressSanitizer and UndefinedBehaviorSanitizer. Needs the `libubsan` package; configure fails on a host without `/usr/lib64/libubsan.so.1.0.0` |
| `vimkim_debug_clang` | Clang Debug with personal flags and `-latomic` for branches older than 2026-10-15 |
| `vimkim_release_clang` | Clang RelWithDebInfo for benchmarks |

Each one inherits the matching build.sh preset base and the hidden `vimkim` layer:

- `ccache` compiler launchers and `CMAKE_COLOR_DIAGNOSTICS=ON`
- `VIMKIM_BUILD`, which defines `VIMKIM` on the `cubvec/*` branches. `develop` does not read it
- every unit-test option `OFF`, through `no_unit_tests`

The GCC presets name `/usr/bin/gcc` and `/usr/bin/g++`. `/etc/profile.d/ccache.sh` puts `/usr/lib64/ccache` ahead of `/usr/bin` in `PATH`, so a bare `gcc` resolves to the ccache masquerade, and the ccache launcher would then run ccache twice for every compile.

Unit tests are opt-in. The two `_unit` presets list the hidden `vimkim_unit_tests` preset first in `inherits`, so its `UNIT_TEST_OOS`, `UNIT_TEST_SPAGE`, and `UNIT_TEST_PAGE_BUFFER` `ON` values win over `no_unit_tests`. Change that one preset to change the tests both `_unit` presets build. A `_unit` build defines `CUBRID_UNIT_TEST_ENABLED` in every target, so its engine binaries differ from a `build.sh` build.

The personal presets no longer set `CMAKE_CXX_STANDARD`. With it, CMake appended `-std=gnu++17` after the `-std=c++17` that `CMakeLists.txt` adds for GCC, so local builds accepted GNU extensions that the `build.sh` build rejects.

Available unit-test modules depend on the CUBRID source revision. These options do not add missing test directories.

## Default preset

`just -f ~/my-cubrid/cubrid-justfiles/justfile -d . prepare-build` selects `vimkim_debug_gcc` for a new worktree. Use `vimkim_release_gcc` for benchmarks. Select a build.sh preset such as `debug_gcc` only to reproduce a `build.sh` build.

## Keep the unit-test list current

`CMakeLists.txt` turns on unit-test support for the whole build when any cache variable named `UNIT_TESTS` or `UNIT_TEST_*` is `ON`. It then defines `CUBRID_UNIT_TEST_ENABLED` in every target and adds the `unit_tests` directory. One stale `ON` value in an existing cache is enough to instrument a release build.

The hidden `no_unit_tests` preset sets each known option to `OFF`, and a preset cannot match names with a wildcard. Add new `UNIT_TEST_*` options from `develop` to that list. To find stale values in existing build directories, run:

```bash
grep -E '^UNIT_TEST[A-Z_]*:[A-Z]+=ON' build_preset_*/CMakeCache.txt
```

## Preset renames on 2026-12-09

The personal settings moved from the plain names to `vimkim_` names. Each `vimkim_` preset produces the same build configuration as the old preset it replaces.

| Old preset | Now |
| --- | --- |
| `debug_gcc` | `vimkim_debug_gcc`. `debug_gcc` now matches `build.sh` |
| `release_gcc` | `vimkim_release_gcc`. `release_gcc` now matches `build.sh` |
| `debug_clang` | `vimkim_debug_clang`. `debug_clang` now matches `build.sh` |
| `release_clang` | `vimkim_release_clang`. `release_clang` now matches `build.sh` |
| `debug_gcc_nounit` | `vimkim_debug_gcc` (`vimkim_debug_gcc_nounit` was removed on 2026-12-10) |
| `release_gcc_unit` | `vimkim_release_gcc_unit` |
| `release_gcc_nounit` | `vimkim_release_gcc` (same settings) |
| `asan_debug_gcc`, `asan_noscope_debug_gcc`, `asan_ubsan_debug_gcc` | `vimkim_` prefix added |
| `debug_clang_bare` | removed; `debug_clang` now has no personal settings |

A worktree whose `.env` names a removed preset fails at its next configure. Select a current preset with `just preset <name>`.

## Reconfigure an existing build

Each prepared CUBRID worktree links `CMakeUserPresets.json` to the shared file in `my-cubrid`. A change to that file on `main` therefore affects every linked worktree when it configures again.

Select the preset and reconfigure before building. `just build` alone uses the existing configuration; `just configure-build` updates it first.

```sh
just preset release_gcc
just configure-build
```

A normal reconfigure replaces only the values the preset sets. A `vimkim_` build directory configured before 2026-12-10 keeps `CMAKE_CXX_STANDARD=17` and its `-std=gnu++17`. A change of compiler path, such as the switch to `/usr/bin/gcc`, makes CMake delete the cache and configure again without the preset values, which drops the ccache launcher and the unit-test settings. Delete such a build directory and configure it again. A build directory first configured with the old personal `debug_gcc` or `release_gcc` keeps the personal values that the new preset no longer sets, such as `CMAKE_CXX_STANDARD`, the `ccache` launcher, the color flags, and the `cubvec` options. To get exactly the build.sh configuration, reset the cache once. This also removes other cached settings and requires CMake 3.24 or later.

```sh
cmake --fresh --preset debug_gcc
```

Inspect the cache and compiler commands in the CUBRID source worktree:

```sh
grep -E '^(SUPPORT_XA|UNIT_TEST[^:]*):' build_preset_release_gcc/CMakeCache.txt
grep -c 'CUBRID_UNIT_TEST_ENABLED' build_preset_release_gcc/compile_commands.json
```

`SUPPORT_XA` must be `true` and every listed test option `OFF`. The second command prints `0` and exits with status 1 when no compiler command has the definition.

After configuration, run `just build` to rebuild artifacts. Run `just build-and-install` if the benchmark uses installed binaries.
