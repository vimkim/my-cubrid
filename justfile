# Show the personal tooling recipes.
[private]
default:
    @just --list

# Install the daily CUBRID and dev2 updaters (one uv tool), cubrid-static-check, and cubrid-dev2-members, then link bin/ commands.
sync:
    ./utils/sync.sh

# Link the primary checkout's bin/ executables into ~/.local/bin for non-login agent shells.
link-bin:
    ./utils/link-bin.sh

# Refresh the installed updaters, then run the CUBRID and dev2 parts of general daily upkeep.
daily-update: sync
    ./utils/daily-update.sh

# Verify that ~/.local/bin links every executable in the primary checkout's bin/.
check:
    ./utils/link-bin.sh --check

# Check the CUBRID CMake user presets for absolute compilers, an explicit ccache choice, unit-test settings, and doc sync.
test-cmake-presets:
    python3 -B tests/cmake-presets-test.py

# Run the daily-update-cubrid tests against the current source.
test-daily-update-cubrid:
    python3 -B -m unittest discover -s tools/daily-update-cubrid/tests -v
