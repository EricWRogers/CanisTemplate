# super-alpha-0013

Updates Canis from `73c4824` to `4b15878` on `develop`.

- Adds the CMake release entry point used by the current editor, including desktop release rebuilding and versioned Steam archives.
- Adds a VS Code solution that links C# scripts directly to the Canis.Core source.
- Updates the shared model shader to use the engine's point-light limit and adds game and asset version settings.
- Brings in the engine's 2D Scene zoom, terrain painting, and updated C# API and Inspector.

Validated on Linux with 13 focused tests, a C# script running in the starter scene, and a desktop release built, rebuilt, and launched from the packaged folder. Steam archive and container dispatch were tested with fixtures.
