# Adding a system

The engine has three layers. A new system only touches the third.

| Layer | Where | Content |
|---|---|---|
| 1. Decoding | `BaseSystem.DECODE_STEPS`, `engine.py` | equivalent spellings are brought to one form |
| 2. Reading rules | `BaseSystem` | tajwīd, long vowels, pause, article, particles; controlled by switches |
| 3. System | `systems/<name>.py` | letter table and switches |

1. Copy the closest system: `baalwi.py` for a style that follows recitation, `alalc.py` for an academic style.
2. Set `system_id` and `display_name`.
3. Fill in `CONSONANTS`, `TWO_CHAR`, `MAD`, `LONG_VOWELS`, `DIFTONG_WAW`, and `DIFTONG_YA`.
4. Choose the switches. Each one is explained at the top of `BaseSystem` in `systems/base.py`.
5. Import the class in `systems/__init__.py` and add it to `REGISTRY` and `NAMES`.
6. Add examples to `tests/examples.json`.

Override a method only when no switch is enough, and only the hooks named in the `BaseSystem` docstring. `tests/test_custom_system.py`
contains a complete system made of a table and switches.
