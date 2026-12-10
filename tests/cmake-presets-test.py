#!/usr/bin/env python3
"""Rules for stow/cubrid/CMakeUserPresets.json that CMake itself does not check.

1. Every configure preset that users select inherits ccache or noccache. When it
   inherits noccache, noccache must win, so it compiles without a launcher.
2. Its compilers are absolute paths. A bare gcc resolves to the /usr/lib64/ccache
   masquerade in PATH, so the ccache launcher would run ccache twice and noccache
   would still compile through ccache.
3. It sets every unit-test option, through nounit or unit, so that a value left in an
   existing cache cannot turn unit tests on.
4. Each such preset has a build preset with the same name.
5. CMakeUserPresets.json carries the vendor guideline pointer, and
   docs/cmake-presets.md lists every hidden and selectable preset in its
   `## Hidden presets` and `## Presets` tables.
"""
import json
from pathlib import Path
import re
import unittest


PRESETS = Path(__file__).resolve().parents[1] / 'stow/cubrid/CMakeUserPresets.json'
DOCS = Path(__file__).resolve().parents[1] / 'docs/cmake-presets.md'


def load():
    data = json.loads(PRESETS.read_text())
    return data, {p['name']: p for p in data['configurePresets']}


def parents(preset):
    inherits = preset.get('inherits', [])
    return [inherits] if isinstance(inherits, str) else inherits


def ancestors(name, presets):
    """Every preset that name inherits from, directly or indirectly."""
    found = set()
    for parent in parents(presets[name]):
        found |= {parent} | ancestors(parent, presets)
    return found


def cache_variables(name, presets):
    """Resolve like CMake: the preset's own value wins, then its parents in listed order."""
    resolved = {}
    for parent in reversed(parents(presets[name])):
        resolved.update(cache_variables(parent, presets))
    resolved.update(presets[name].get('cacheVariables', {}))
    return resolved


def documented_table_names(doc_text, heading):
    """Extract backticked preset names from the first column of a Markdown table under heading."""
    match = re.search(rf'^## {re.escape(heading)}\s*$\n(.*?)(?=^## |\Z)', doc_text, re.M | re.S)
    if not match:
        raise AssertionError(f'Missing "## {heading}" section in {DOCS}')

    table_lines = []
    for line in match.group(1).splitlines():
        stripped = line.strip()
        if stripped.startswith('|'):
            table_lines.append(stripped)
        elif table_lines:
            break

    if len(table_lines) < 3 or not re.fullmatch(r'\|[\s|:-]+\|', table_lines[1]):
        raise AssertionError(f'Missing or malformed Markdown table under "## {heading}" in {DOCS}')

    names = []
    for row in table_lines[2:]:
        cells = row.split('|')
        if len(cells) < 3:
            raise AssertionError(f'Malformed table row under "## {heading}": {row!r}')
        names.extend(re.findall(r'`([A-Za-z0-9_]+)`', cells[1]))
    return names


class CMakePresetsTest(unittest.TestCase):
    def setUp(self):
        self.data, self.presets = load()
        self.selectable = [n for n, p in self.presets.items() if not p.get('hidden')]

    def test_launcher_choice_is_explicit(self):
        for name in self.selectable:
            with self.subTest(preset=name):
                inherited = ancestors(name, self.presets)
                self.assertTrue({'ccache', 'noccache'} & inherited, 'inherit ccache or noccache')
                variables = cache_variables(name, self.presets)
                # noccache must win wherever it is inherited, so list it before ccache.
                expected = '' if 'noccache' in inherited else 'ccache'
                for key in ('CMAKE_C_COMPILER_LAUNCHER', 'CMAKE_CXX_COMPILER_LAUNCHER'):
                    self.assertEqual(variables.get(key), expected, key)

    def test_compilers_are_absolute(self):
        for name in self.selectable:
            variables = cache_variables(name, self.presets)
            for key in ('CMAKE_C_COMPILER', 'CMAKE_CXX_COMPILER'):
                with self.subTest(preset=name, variable=key):
                    self.assertTrue(Path(variables.get(key, '')).is_absolute(),
                                    f'{key}={variables.get(key)!r} is not an absolute path')

    def test_unit_tests_are_set(self):
        known = self.presets['nounit']['cacheVariables'].keys()
        for name in self.selectable:
            variables = cache_variables(name, self.presets)
            with self.subTest(preset=name):
                self.assertFalse(known - variables.keys(), 'inherit nounit')
                enabled = {k for k in known if variables[k] == 'ON'}
                expected = set(self.presets['unit']['cacheVariables']) if 'unit' in ancestors(name, self.presets) else set()
                self.assertEqual(enabled, expected)

    def test_build_presets_match(self):
        built = {b['name']: b['configurePreset'] for b in self.data['buildPresets']}
        self.assertEqual(built, {n: n for n in self.selectable})

    def test_vendor_guideline_pointer(self):
        guideline = self.data.get('vendor', {}).get('vimkim/my-cubrid/guidelines', {})
        self.assertIsInstance(guideline, dict)
        self.assertEqual(guideline.get('doc'), 'docs/cmake-presets.md')
        self.assertEqual(guideline.get('test'), 'just test-cmake-presets')
        self.assertTrue(isinstance(guideline.get('rule'), str) and guideline['rule'].strip())
        self.assertTrue((PRESETS.parents[2] / guideline['doc']).is_file())

    def test_docs_sync_hidden_presets(self):
        doc_names = documented_table_names(DOCS.read_text(), 'Hidden presets')
        self.assertEqual(len(doc_names), len(set(doc_names)), f'Duplicate hidden preset in {DOCS}: {doc_names}')
        hidden = {n for n, p in self.presets.items() if p.get('hidden')}
        self.assertEqual(set(doc_names), hidden)

    def test_docs_sync_selectable_presets(self):
        doc_names = documented_table_names(DOCS.read_text(), 'Presets')
        self.assertEqual(len(doc_names), len(set(doc_names)), f'Duplicate preset in {DOCS}: {doc_names}')
        self.assertEqual(set(doc_names), set(self.selectable))


if __name__ == '__main__':
    unittest.main()
