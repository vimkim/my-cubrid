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
"""
import json
from pathlib import Path
import unittest


PRESETS = Path(__file__).resolve().parents[1] / 'stow/cubrid/CMakeUserPresets.json'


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


if __name__ == '__main__':
    unittest.main()
