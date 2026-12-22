# super-alpha-0015

This starter updates Canis from `7e0db82` to `f0552de`. It keeps the default scene and starter gameplay code.

## Getting started

In CanisPack, choose **New project**, select **HTTPS**, and click **Refresh**.
Choose **super-alpha-0015**, enter a name and location, then choose **Create and open**.
The first build downloads the engine and dependencies. Existing projects keep their pinned engine revision.

## What changed

- The editor remembers panel visibility and includes Fira Sans. The asset browser indexes files, queues previews and supports bulk operations.
- Shader graphs support shared graphs, collapsible previews and GPU timing where available.
- The Animator adds nested state machines, blend previews, animation retargeting and foot placement controls.
- The script editor adds completion, navigation, diagnostics, formatting and debugger integration. Debugging requires a compatible external adapter.
- Terrain and water systems add streamed detail, foliage culling, wave and hull sampling, wakes and ripples. The renderer reuses static shadow data and supports camera focus and post-processing inputs.
- The desktop MCP preset builds the editor and transport fixture together through the `CanisMcpDesktop` target.
- Apple Clang can compile the asset browser, preview cleanup destroys models safely, and projects rebuild after the editor saves an empty tag list.
