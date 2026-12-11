# CanisTemplate

Starter repository for a new Canis game.

The latest tagged template release is **super-alpha-0013**.
This checkout uses Canis revision `34722a6`.
See the [release notes](docs/releases/super-alpha-0013.md).

This template includes the full build shape expected by Canis:

- `canis/` as the engine submodule
- `external/` as dependency submodules
- `game/` for gameplay code
- `project/` for runtime assets and editor-facing project files
- `project_settings/` as the source project settings copied into `project/` by the build
- `cmake/`, `scripts/`, `.gitmodules`, and root `CMakeLists.txt`

## Build

```bash
git submodule update --init --recursive
cmake --preset debug
cmake --build --preset debug -j24
```

Project identity lives in `project_settings/project.canis`:

```yaml
gameName: Canis Game
gameVersion: 0.0.0
assetVersion: 0.0.0
executableName: c-engine
```

`gameName` is the human-facing window title. `executableName` must not contain
spaces and is read by root CMake to name the executable target and output file.
CMake reconfigures on the next build after changing `executableName`. The release manifest records
`gameVersion` and `assetVersion`, and Steam release archives use `gameVersion`.

## Run

```bash
./project/c-engine
```

The editor's **Launch** button starts a separate game-only process. An empty
`launchExecutablePath` is recommended because Canis then launches the currently
running product executable from the correct runtime directory.

## Runtime validation

Canis supports deterministic, offscreen scene capture. After building:

```bash
./scripts/capture-runtime-scene.sh \
  assets/scenes/default.scene validation/default.png 1280 720 1
```

## Native package

```bash
JOBS=24 ./scripts/package-native.sh
```

The relocatable package is written to `build-native-release/package`.
Settings are copied explicitly even when gameplay code does not relink.

## Release build dialog and CLI

The editor's **Release** dialog uses `scripts/build-release.cmake` and requires
CMake 3.25 or later. To package the native C++ starter from the command line:

```bash
cmake -DPLATFORM=desktop -DSCENE=assets/scenes/default.scene \
  -DOUTPUT=Builds/Desktop -DCSHARP=OFF -DSTEAM_AUDIO=OFF \
  -DJOBS=8 -P scripts/build-release.cmake
```

Use an empty folder or a folder containing an existing Canis release. A
successful rebuild replaces the previous release contents. The tool also
supports `web`, PC-connected `desktop-vr`, and `steam`. Web requires Emscripten,
and managed web also requires the .NET wasm-tools workload. Desktop VR requires
OpenXR. Steam releases produce a versioned ZIP and use Valve's Sniper SDK
container on Linux. Intel macOS 10.15 desktop releases require C# and OpenXR
disabled.

CMake accepts `CANIS_PROJECT_CONFIG`, `CANIS_BUILD_ASSETS_DIRECTORY`, and
`CANIS_BUILD_SETTINGS_DIRECTORY` overrides for isolated release staging.
Use `-DPROJECT=/path/to/project` to package that project's assets and settings
with the native code, tags, and input schema from this source checkout.

## Web build

```bash
CANIS_SKIP_EMSDK_BOOTSTRAP=1 JOBS=24 ./scripts/build-web.sh web-release
```

The template includes a generic Emscripten shell and IDBFS persistence setup in
`project/web/`. Customize the HTML title and loading presentation for the game.

## Prefabs

Prefab instances retain a source link in the editor. **Rebuild All Prefabs In
Scene** now refreshes outer prefabs before recursively rebuilding nested prefab
instances, so nested UI and model prefabs are not overwritten by a stale parent
expansion.

## C# scripts in VS Code

Install the .NET 10 SDK and the Microsoft C# extension, then open this repository
folder in VS Code. The workspace loads [CanisTemplate.slnx](CanisTemplate.slnx).
C# files added under `project/assets/` can navigate directly to the Canis.Core
source. To run them in Canis, configure with `-DCANIS_ENABLE_CSHARP=ON` and
rebuild. Enable C# in the Release dialog or pass `-DCSHARP=ON` when packaging a
project with C# scripts.

## Create A Script

```bash
./scripts/create-game-script.sh Gameplay/MyScript
```

The default project opens `project/assets/scenes/default.scene`, which contains a camera, light, and cube models using the generic default assets.

Mark editable C++ fields and Signal actions with `CANIS_EDITOR_EXPORT` in the
script header. Native builds run `CanisScriptExports` to synchronize registration
code in matching `.cpp` files, including changes made outside the editor. These
are intentional edits to authored sources; review them before committing. Build
natively once after export changes before a web-only cross-build. Newly generated
scripts use combined `namespace A::B` syntax supported by the synchronizer.

## Input actions and entity values

The Input Actions editor edits `project_settings/input.canis`. Rebuild after changing action names or IDs to regenerate `InputActions.generated.hpp`. Gameplay starts enabled; enable the UI map when opening menus. Default glyph sheets cover English keyboards, Xbox, PlayStation, Switch, and Steam controllers.

The build compiles the input generator from `game/tools/input_codegen/` with a C++20 compiler and the vendored yaml-cpp library. Use decimal integers for input IDs. Cross-builds require a host C++20 compiler. If CMake does not detect the cross-build, set `CANIS_INPUT_CODEGEN_HOST_BUILD=ON`. Set `CANIS_INPUT_CODEGEN_HOST_CXX` to select the host compiler.

```cpp
#include <InputActions.generated.hpp>
#include <Canis/InputManager.hpp>

auto& input = scene.GetInputManager();
auto jump = input.Action(InputAction::Jump);
// Select a controller with input.Action(InputAction::Jump, controllerIndex).
```

Steam Input is optional and disabled by default. Native builds can enable it with `-DCANIS_ENABLE_STEAM_INPUT=ON -DCANIS_STEAMWORKS_SDK=/path/to/sdk`. Generated Steam manifests are placed under the build directory's `game/generated/steam`; published controller configurations remain project-specific.

Project tags generate `Tags.generated.hpp` with stable numeric IDs. Add uppercase-leading tag names in Project Settings, then rebuild. Include `Canis/Components.hpp` when using built-in components. Store entity references as `Canis::Entity` values and check validity before access; their owning scene must still exist. Multiple different scripts live in an optional `ScriptComponent`, managed through Entity's script methods. See [entity API](docs/entities.md).

Tests are disabled by default to keep normal builds focused on the game and engine. The packaging and tag generation tests require Python 3.
To build and run the engine and generator checks explicitly:

```bash
cmake --preset debug -DBUILD_TESTING=ON
cmake --build --preset debug -j24
ctest --test-dir build-debug --output-on-failure
```

To disable tests again, run `cmake --preset debug -DBUILD_TESTING=OFF`.
Existing build directories retain their cached setting; for a build configured
without presets, use `cmake -S . -B build -DBUILD_TESTING=OFF`.

Native GCC/Clang builds can enable AddressSanitizer and UndefinedBehaviorSanitizer with `-DCANIS_ENABLE_SANITIZERS=ON`.
