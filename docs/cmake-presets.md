# CMake user presets

`stow/cubrid/CMakeUserPresets.json` builds every selectable preset from hidden presets, one per choice. `debug_gcc` is the default for new worktrees.

## Hidden presets

| Hidden preset | Sets |
| --- | --- |
| `base` | What `build.sh` passes to CMake: the Ninja generator, `WITH_CCI=true`, `SUPPORT_XA=true`. Also the install prefix `$env{CUBRID}`, the `build_preset_<preset>` directory, and `CMAKE_EXPORT_COMPILE_COMMANDS=ON` for clangd |
| `gcc` | `/usr/bin/gcc` and `/usr/bin/g++` (GCC 11.5) |
| `clang19` | `/usr/bin/clang-19` and `/usr/bin/clang++-19` (system Clang 19.1) |
| `clang23` | `/home/linuxbrew/.linuxbrew/opt/llvm@23/bin/clang` and `clang++` (Homebrew Clang 23.1). `opt/llvm@23` stays on major version 23 when Homebrew upgrades `llvm` |
| `clang_flags` | The four Clang warning flags that `build.sh` adds through `CFLAGS` and `CXXFLAGS`. `clang19` and `clang23` inherit it |
| `ccache` | The `ccache` compiler launchers |
| `noccache` | Empty compiler launchers |
| `nounit` | Every known `UNIT_TEST_*` option and `UNIT_TESTS` `OFF` |
| `unit` | `UNIT_TEST_OOS`, `UNIT_TEST_SPAGE`, and `UNIT_TEST_PAGE_BUFFER` `ON` |
| `vimkim` | `VIMKIM_BUILD=ON`, which defines `VIMKIM` on the `cubvec/*` branches. `develop` does not read it |

A preset lists its hidden presets in `inherits`. When two of them set the same variable, the one listed first wins. Therefore `unit` comes before a preset that inherits `nounit`, and `noccache` comes before a preset that inherits `ccache`.

## Presets

| Preset | Inherits | Use |
| --- | --- | --- |
| `debug_gcc` | `nounit`, `ccache`, `gcc`, `base` | `build.sh -C gcc -m debug`. The default |
| `debug_gcc_unit` | `unit`, `debug_gcc` | Build and run the unit tests |
| `debug_gcc_noccache` | `noccache`, `debug_gcc` | Measure compile time, or rule out ccache |
| `release_gcc` | `nounit`, `ccache`, `gcc`, `base` | `build.sh -C gcc -m release`. Benchmarks |
| `release_gcc_unit` | `unit`, `release_gcc` | Optimized unit tests |
| `release_gcc_noccache` | `noccache`, `release_gcc` | Measure compile time of a release build |
| `optdebug_gcc`, `coverage_gcc`, `profile_gcc` | `nounit`, `ccache`, `gcc`, `base` | `build.sh -C gcc -m optdebug`, `coverage`, `profile` |
| `asan_debug_gcc` | `debug_gcc` | AddressSanitizer |
| `asan_noscope_debug_gcc` | `asan_debug_gcc` | AddressSanitizer without stack use-after-scope checks |
| `asan_ubsan_debug_gcc` | `debug_gcc` | AddressSanitizer and UndefinedBehaviorSanitizer. Needs the `libubsan` package; configure fails on a host without `/usr/lib64/libubsan.so.1.0.0` |
| `debug_clang19`, `release_clang19` | `nounit`, `ccache`, `clang19`, `base` | `build.sh -C clang -m debug` or `release` with Clang 19 |
| `debug_clang23`, `release_clang23` | `nounit`, `ccache`, `clang23`, `base` | `build.sh -C clang -m debug` or `release` with Clang 23 |
| `vimkim_debug_gcc` | `vimkim`, `debug_gcc` | The `cubvec/*` branches |

Every preset except the `_unit` ones builds no unit tests, so `ctest` finds none. A `_unit` build defines `CUBRID_UNIT_TEST_ENABLED` in every target, so its engine binaries differ from a `build.sh` build.

The release presets add C++ `-Wno-error` exceptions to `CMAKE_CXX_FLAGS_RELWITHDEBINFO`: `stringop-truncation`, `maybe-uninitialized`, `format-overflow`, and `format-truncation` for GCC 11.5, and `tautological-constant-out-of-range-compare`, `pointer-bool-conversion`, `tautological-pointer-compare`, and `constant-conversion` for Clang 23.1. The release build on `develop` fails under `-Werror` without them (reproduced on `develop` 4adcd4090, commit b3fca5d). The diagnostics stay visible. `release_clang19` uses the Clang 23.1 list; nobody has checked whether Clang 19 needs a different one.

`SUPPORT_XA=true` makes CMake define `CCI_XA`. Without it, the DBLink 2PC sources (`src/query/dblink_2pc*.c`, `dblink_global_tran_catalog.c`) are not built, and `log_2pc_attach_global_tran` returns `ER_LOG_2PC_UNKNOWN_GTID` for a prepared branch whose CAS connection is still open. XA/2PC shell testcases then fail locally but pass in CI. Upstream `CMakePresets.json` does not set it yet (CBRD-28789).

## Compilers must be absolute paths

`/etc/profile.d/ccache.sh` from the `ccache` package puts `/usr/lib64/ccache` ahead of `/usr/bin` in `PATH`. A bare `gcc` therefore resolves to the ccache masquerade `/usr/lib64/ccache/gcc`:

- With the `ccache` launcher, every compile runs `ccache /usr/lib64/ccache/gcc`. ccache 4.5.1 does not see through a masquerade given as a full path, so each miss counts twice, adds a "Called for preprocessing" entry, and stores two cache entries.
- With `noccache`, the build still compiles through ccache.

The compiler presets therefore name absolute paths. `tests/cmake-presets-test.py` checks that every selectable preset has absolute compilers, takes its launcher from `ccache` or `noccache`, sets every unit-test option, and has a build preset. Run it after editing the presets:

```sh
just test-cmake-presets
```

## Keep the unit-test list current

`CMakeLists.txt` turns on unit-test support for the whole build when any cache variable named `UNIT_TESTS` or `UNIT_TEST_*` is `ON`. It then defines `CUBRID_UNIT_TEST_ENABLED` in every target and adds the `unit_tests` directory. One stale `ON` value in an existing cache is enough to instrument a release build.

`nounit` sets each known option to `OFF`, and a preset cannot match names with a wildcard. Add new `UNIT_TEST_*` options from `develop` to `nounit`. Available unit-test modules depend on the CUBRID source revision; these options do not add missing test directories. To find stale values in existing build directories, run:

```bash
grep -E '^UNIT_TEST[A-Z_]*:[A-Z]+=ON' build_preset_*/CMakeCache.txt
```

## Preset changes on 2026-12-10

| Old preset | Now | Compile difference |
| --- | --- | --- |
| `vimkim_debug_gcc` | `debug_gcc` | `-fdiagnostics-color=always` removed |
| `vimkim_debug_gcc_unit` | `debug_gcc_unit` | `-fdiagnostics-color=always` removed |
| `vimkim_release_gcc` | `release_gcc` | `-ggdb3` becomes `-g`; color removed |
| `vimkim_release_gcc_unit` | `release_gcc_unit` | Same as `vimkim_release_gcc` |
| `vimkim_asan_debug_gcc`, `vimkim_asan_noscope_debug_gcc`, `vimkim_asan_ubsan_debug_gcc` | `vimkim_` prefix removed | color removed |
| `debug_clang`, `release_clang` | `debug_clang23`, `release_clang23` | none; the same Clang 23 by a fixed path |
| `vimkim_debug_clang`, `vimkim_release_clang` | `debug_clang23`, `release_clang23` | The personal flags (`-fno-inline`, `-Werror=unused-result`, `-fdebug-macro`, PCH flags, `-latomic`) are gone, and the `build.sh` warning flags are back |
| `debug_gcc`, `release_gcc`, `optdebug_gcc`, `coverage_gcc`, `profile_gcc` | same name | none; the compiler is `/usr/bin/gcc` through the `ccache` launcher instead of the masquerade |

`vimkim_debug_gcc` now means `debug_gcc` with `VIMKIM_BUILD`. The personal presets no longer set `CMAKE_CXX_STANDARD`; with it, CMake appended `-std=gnu++17` after the `-std=c++17` from `CMakeLists.txt`, so GCC accepted GNU extensions that the `build.sh` build rejects. They no longer set color flags, because escape codes in `build.log` break `file:line:col: error` searches.

A worktree whose `.env` names a removed preset fails at its next configure. Select a current preset with `just preset <name>`.

## Reconfigure an existing build

Each prepared CUBRID worktree links `CMakeUserPresets.json` to the shared file in `my-cubrid`. A change to that file on `main` therefore affects every linked worktree when it configures again.

Select the preset and reconfigure before building. `just build` alone uses the existing configuration; `just configure-build` updates it first.

```sh
just preset release_gcc
just configure-build
```

A normal reconfigure replaces only the values the preset sets; it keeps cached values that the preset no longer sets, such as `CMAKE_CXX_STANDARD`. A changed compiler path is worse: CMake deletes the cache and configures again without the preset values, which drops the ccache launcher and the unit-test settings. Delete such a build directory and configure it again, or reset the cache once (CMake 3.24 or later):

```sh
cmake --fresh --preset debug_gcc
```

Inspect the cache and compiler commands in the CUBRID source worktree:

```sh
grep -E '^(SUPPORT_XA|CMAKE_C_COMPILER|CMAKE_C_COMPILER_LAUNCHER|UNIT_TEST[^:]*):' build_preset_release_gcc/CMakeCache.txt
grep -c 'CUBRID_UNIT_TEST_ENABLED' build_preset_release_gcc/compile_commands.json
```

`SUPPORT_XA` must be `true`, the compiler an absolute path, and every listed test option `OFF`. The second command prints `0` and exits with status 1 when no compiler command has the definition.

After configuration, run `just build` to rebuild artifacts. Run `just build-and-install` if the benchmark uses installed binaries.
