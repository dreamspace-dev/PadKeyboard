# PadKeyboard profile format

Profiles are UTF-8 JSON files of at most 64 KiB. The application reads them with
the standard JSON parser. Unknown fields are rejected, including fields that
contain raw command arguments. Version 1 does not support macros.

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
| `labels` | Optional object mapping gamepad names or stick names to text of up to 24 characters |

Gamepad names are `A`, `B`, `X`, `Y`, `LB`, `RB`, `LT`, `RT`,
`START`, `BACK`, `DPAD_UP`, `DPAD_DOWN`, `DPAD_LEFT` and `DPAD_RIGHT`.
Each binding is a keyboard key name or up to three distinct key names joined
with `+`, such as `shift+k`. F11 and F12 are reserved. Examples include
`space`, `ctrl`, `shift`, `alt` and `up`. Names must be recognized by the
keyboard library on the user's system.

A combo's `buttons` contains at least two distinct gamepad names. Its
optional label is limited to 24 characters. Each binding list and the combo
list may contain up to 32 entries. JSON nesting is limited to six levels and
the document to 512 values. Omitted mappings are empty.

See [example-profile.json](../examples/example-profile.json). Imported profiles
are always created as new custom games. A suggested name is provided when a
name already exists. The review shows duplicate bindings before saving.
Exported built-in label references are converted to their displayed text.
