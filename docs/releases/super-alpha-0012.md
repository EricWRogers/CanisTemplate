# super-alpha-0012

Updates the template from Canis `a43b75d0184da2b13cb0b2255f0171b5eee0550b`
to `73c4824c4968a43e5d216b49932debfb8154fb37`, the engine revision integrated
by MatrixMechanic. This revision also contains StopTheSlimes' engine revision
`3f95871ef30b78ca4177160d910ce66544be6273`. It deliberately pins the integrated
project revision rather than newer `develop` commits requiring a different
release-tool interface.

## General updates

- MatrixMechanic's isolated desktop/web/PC-VR release builder and packaging
  contract tests, with configurable staged settings and web assets.
- Native C++ editor-export synchronization and updated Bash/PowerShell script
  templates using combined nested namespaces and `CANIS_EDITOR_EXPORT` examples.
- Shared model, picking, shadow, sprite, collider, and sky shaders aligned with
  the engine's skinning, lighting, emission, and material features; existing
  shared asset UUIDs are preserved.
- Generic distance-fog shader, whitebox materials/grid, and the RectLayout-based
  2D scene template. Game scenes, gameplay, custom game shaders, and game-specific
  asset imports are excluded.
- Capture argument validation and persistent diagnostic logs inspired by
  StopTheSlimes. The template retains deterministic, offscreen engine capture,
  detects load failures, and honors `TMPDIR`.
- Native packages explicitly stage settings even if gameplay does not relink,
  and explicitly disable tests for packaging.
- Packaging and capture regression tests registered with CTest; release-output
  directories ignored by Git.

## Compatibility and validation limits

C# and OpenXR remain optional. The release CLI defaults C# and Steam Audio on;
use `--no-csharp --no-steam-audio` for the native starter. Standalone Quest/Android
is unsupported. Native code/input/tag generation belongs to this repository even
when packaging another saved project folder. Cross-platform packaging support is
not a claim that Windows, web, managed scripting, or headset builds were exercised
for this template release.

The pinned engine's full CTest suite includes two tests with MatrixMechanic-only
fixture assumptions: `CanisTextAssetTests` requires its reference font, and
`CanisSceneTabsTests` requires `assets/brutal-city/materials/SideWalk.material`
and associated assets. These fixtures are intentionally not imported into a
blank template. The tests are retained, not disabled or reported as passing.

Validated on Linux: native editor build; 59/61 full-suite CTest checks (the two
fixture failures above); 59/59 when those two are explicitly excluded; nested
C++ script generation/export synchronization and syntax compilation; deterministic
runtime capture; and a real game-only Release package built with C# and Steam
Audio disabled, launched through its packaged launcher, and stopped with exit
code 0 after producing a framebuffer capture.
