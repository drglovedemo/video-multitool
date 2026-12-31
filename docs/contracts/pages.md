# Pages (`tools/<id>/`)

**Adding a page = adding its folder.** No shared list is edited: the menu, "Send to", drops, "Open with", shortcuts, Run tests
and the shared tests' page lists are all built from `app.registry.discover()`.

```
tools/<id>/
  __init__.py
  tool.py             TOOL = ToolSpec(...)            (TOOL = None: not finished, not shown)
  contract.md         what the page offers, needs, announces and owns
  logic.py            the work, no Qt
  ui.py               the page (a QWidget); may be split: ui.py, options.py, strip.py ...
  cli.py              optional: python -m tools.<id>.cli
  texts.py            English, ends with language.register(__name__)
  texts_es_mx.py      Spanish (Mexico): the same names and {fields}
  tests/              its tests, with __init__.py
```

`core.toolkit.ToolSpec`: `id` (= folder name), `title` and `description` (from the page's texts), `order` (its standard place, which the person can change: 10, 20, 30...: leave
gaps), `widget` ('tools.<id>.ui:Page'), `section` (`VIDEO` or `EXTRAS`), `output` (its folder in the output folder), `accepts`
(kinds of files `accept_files` takes: 'video', 'audio', 'image'), `icon` (the page's
picture in the bar and the menus at the top: a name in both `assets/icons/regular` and `assets/icons/fill`), `extra` (something the page can download for
itself, offered as an optional row in the setup window: `'tools.<id>.extra:EXTRA'`, a `core.toolkit.Extra`; without the page's folder there is no row),
`explorer` (its line in Explorer's right-click menu, "Trim with Video Multitool", on the files it `accepts`; Settings gets the switch by itself) and `folders`
(that line on folders too: for a page that takes all that is in one, not just the first file).

| Order | Page | id | Order | Extras | id |
|---|---|---|---|---|---|
| 10 | Convert | `convert` | 10 | QR codes | `qr` |
| 20 | Trim | `trim` | 20 | Image converter | `images` |
| 30 | Song to video | `song_video` | 30 | Remove private info | `private_info` |
| 40 | GIFs & frames | `gifs` | 40 | Colour palette | `palette` |
| 50 | Player | `player` | 50 | Size calculator | `size_calc` |
| 60 | Library | `library` | | | |
| 70 | Adjust | `adjust` | | | |
| 80 | Join | `join` | | | |
| 90 | Subtitles | `subtitles` | | | |

**What the window calls on a page** (all optional except the constructor):

| Method | When |
|---|---|
| `__init__(self, ctx, parent=None)` | built when first shown; keep it fast, start no program here |
| `accept_files(paths) -> str \| None` | files dropped, opened with the app, chosen for this page in Explorer or sent here; returns why not, or None. Drops go to the open page; files opened with the app go to `OPENED_FILES_GO_TO` (`app/window.py`) |
| `play_files(paths)` | files opened with the app, in place of `accept_files`, while **Settings → Player → Play at once when I double-click a video** is on: the first one plays at once |
| `queue_files(paths) -> str \| None` | files that only join a queue ([window.md](window.md)): nothing that is open gives way |
| `can_close() -> bool` | before closing: False keeps the window open (the page shows why) |
| `has_unsaved() -> bool` | before quitting from the tray |
| `shutdown()` | the app closes: stop playback, threads |
| `warm_up()` | the page is open a second after the start, or files come to it at the start: load what its first use needs, on a thread. Once, or never |
| `expect_files()` | the app was started with files for this page; `play_files` or `accept_files` gets them in a moment. Do not open something else first |
| `opening_first() -> str` | how far the first of these files is: `'reading'`, `'opening'` or `''`. The window waits a moment for it before it appears |
| `hidden()` / `shown()` | another page was opened / this page was opened (stop playing, refresh) |

**What a page gets:** `ctx` (`core.toolkit.Context`): `settings`, `jobs`, `bus`, `log`, `guard(root)` (inside jobs, see [safety.md](safety.md)).

- Its own settings: `ctx.settings.section('<id>', DEFAULTS)` and `update_section('<id>', ...)`. Never another page's section.
- What every page has alike (files coming in, an empty page, the line after saving, undo): [page-parts.md](page-parts.md).
- To hand files on: `core.sendto.add_send_menu(menu, ctx.bus, '<id>', send, kind='video')` and `send_files(...)`.
- Its line in the bottom bar: `ctx.bus.status.emit('<id>', text)`; an empty text means "Ready". Shown while the page is open.
- Saving somewhere else than in the output folder: `ctx.bus.saves.emit('<id>', words)`, and `''` when that is over. While the page
  is open the bottom bar shows these words in place of the output folder.

**Look:** `DESIGN.md`. Colours and sizes only from `core.theme`; controls only from `core.widgets`; frame strips from
`core.strip`.
