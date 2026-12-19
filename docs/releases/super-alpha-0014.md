# super-alpha-0014

Updates the Canis engine from `4b15878` to `7e0db82` since super-alpha-0013.

- Includes a [starter MCP profile](../../canis-mcp.json) for `scenes/default` and an optional desktop editor build preset. Local desktop builds keep the executable name in sync with project settings.
- Adds [C++ and C# scripting conventions](../../CONVENTIONS.md) and limits VS Code C++ indexing to game and engine sources.
- Uses native input generation and includes the engine's expanded C# gameplay and networking APIs.

Validated on Linux with a desktop MCP build, a default-scene playtest, read-only editor discovery, component pagination and a profile rename test.
