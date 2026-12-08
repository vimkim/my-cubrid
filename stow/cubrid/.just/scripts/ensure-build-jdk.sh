#!/usr/bin/env bash
set -euo pipefail

my_cubrid="${MY_CUBRID:-$HOME/my-cubrid}"
build_dir="$("$my_cubrid/bin/cubrid-worktree-env-exec" bash -c 'printf "%s" "${CUBRID_BUILD_DIR:?set PRESET_MODE / allow direnv first}"')"
java_home="$("$my_cubrid/bin/cubrid-worktree-env-exec" bash -c 'printf "%s" "${JAVA_HOME:-}"')"
jdk_dir="$build_dir/vm"
jdk_home="$jdk_dir/jdk8"
jdk_archive="$jdk_dir/jdk8.tar.gz"

cmake -E make_directory "$jdk_dir"

if [[ -n "$java_home" ]]; then
  for required_path in bin/java bin/javac include/jni.h; do
    if [[ ! -e "$java_home/$required_path" ]]; then
      printf 'JAVA_HOME is not a usable JDK (missing %s): %s\n' "$required_path" "$java_home" >&2
      exit 1
    fi
  done

  java_home="$(realpath -e -- "$java_home")"
  current_jdk=""
  if [[ -L "$jdk_home" ]]; then
    current_jdk="$(realpath -e -- "$jdk_home" 2>/dev/null || true)"
  fi

  if [[ "$current_jdk" != "$java_home" ]]; then
    if [[ -L "$jdk_home" ]]; then
      cmake -E remove "$jdk_home"
    elif [[ -d "$jdk_home" ]]; then
      cmake -E remove_directory "$jdk_home"
    fi
    cmake -E create_symlink "$java_home" "$jdk_home"
  fi

  # pl_install_jdk checks the archive before the JDK directory. Keep a
  # marker so its always-run custom target does not download needlessly.
  cmake -E touch "$jdk_archive"
  printf 'Using JAVA_HOME JDK: %s\n' "$java_home"
  exit 0
fi

if [[ -d "$jdk_home" ]]; then
  cmake -E touch "$jdk_archive"
  printf 'Using existing build JDK: %s\n' "$jdk_home"
  exit 0
fi

if [[ -L "$jdk_home" ]]; then
  cmake -E remove "$jdk_home"
fi
if [[ -e "$jdk_archive" && ! -s "$jdk_archive" ]]; then
  cmake -E remove "$jdk_archive"
fi

printf 'JAVA_HOME is not set; downloading the bundled Temurin JDK 8\n'
cmake -DJDK_DIR="$jdk_dir" -P pl_engine/cmake/install_jdk.cmake
