# PadKeyboard profile format

Profiles are UTF-8 JSON files of at most 64 KiB. The application reads them with
the standard JSON parser. Unknown fields are rejected, including fields that
contain raw command arguments. Version 1 supports optional macros. Older
version 1 files without macros remain valid.

## Fields

| Field | Meaning |
| --- | --- |
| `format` | Required string `padkeyboard-profile` |
| `format_version` | Required integer `1` |
| `name` | Required game name, up to 30 characters, subject to the app's game name rules |
| `description` | Optional text, up to 200 characters |
| `connection` | Required `gamepad_only` or `standard`, mapped to built-in connection options |
| `buttons` | Optional object mapping gamepad names to lists of keyboard bindings |
| `left_stick`, `right_stick` | Optional objects mapping `up`, `down`, `left`, `right` to binding lists |
| `combos` | Optional list of objects with `key`, `buttons` and optional `label` |
| `macros` | Optional list of objects with `key`, `steps` and optional `label` |
| `labels` | Optional object mapping gamepad names or stick names to text of up to 24 characters |

Gamepad names are `A`, `B`, `X`, `Y`, `LB`, `RB`, `LT`, `RT`, `LS`, `RS`,
`START`, `BACK`, `DPAD_UP`, `DPAD_DOWN`, `DPAD_LEFT` and `DPAD_RIGHT`.
LS and RS press the left and right sticks, also called L3 and R3. They can
appear in buttons, combos, labels, and macro steps.
Each binding is a keyboard key name or up to three distinct key names joined
with `+`, such as `shift+k`. F11 and F12 are reserved. Examples include
`space`, `ctrl`, `shift`, `alt` and `up`. Names must be recognized by the
keyboard library on the user's system.

A combo's `buttons` contains at least two distinct gamepad names. Its
optional label is limited to 24 characters. Each binding list and the combo
list may contain up to 32 entries. JSON nesting is limited to six levels and
the document to 2048 values. Omitted mappings are empty.

## Timed macros

Each macro has a keyboard trigger `key`, an optional label of up to 24
characters, and 1–32 `steps`. Up to 16 macros are allowed. Each step contains
a `duration` in seconds from 0.01 to 5.0 inclusive and a list of distinct
gamepad `buttons`. An empty list pauses without pressing any buttons.
The trigger follows the same keyboard rules as other bindings. A macro runs
once when its trigger is pressed.

```json
{
  "macros": [
    {
      "key": "shift+m",
      "label": "Sequence",
      "steps": [
        {"duration": 0.12, "buttons": ["LS", "A"]},
        {"duration": 0.2, "buttons": []},
        {"duration": 0.12, "buttons": ["RS"]}
      ]
    }
  ]
}
```

This object shows the optional `macros` field to include in a complete profile.
The mapping page displays imported macros read-only.

See [example-profile.json](../examples/example-profile.json). Imported profiles
are always created as new custom games. A suggested name is provided when a
name already exists. The review shows duplicate bindings before saving.
Exported built-in label references are converted to their displayed text.
