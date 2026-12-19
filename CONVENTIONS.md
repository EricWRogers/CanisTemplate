# Canis script conventions

Use the Timer examples below as a reference for native Canis scripts.
The C# section covers managed scripts.

## Naming

| Element | Convention | Example |
| --- | --- | --- |
| Class or struct | Use a noun in PascalCase | `Timer` |
| Interface | Prefix a PascalCase noun with `I_` | `I_Item`, `I_Weapon`, `I_Pickup` |
| Public field | camelCase | `countDownTime` |
| Private field, including static constants | `m_` followed by camelCase | `m_elapsedTime`, `m_stateKey` |
| Signal | PascalCase | `Timeout` |
| Function or method | PascalCase | `RegisterTimerComponent`, `Start` |
| Parameter | `_` followed by camelCase | `_time`, `_autoRestart` |
| Local variable | camelCase | `callback` |

## Spacing and indentation

```cpp
void Timer::Start(float _time, bool _autoRestart, void (*_callBack)()) {
    Signal<Entity> callback;

    if (_callBack)
        callback.Connect([_callBack](const Entity&) { _callBack(); });

    Start(_time, _autoRestart, std::move(callback));
}
```

- Indent each level with four spaces. Align the closing brace with the start
  of the method signature.
- Place the opening brace on the same line as the method signature, with one
  space before it.
- Put the opening brace for namespaces, classes, structs, and multi-statement
  control blocks on its own line. Start `else` and `else if` on a new line.
- Attach `&` and `*` to the type in declarations, as in `Canis::Entity& _entity`.
- Use a space after control keywords such as `if`. Keep function names next
  to their parentheses, as in `Start(...)`. Leave no padding inside parentheses
  and use one space after each comma.
- For a short, single-statement `if`, omit the braces and indent the statement
  one level on the next line.
- Keep short lambdas inline, with a space inside each brace.
- Use one blank line between logical steps. Here, the blank lines separate
  creating the signal, connecting the optional callback, and starting the timer.

## Script layout

- Match the header and source paths under `game/include/` and `game/src/`.
  For example, `Game/Helper/Timer.hpp` and
  `Game/Helper/Timer.cpp` share the namespace `Game::Helper`.
- Start the header with `#pragma once`. Include the matching header first in the source file.
- Set `ScriptName` to the fully qualified type name, such as `"Game::Helper::Timer"`.
- Put constructors and methods before fields. Give fields explicit defaults where
  appropriate, such as `Canis::Entity* entity = nullptr;` and `float timeScale = 1.0f;`.
- Declare registration functions after the struct in the same namespace.
  Follow the spelling of `RegisterTimerComponent` and `UnRegisterTimerComponent`.

## Editor exports

Mark editable fields, signals, and methods available as editor actions with
`CANIS_EDITOR_EXPORT` in the header. Leave internal state and native-only
callbacks unmarked.

```cpp
CANIS_EDITOR_EXPORT void Start(float _time, bool _autoRestart);
CANIS_EDITOR_EXPORT Canis::Signal<Canis::Entity> Timeout;
CANIS_EDITOR_EXPORT float countDownTime = 1.0f;
```

Choose which overloads to expose individually. The Timer example exposes the overload that
accepts a `Canis::Signal<Canis::Entity>` so scenes can save its listeners.
The raw function pointer overload is for native C++ callers only.

The native build generates registration code between `CANIS EDITOR EXPORTS BEGIN`
and `CANIS EDITOR EXPORTS END` in the source file. Change the declarations in
the header and rebuild. Keep handwritten registration code outside that block.

Signal names are also scene keys. When renaming a signal, update its callers,
saved scenes, scene importers, and tests together. Keep listener targets and
action names intact.

## Overloads

Keep shared behavior in one implementation. Each overload should apply its
extra arguments and delegate to the next overload.

```cpp
void Timer::Start(float _time, bool _autoRestart) {
    autoRestart = _autoRestart;
    Start(_time);
}

void Timer::Start(float _time) {
    countDownTime = _time;
    Start();
}
```

This keeps validation, clamping, and the reset of `timeLeft` in `Start()`.

## Documentation

Use short comments above declarations to explain behavior a caller might miss.
For example, Timer's `Start` overloads preserve existing `Timeout` listeners
unless the caller supplies a replacement callback.

For public functions and methods, use XML documentation comments when callers
need details about units, parameters, or side effects. Match parameter names
exactly and include a `<returns>` tag only when the function returns a value.

```cpp
/// <summary>
/// Resets and starts the countdown, keeping existing Timeout listeners.
/// </summary>
/// <param name="_time">Countdown duration in seconds. Negative values become zero.</param>
/// <param name="_autoRestart">If true, restart the countdown after each timeout.</param>
CANIS_EDITOR_EXPORT void Start(float _time, bool _autoRestart);
```

### Editor documentation

The proposed annotations are `[Header("...")]` for grouping related fields and
`[Tooltip("...")]` for explaining individual settings. Timer does not use these
annotations. Confirm editor support before adding them to a script.

## C# game scripts

Use PascalCase for types, methods and properties such as `CurrentHealth`.
Use camelCase for public Inspector fields and local variables such as
`cooldownRemaining` and `isDashing`. Use `m_camelCase`
for private fields and constants, and `_camelCase` for parameters.

Use PascalCase for C# events that act as signals, such as `CountChanged`
and `RoundEnded`. Pair subscriptions in `OnEnable` with unsubscriptions in
`OnDisable`.

Name a component for its role, such as `WizardCamera` or `CombatDialogue`.
Keep the type, script filename and metadata name in sync. Move the matching
`.cs.meta` file with the script and retain its UUID. Scenes use that UUID for
the component and store its fields by name. Check saved field names and UI
action strings separately when renaming members.

## Commits and branches

Use `[type][ticket][message]` for commit messages, for example
`[DOC][GAME-123][Document Timer overloads]`.

| Type | Use for |
| --- | --- |
| `[DOC]` | Documentation |
| `[FIX]` | Bug fixes |
| `[FEATURE]` | New features |
| `[BUILD]` | Build system or dependency changes |

Use lowercase branch names with hyphens between words, such as
`document-timer-overloads`.
