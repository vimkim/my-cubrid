#!/usr/bin/env python3
"""cubrid-static-check must say that `just build`, not only `just configure`, provides 3rdparty headers."""
import importlib.machinery
import importlib.util
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock


REPO = Path(__file__).resolve().parents[1]
SCRIPT = REPO / "static-analysis/static-check/cubrid-static-check"


def load_module():
    sys.dont_write_bytecode = True  # keep __pycache__ out of static-analysis/
    loader = importlib.machinery.SourceFileLoader("cubrid_static_check", str(SCRIPT))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


csc = load_module()


def make_change_repo(root: Path) -> Path:
    """A git repo whose head commit edits src/query/string_regex.cpp, which includes re2/re2.h."""
    repo = root / "wt"
    (repo / "src/query").mkdir(parents=True)
    (repo / "include").mkdir()
    (repo / "include/placeholder.h").write_text("/* exported with src */\n")
    source = repo / "src/query/string_regex.cpp"
    source.write_text('#include "re2/re2.h"\n\nint f (void)\n{\n  return 0;\n}\n')
    git = ["git", "-c", "user.name=t", "-c", "user.email=t@localhost", "-C", str(repo)]
    subprocess.run(["git", "init", "-q", str(repo)], check=True)
    subprocess.run([*git, "add", "-A"], check=True)
    subprocess.run([*git, "commit", "-qm", "base"], check=True)
    source.write_text(source.read_text() + "\nint g (void)\n{\n  return 1;\n}\n")
    subprocess.run([*git, "commit", "-qam", "head"], check=True)
    return repo


def write_compile_db(repo: Path, build: Path) -> Path:
    build.mkdir(parents=True, exist_ok=True)
    (build / "3rdparty/include").mkdir(parents=True, exist_ok=True)
    db = build / "compile_commands.json"
    db.write_text(json.dumps([{
        "directory": str(build),
        "file": str(repo / "src/query/string_regex.cpp"),
        "command": (f"/usr/bin/c++ -I{repo}/src/query -I{build}/3rdparty/include "
                    f"-I{build}/3rdparty/Source/re2 -isystem {build}/3rdparty/Source/libtbb/include "
                    f"-o x.o -c {repo}/src/query/string_regex.cpp"),
    }]))
    return db


class MissingThirdpartyTest(unittest.TestCase):
    def test_reports_only_missing_3rdparty_source_dirs(self):
        with tempfile.TemporaryDirectory() as tmp:
            build = Path(tmp) / "build_preset_debug"
            (build / "3rdparty/Source/lz4/lib").mkdir(parents=True)
            entries = [{"command": f"c++ -I{build}/3rdparty/Source/lz4/lib -I{build}/3rdparty/Source/re2 "
                                   f"-isystem {build}/3rdparty/Source/libtbb/include "
                                   f"-I{build}/3rdparty/include/expat -I/no/such/src/replication -c a.cpp"},
                       {"arguments": ["c++", f"-I{build}/3rdparty/Source/re2", "-c", "b.cpp"]}]
            self.assertEqual(csc.missing_thirdparty_dirs(entries),
                             [f"{build}/3rdparty/Source/libtbb/include", f"{build}/3rdparty/Source/re2"])

    def test_built_tree_reports_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "3rdparty/Source/re2").mkdir(parents=True)
            self.assertEqual(csc.missing_thirdparty_dirs([{"command": f"c++ -I{tmp}/3rdparty/Source/re2"}]), [])


class ClangTidyDiagnosticTest(unittest.TestCase):
    def run_fake_tidy(self, output):
        with tempfile.TemporaryDirectory() as tmp:
            tidy = Path(tmp) / "clang-tidy"
            tidy.write_text("#!/bin/sh\ncat <<'EOF'\n" + output + "\nEOF\nexit 1\n")
            tidy.chmod(0o755)
            with mock.patch.dict(os.environ, {"PATH": f"{tmp}:{os.environ['PATH']}"}):
                return csc.run_clang_tidy("/tree", tmp, "src/query/string_regex.cpp", tmp, 10)

    def test_missing_header_names_just_build(self):
        _, problem = self.run_fake_tidy(
            "/tree/src/query/string_regex.hpp:27:10: error: 're2/re2.h' file not found [clang-diagnostic-error]")
        self.assertIn("1 compile errors", problem)
        self.assertIn("re2/re2.h", problem)
        self.assertIn("just build", problem)
        self.assertIn("not only `just configure`", problem)

    def test_other_compile_errors_have_no_build_hint(self):
        _, problem = self.run_fake_tidy(
            "/tree/src/query/string_regex.cpp:3:1: error: unknown type name 'foo' [clang-diagnostic-error]")
        self.assertIn("1 compile errors", problem)
        self.assertNotIn("just build", problem)

    def test_passes_unknown_warning_option_suppression(self):
        recorded = {}
        def fake_run(cmd, **kwargs):
            recorded["cmd"] = cmd
            return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")
        with mock.patch.object(csc.subprocess, "run", side_effect=fake_run):
            findings, problem = csc.run_clang_tidy("/tree", "/db", "src/query/string_regex.cpp", "/out", 10)
        self.assertEqual((findings, problem), ([], ""))
        self.assertIn("--extra-arg-before=-Wno-unknown-warning-option", recorded["cmd"])
        self.assertIn("--extra-arg=-Wno-unknown-warning-option", recorded["cmd"])


@unittest.skipUnless(shutil.which("git") and shutil.which("lizard"), "requires git and lizard")
class EndToEndTest(unittest.TestCase):
    def run_check(self, repo, *args):
        return subprocess.run([str(SCRIPT), "--no-cpd", *args, "HEAD~1", "HEAD"], cwd=repo,
                              capture_output=True, text=True, timeout=300)

    def test_missing_compile_db_hint_requires_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_change_repo(Path(tmp))
            result = self.run_check(repo)
            self.assertEqual(result.returncode, 2, result.stderr)
            self.assertIn("no compile_commands.json", result.stderr)
            self.assertIn("`just configure` and then `just build`", result.stderr)
            self.assertIn("3rdparty headers", result.stderr)

    def test_configure_only_tree_reports_missing_3rdparty_headers(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_change_repo(Path(tmp))
            write_compile_db(repo, repo / "build_preset_debug")
            result = self.run_check(repo, "--no-clang-tidy")
            self.assertIn("3rdparty headers missing", result.stdout)
            self.assertIn("/build_preset_debug/3rdparty/Source/", result.stdout)
            self.assertIn("run `just build`, not only `just configure`", result.stdout)
            self.assertIn("3rdparty headers missing", result.stderr)

    @unittest.skipUnless(shutil.which("clang-tidy"), "requires clang-tidy")
    def test_clang_tidy_incomplete_line_names_just_build(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = make_change_repo(Path(tmp))
            write_compile_db(repo, repo / "build_preset_debug")
            result = self.run_check(repo)
            self.assertEqual(result.returncode, 3, result.stdout + result.stderr)
            tidy = [line for line in result.stdout.splitlines() if "file not found" in line]
            self.assertTrue(tidy, result.stdout)
            self.assertIn("just build", tidy[0])

    @unittest.skipUnless(shutil.which("clang-tidy"), "requires clang-tidy")
    def test_clang_tidy_accepts_release_gcc_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo = Path(tmp) / "wt"
            (repo / "src/query").mkdir(parents=True)
            (repo / "include").mkdir()
            (repo / "include/placeholder.h").write_text("/* exported with src */\n")
            source = repo / "src/query/clean.cpp"
            source.write_text("int f (int x)\n{\n  return x + 1;\n}\n")
            git = ["git", "-c", "user.name=t", "-c", "user.email=t@localhost", "-C", str(repo)]
            subprocess.run(["git", "init", "-q", str(repo)], check=True)
            subprocess.run([*git, "add", "-A"], check=True)
            subprocess.run([*git, "commit", "-qm", "base"], check=True)
            source.write_text(source.read_text() + "\nint g (int x)\n{\n  return x + 2;\n}\n")
            subprocess.run([*git, "commit", "-qam", "head"], check=True)
            build = repo / "build_preset_release_gcc"
            build.mkdir()
            (build / "compile_commands.json").write_text(json.dumps([{
                "directory": str(build),
                "file": str(source),
                "command": (f"/usr/bin/g++ -O2 -g -DNDEBUG -Wall -Werror "
                            f"-Wno-error=maybe-uninitialized -Wno-error=stringop-truncation "
                            f"-Wno-error=format-overflow -Wno-error=format-truncation "
                            f"-o clean.o -c {source}"),
            }]))
            result = self.run_check(repo, "--compile-db", str(build / "compile_commands.json"))
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
            self.assertNotIn("incomplete", result.stdout)


if __name__ == "__main__":
    unittest.main()
