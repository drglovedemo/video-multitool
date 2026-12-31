# Settings (`app/settings/`)

One page, six sections. Each section is a folder that one person can work in without touching the others.

```
app/settings/
  page.py              SettingsPage: puts the sections in the overview, holds what they share
  overview.py          what is seen: the sections' rows, one open section, or what the search found
  section.py           Section: what every section has in common
  texts.py             the sections' names, the search (twin: texts_es_mx.py)
  general/ look/ player/ files/ computer/ advanced/
    section.py         its rows
    texts.py           its texts, its WORDS and NOW texts (twin: texts_es_mx.py)
```

## A section

`class Mine(Section)` with `key`, `icon` (`core.icons`) and three methods. `page.py` lists the classes in `SECTIONS`, in the order they are shown.

| | |
|---|---|
| `name()` | its title, from `app/settings/texts.py` |
| `build()` | makes the rows: `group = self.group()`, then the calls below |
| `now()` | `(how things stand, role)` for its row in the overview: 'dim'; 'warning' or 'error' when something needs attention. `joined(parts)` puts " · " between them. Asked often: it reads what is known, no disk, no program |
| `texts` | the text modules its titles and words are from: the search looks in both languages |
| `shown()` | optional: the page was opened. What may have changed outside the app is looked at again. What would hold the page up goes through `self.page.when_come_in(call)` |

- `self.saved_switch(group, title, key, note, words, here, usual)`: a switch for a setting of its own. `self.switch(..., on, chosen, ...)`: any other switch.
  `self.add(group, row, words, here)`: any other row (`SettingRow`, `app.folds.Fold`).
- **`words` is not optional:** what else people may type to find the row, in both languages, in `texts.py` as `..._WORDS`. They are never shown.
  `tests/test_settings_overview.py` fails for a row without them, and for one that is not found by each of them.
- `here=False`: this computer has no use for the row (Start with Windows on a Mac). It is then never shown and never found.
- **A text box** goes into `self.typed[box] = lambda: <what is saved>`: Esc then takes back what was typed and is not in use yet, instead of saving it on the
  way out.
- `self.changed.emit()` when something in `now()` changed that is no setting; a changed setting is noticed by itself.
- A section never asks another one. What several need is in `page.py`.
- **Few words:** the title says what a setting does. A note stands under it only for what a title cannot say, and for what happens to somebody's own files.
  One short line.

A new row: add it in the section's `build`, its texts in both files, its title to the list in `tests/test_settings_page.py`, and the number of rows in
`tests/test_settings_overview.py`.

## The page, for the window and setup

- `installs` (`app.setup.runner.Installs`), `updates` (`app.update.runner.Updates`): made with the page, shared by the setup window and the sections.
- `mover` (`app.moving.mover.Mover`): the app's own place; made with the page, shared by setup, the row in Windows/Mac and the window's line.
- `open_setup(language_step=True)` → the setup window, made once (`setup_window`). `goes_on`: after a move.
- `home()`: the overview. `show_updates()`: General, at the updates. `show_programs()`: Advanced, with the programs folded out (from a job that
  failed because one is missing). `pick_output()`: the folder window.
- Signals: `restart_wanted` (a new language), `shortcuts_wanted` (the list of keys).
- The sections themselves: `page.general`, `.look`, `.player`, `.files`, `.computer`, `.advanced` (used by tests and `design/scenes.py`).
- `overview.open(key)`, `overview.go_to(widget)`: opens the section a control is in.

## The settings themselves

`core/settings.py`, one JSON file. A key that sections and other code both use is a constant there. `PLAYER`/`MEDIA_KEYS` and
`PLAYER`/`ROW_HEIGHT` are the only values in a page's own section that Settings changes too: both write them with `update_section`, and both follow `on_change`.
`REOPEN_LIST` has one place: Settings, setup's options and the Player use that key. The list itself is `PLAYER_LIST`, a file beside the settings that the Player writes
(`tools/player/remember.py`) and the tray looks into. A switch that setup changes too follows in `setting_changed`; what lies outside the app is read again in `shown`.
