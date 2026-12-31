# How Video Multitool is built

The map of the code, for anyone who changes it. Contracts between the parts: [`docs/contracts/`](docs/contracts/README.md). The look: [`DESIGN.md`](DESIGN.md). The packaged
app, setup and updates: [`docs/packaging.md`](docs/packaging.md). Speed: [`docs/speed.md`](docs/speed.md). Read those only when the work touches them. Keep this file under 300 lines and change it in
the same commit as what it describes.

## 1. What it is

A desktop app (Windows and macOS) that works on video files on this computer. Python 3.15, Qt 6 (PySide6), ffmpeg and ffprobe as
separate programs. It never downloads videos. The pages so far: Convert, Trim, Song to video, GIFs & frames, Library, Adjust,
Join, Subtitles and, in the menu Extras, QR codes, Image converter, Remove private info, Colour palette and Size calculator. Folders in `tools/` that hold only a `contract.md` are pages that are planned.

## 2. Ground rules

1. **Source files are only read.** Every file the app writes goes through `core.safety.OutputGuard`: only inside the output folder, never
   over an existing file, under its final name only once it is complete and checked. Two exceptions, both in `safety.py`: Convert's "Save next to
   the originals" puts new files beside the user's own (`publish_beside`), and saving details into an original (`replace_original`), which is
   **switched off** (`core.tags.save.TO_ORIGINALS`) until its proof has been reviewed ([`docs/contracts/tags.md`](docs/contracts/tags.md)).
2. **One folder per page.** Adding a page is adding `tools/<id>/`; no list is edited. Pages never import each other. `core/` never imports
   from `app/` or `tools/`. A page that fails to load shows its error in its own place; the rest keeps working.
3. **Work code has no Qt** (`logic.py`, `core/encode/`, `core/media.py`, `core/frames.py`...). Qt code never waits for a program or a slow
   disk: that happens in a job (`core.jobs`) or a thread.
4. **Every program is started through `core.hidden`**, also by tests and tools: no shell, no console window (`tests/test_hidden.py` fails otherwise).
   ffmpeg and ffprobe through `core.proc`: UTF-8, Cancel ends the whole process tree, and they end with the app however it ends.
5. **Colours, sizes and corners only from `core/theme.py`**, controls only from `core/widgets.py`, frame strips only from `core/strip.py`.
6. **Texts** people read stand in a `texts.py` (English) with a twin `texts_es_mx.py` (Spanish, Mexico): same names, same `{fields}`. A test
   compares them. Counts use `Plural`.
7. **Fast start:** nothing slow before the window is up, nothing unseen before the first picture ([`docs/speed.md`](docs/speed.md), 3). **No event filter on the whole app:**
   it puts every event of every widget through Python; watch the one widget or the one window (`tests/test_open_files.py` looks for others).
8. **Logs hold no file names.** Error messages say what happened and what to do, in everyday words.
9. **Every code change gets a new version** (`core/__init__.py`, `CHANGELOG.md`); `tests/test_version.py` checks it.

## 3. How a start goes

`run.pyw` → `app/handover.py` (a second start only hands its files to the running copy, with `--queue` into the Player's queue, with `--to trim` to that page; before Qt; in the packaged app even before that,
`packager/hooks/first_hand_over.py`) → `app/main.py` (language, fonts, style, window) → `app/window.py`. `core/early.py` reads the first file while Qt loads.
`app/registry.py` finds the pages in `tools/`; `app/navigator.py` builds the bar at the top from them. Only the first page is built before the window is seen:
the one the files go to, else the one of last time. After the window is up, or after the first picture when files were opened:
the other pages (those under Extras when somebody opens them) and then Settings are built one by one, the setup window comes if ffmpeg or ffprobe is missing (`app/setup/`), the look for a
new version (`app/update/`), the app's place (`app/moving/`: just arrived, cut off, or offered), a check for files left behind by a crash. A start with a video notes its steps up to the first picture in `startup-times.log` (`core/startlog.py`). If the start fails, `app/startfail.py` writes a log and says so in a small window.

## 4. How a video is made

`media.read(path)` gives a `Clip` (what ffprobe found). A page hands the clip and an `encode.Settings` to `encode.make`:

1. `plan.py` decides without starting anything: tracks, picture size, frame rate, colours (HDR is kept in HEVC or turned into normal
   colours), encoder, bit rate. "Fit under" works out the bit rate from the length and shrinks the picture when there are too few bits
   for it (`fit.py`); below what looks acceptable it refuses and says which size would work.
2. `safety.check_room` checks the free space. ffmpeg writes into a hidden workspace in the output folder (two runs for "Fit under").
3. `checks.py` reads the result back and decodes it: length, picture, sound, size limit. A damaged source is found here (`damage.py`).
4. `guard.finalize` gives it its name, with " (1)" and so on if that is taken.

`Settings.stay` decides when the picture is copied instead of made again (`presets.AS_IT_IS` always does). `encode/sound_only.py` saves only
the sound, with its own plan and check. HDR follows BT.2100 with white at 203 nits, the same in `picture.py` and `core/frames.py`. New files
never say where a video was taken (`tracks.py`).

`encode/cut.py` makes lossless cuts: starts at a key frame, copies the stored pictures, and compares every one with the source before
the file gets its name. `encode/parts.py` (`make_parts`) makes one video of several parts: the picture of each part is encoded once and the pieces are
copied together; the sound is encoded once over the whole, so the two cannot drift apart. Size and length limits of other services are in one
place: `encode/limits.py`, with `read_size` for a size somebody types.

## 5. Frames and playback

`core/frames.py` asks ffmpeg for small pictures or for the exact frame at a moment. `core/strip.py` keeps a clip's small pictures in memory
(`Frames.of(clip)`, shared by all pages, 256 MB at most) and draws the row of frames that stands for a video. Painting is what loads them,
so rows out of sight cost nothing. `core/playback/` plays with Qt and takes the exact still from ffmpeg when paused, so that stepping
and marks are right to the frame. Each page's `Player` follows the app's one volume (`player.follow`), multiplied with what the page does to the sound itself.
A bare picture stream (`.m2v`; `Clip.jumps` is false) cannot be jumped in: everything reads it from its start.

`python tests/video_types.py table.md` tries every video type the app takes with every action, on made-up clips, and writes
the table (about half an hour); `tests/test_video_types.py` is the quick part of it.

## 6. Files

**Root:** `run.pyw` start · `conftest.py` shared test helpers · `pytest.ini` · `requirements.txt`, `requirements-lock.txt` (exact versions) ·
`.python-version` · [`LICENSE`](LICENSE), [`THIRD-PARTY-NOTICES.md`](THIRD-PARTY-NOTICES.md), `licenses/` (other licence texts the download needs) ·
[`README.md`](README.md) the front page, with [`docs/guide.md`](docs/guide.md) for people who use the app and [`docs/from-source.md`](docs/from-source.md).

**`core/`: shared by everything**

| File | What it does |
|---|---|
| `identity.py` | every name the app goes by: folders, ids, addresses |
| `settings.py` | settings as JSON; `section(name, defaults)` per page. What earlier versions saved and nothing reads any more is left out (`GONE`). Written on a thread of its own; who starts another copy or closes calls `flush()` first |
| `safety.py` | `OutputGuard`: workspaces, final names (`longest_name`), free space, clean-up after a crash |
| `media.py` | finding videos, reading them (`Clip`), key frames and packets |
| `encode/` | making videos (section 4): `engine` what this ffmpeg can do, `presets`, `settings`, `limits`, `plan`, `fit`, `picture`, `codecs`, `tracks`, `make`, `cut`, `parts`, `sound_only`, `checks`, `damage`, `run`, `progress`, `problems` |
| `tags/`, `proof/`, `tidynames.py` | the details inside video files: reading, writing, saving into a copy, covers; proving that picture and sound stayed the same; what a file's name says |
| `playlist.py` | playlists (.m3u8): reading and saving them |
| `frames.py`, `strip.py` | pictures out of a video; the strip of frames |
| `playback/` | `Player`, `Picture`; `equalizer`, `limiter`, `sound`, `stretch` the Player's sound; `outputs` which sound output is used; `surface` its large pictures; `shrink` makes large pictures small before they become colours; `errands` small background jobs of which only the newest counts; `card` keeps Windows' graphics driver loaded; `ahead` makes a playing video's pictures on its own thread while it moves |
| `jobs.py`, `parallel.py` | background jobs with progress and Cancel (`heavy=True`: one video is made at a time, the next job waits in line; every page that makes a video uses it); one step for many files |
| `heic.py` | saving HEIC; on a Mac in a program of its own, because the encoder lowers the priority of the program it works in for good |
| `volume.py`, `loudness.py` | how loud the app is heard: one volume and mute for all pages (`Listening`), the speaker and line beside the play buttons (`PageVolume`), its keys; `loudness` the numbers and how it is saved (no Qt). Never used for a saved file |
| `latest.py`, `ingroups.py`, `history.py` | slow work of which only the newest answer counts; many rows put in a few at a time; undo |
| `awake.py`, `running.py`, `unfinished.py` | keeps the computer (and its screen) awake while someone needs it; which copies of the app run and the temporary folders of each (`running/` beside the settings); work a crash cut off (`unfinished/`, holds file names, gone after the answer) |
| `subtitles/` | subtitle files without Qt: finding them beside a video, reading and writing them, their letters |
| `hidden.py`, `proc.py`, `winjob.py`, `programs.py` | starting programs without a window; running and ending ffmpeg; finding it |
| `theme.py`, `style.py`, `fonts.py`, `icons.py` | the look: the tokens and the style sheet, light and dark (`theme.apply`), painting the buttons, fonts, icons |
| `motion.py` | animation: the times, the curves and the one clock, at the screen's own rate; `comes_first`, `let_pass`: background work that can wait lets a large movement pass |
| `moves.py`, `middle.py`, `fullscreen.py`, `live.py`, `wheel.py` | changes on a page (`change`, `around`, `show`, `turn`) and from page to page (`open_page`): the change is done at once, what moves is a picture of it; words in the middle of a box that gets lower; growing to the full screen and back; videos that play on the way; the mouse wheel |
| `widgets.py`, `shortlabel.py`, `stepper.py`, `flow.py`, `columns.py`, `details.py`, `timefield.py` | shared controls; `timefield`: the time of a mark, a field when it is clicked; `mark.check` gives the page's reason against a time, and a page asks `timefield.unsettled(page)` before it saves. `details.show_problem`: Details of a row that failed |
| `result.py`, `emptypage.py`, `onevideo.py`, `clipboard.py`, `page_texts.py` | what pages share ([`docs/contracts/page-parts.md`](docs/contracts/page-parts.md)): the line after saving, the empty page, the frame of Trim, GIFs and Adjust, files copied and pasted, and their words |
| `toolkit.py`, `bus.py`, `sendto.py`, `intake.py` | what a page declares and gets; news and files between pages, with the words for adding them; what was handed to a page, and one sentence about what it cannot use |
| `words.py` | sizes, times and time left, written the same everywhere |
| `language.py` | English or Spanish; `Plural`; `use_only`, `speaking`: some texts in another language, as setup does until the restart |
| `early.py`, `blocked.py` | what a start with a video reads while Qt loads; a click on a window that waits for an answer brings the question forward, without a sound |
| `objc.py` | the few calls into macOS' own classes that Qt does not offer |
| `errors.py`, `applog.py`, `startlog.py`, `system.py`, `folders.py`, `web.py` | errors (`details` is the technical part, never in the sentence), logs, Windows/macOS differences, the order of files, how downloads connect (an address that does not answer costs 4 seconds) |

**`app/`: the window around the pages**

| File | What it does |
|---|---|
| `main.py`, `window.py` | start; the main window (`middle` holds the page and Activity; a picture over both must lie on it; `strip`, a place for a quiet line; `queue_paths`: [`docs/contracts/window.md`](docs/contracts/window.md)) |
| `navigator.py`, `titlebar.py`, `activity.py` | the pages' names at the top; the window's own top bar; the bottom bar and Activity |
| `pageorder.py`, `tabdrag.py` | the person's own order of the tabs: the rules (no Qt), and a tab that is pulled ([`docs/contracts/window.md`](docs/contracts/window.md)) |
| `bars.py` | how the bar at the top is measured and painted; the open page's tab slides to the next one |
| `registry.py` | finds the pages |
| `made.py` | which files a job made, for Show file in Activity. Pages get its guard (`ctx.guard`); a new way of `OutputGuard` to put a file in place needs its method there too |
| `dropframe.py`, `folds.py`, `macmenu.py`, `checkup.py` | the line round the page while files are held over the window; the folds in Settings; the Mac's menu; "Check the app" of the downloaded app |
| `settings/` | Settings ([`docs/contracts/settings.md`](docs/contracts/settings.md)): `page.py`, `overview.py` the overview and the search, `section.py`; a folder per section with its rows and texts: `general`, `look`, `player`, `files`, `computer` (Windows or Mac), `advanced` |
| `selftest.py`, `keys_window.py`, `parts.py` | Run tests; the list of shortcuts; small parts |
| `single.py`, `handover.py`, `focus.py`, `launch.py`, `latefiles.py` | one running copy; files handed to it; what starts it; files that came while a restart was being asked about |
| `frozen/` | an open copy that does not answer: `silent` tells busy from frozen and ends it after a yes (no Qt), `ask` the question ([`docs/contracts/window.md`](docs/contracts/window.md)) |
| `taborder.py` | where Tab goes in the main window: as the window is read |
| `tray.py`, `autostart.py`, `fileassoc.py`, `shortcut.py`, `placement.py` | tray (with the Player's small window), start with Windows, "Open with", shortcut, window place |
| `moving/` | the downloaded app moves itself to Programs or Applications: `place`, `files`, `work`, `arrive`, `entries`, `note`, `meet` without Qt, `mover`, `panel`, `ask` for the window ([`docs/packaging.md`](docs/packaging.md), 5) |
| `openwith/`, `trial.py` | which types open with the app, the window beside Windows' own page, the Mac's call for it; a folder that stands in for Programs, registry and Recycle Bin when a build is tried out |
| `rightclick.py`, `startmenu.py` | Explorer's right-click menu: the queue (`--queue`) and a line for each page that takes files (`--to <id>`), from what the pages declare (`explorer`, `folders` in `ToolSpec`), on their own or in one submenu, in the order of the tabs (`order`); the Start menu's shortcut. Both take away only what the app made |
| `dialogbar.py` | the title bar of every window that opens from the app (Windows); the style puts it there, no window asks for it |
| `lostfiles.py`, `startcheck.py`, `startfail.py` | originals left out of place; the packaged app's own check; a start that failed |
| `setup/`, `update/` | the first start in four steps: language, light or dark (`look_step.py`), options (`options_step.py`), installing ffmpeg and what pages offer to download (`core.toolkit.Extra`); the app's own updates, made ready in the background ([`docs/packaging.md`](docs/packaging.md)) |

**`tools/<id>/`: the pages.** `tool.py` what the app must know, `contract.md`, `logic.py` the work, `ui.py` the page, `texts*.py`, `tests/`
(`tests/scenes.py`: its pictures).

- `convert/`: `options.py` the command line (presets, "Fit under", More options), `videos.py` one video as plain data, `listing.py` the list, `rows.py` a row: only
  those in sight are widgets, about ten, given other videos while it scrolls. `logic.py` the presets' settings, the expected size, folders and `Queue`, which
  converts one after the other and accepts more while it works; `leftover.py` notes what a queue still has to make, for the offer after a crash.
- `trim/`: `cutstrip.py` the strip with the parts, `logic.py` `Parts` (never overlapping), what is saved of them (`wanted`: files, one video, or all but the
  marks), the real start of a lossless cut, saving; `split_window.py` equal pieces.
- `song_video/`: `sound.py` listens through a song (length, loudness, cover), `pictures.py` puts a picture into the video's shape (page and video
  use the same one), `logic.py` the ffmpeg command, `maker.py` the jobs, `drawer.py`, `preview.py`, `songstrip.py`, `rows.py` what is seen;
  `steps.py`, `undoing.py` Undo and Redo of its list; `leftover.py` the offer after a crash.
- `gifs/`: `animate.py` GIF and WebP under a wanted size, `readback.py` checks them, `stills.py` and `paint.py` still pictures and the sheet,
  `partstrip.py` the strip with the part, `options.py` the choices.
- `qr/`: `content.py` what a code holds, `draw.py` makes it (segno, Pillow), `readback.py` reads it back (zxing-cpp), `logic.py` preview and saving,
  `forms.py` and `look.py` the two halves of the page. What is typed goes into no log and no settings.
- `library/`: `background.py` reads folders and files beside the window, `table.py` the list, `panel.py` and `form.py` the chosen video and its details,
  `plays.py` where a file may not play and why. `edits.py` what was typed and not saved, with Undo; `notes.py`, `recovery.py` keep it for the case of a crash.
  `saving.py`, `work.py` save through `core.tags.save`: into a copy, or into a copy the page made before while nobody else changed it; `copies.py` which copy belongs
  to which file. `names.py`, `windows.py`, `tidy.py`, `rename.py` (only files this app made), `listing.py` (CSV) work on many; `pasted.py` a cover from the clipboard.
- `adjust/`: `logic.py` choices, sizes and filters, `save.py` the one encode, `preview.py` the exact frame with the same filters, `view.py` the picture
  with the crop frame, `timeline.py`, `options.py`.
- `player/`: `session.py` is what plays, `ui.py` and `windows.py` (full screen, small window) only show it; `parts.py`, `keys.py`, `equalizer_panel.py`. The list:
  `queue_list.py`, `rows.py`, `rowbuttons.py`, `listhead.py` (how long it is), `follow.py` (stays with the playing file). `loader.py` reads the rows in sight first, then
  quietly the lengths of the others; `remember.py` the queue between two starts, `places.py` where long films were left, `incoming.py` what files are,
  `fileinfo.py`, `mediakeys.py`, `sleep.py`, `names.py`.
- `join/`: `plan.py` decides whether clips can be copied and says why, `work.py` makes the video and proves a copy, `rows.py` the list and dragging,
  `about.py` its date, title and chapters, `leftover.py` the offer after a crash. ffmpeg gets the list of chapters as one input more, after the others.
- `subtitles/` (files are read and written by `core/subtitles`): `drawn.py` the words on the picture, `fonts.py` and `fonts/` which font has which letters,
  `maker.py` the work, `edit.py` corrections; `engine.py` fetches Whisper after a yes, `extra.py` offers it in the setup window, `speech.py` and `heard.py` turn speech into lines; `table.py`
  the list of lines, `stage.py`, `transport.py`, `linebar.py` playing, `recovery.py` and `offer.py` lines that were not saved before a crash; the rest is
  the page.
- `images/`: `convert.py` one picture (Pillow, pillow-heif), `shapes.py` the shapes and which part of a picture stays, `framer.py` the picture with the frame to drag, `colours.py` a colour profile for HEIC and AVIF files that say their colours by number only, `crowd.py` how many at once, by processor and pixels. `private_info/`: `pictures.py`, `films.py`,
  `findings.py`, `plain.py` (dates and places in words), and `logic.py` with the proof that nothing private stayed. `palette/`: `colours.py`, `source.py`, `save.py`. `size_calc/`: `logic.py`, with the figures Convert uses.

**`design/`:** `smooth.py`, `smooth_scenes.py` how even the movements are; `shots_qt.py` hidden pictures of every screen, the same each time, `compare_shots.py` compares two sets of them, `scenes.py` the window's scenes, `clips.py` sample videos, `contact_sheet.py`.
`preview.py` makes the pictures of the app in README.md (`docs/screenshots/`), with footage it draws itself (`drawn.py`).
**`perf/`** (what it measured and how to use it: [`docs/speed.md`](docs/speed.md)): `cold_start.py`, `warm_open.py`, `open_timing/` (`drive.py`, and the probe it puts into the app) starts and opening a video; `in_use.py` pages, light and dark; `bench.py` 2,000 files on
the four pages with a list; `idle_cpu.py` doing nothing. `common.py` made-up files and saving, `hidden_desktop.py` an invisible desktop, `inside.py` measuring inside the real window, `memory.py`. `results-windows.json`: the numbers.
**`packager/`:** the packaged app, its release and how all tests are run ([`docs/packaging.md`](docs/packaging.md)): `run_tests.py` in parts, `share.py` on half of a PC; `build.py`, `recipe.py`, `check.py` the build and its start check; `hooks/` what the packaged program does first; `windows_build.py` the Windows app on a PC, `whisper_mac.py` whisper.cpp for the Mac app; `mac_icon.py` the Mac icon in layers (made on the rented Mac, kept in `assets/mac-icon/`); `release.py` publishes. **`.github/workflows/mac.yml`:** the only workflow: tests and the app on a rented Mac, on request. **`tests/`:** tests of `core/` and `app/`, and what all pages have in common (`tests/pages.py`: pages that may be deleted). **`assets/`:** fonts, icons (`regular`; `fill` for the open page), the app icon.

## 7. Where data is kept

- Settings, logs, the installed ffmpeg: `%APPDATA%\Video Multitool` (Windows), `~/Library/Application Support/Video Multitool` (Mac).
- Results: `Videos/Video Multitool` (Mac: `Movies`) by default, one folder per page: `Converted`, `Trimmed`, `Song videos`,
  `GIFs and frames`, `QR codes`, `Library`, `Adjusted`, `Joined`, `Subtitles`, `Images`, `Palettes`, `Playlists`, `Without private info`. Convert can save next to
  the originals instead.
- `speech` beside the settings: Whisper's programs (Windows) and models, once somebody asked for them. The app removes them again there.
- Beside the settings: `library.json` what the Library read from each file, only to have the list at once; `library-copies.json` which copy was made from which file;
  `player-list.json` the Player's queue, `player.json` where long films were left.
- `app-move.json` beside the settings while the app moves to its place.
- The environment variable `VIDEO_MULTITOOL_CONFIG` puts the settings somewhere else (tests do this).

## 8. Running, testing, pictures

```
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements-lock.txt      (Mac: .venv/bin/python)
.venv\Scripts\python run.pyw
.venv\Scripts\python packager\run_tests.py                          (all tests, in parts; or: -m pytest -q)
.venv\Scripts\python design\shots_qt.py --out pictures --lang es --mode light --size 960x600
.venv\Scripts\python design\preview.py
```

The last line makes README's pictures again (`docs/screenshots/`, about a minute; `--only trim,player` for some). **A change that alters how a
pictured page looks makes them again, looks at each one and commits them with it.** `PICTURES` in that file says what is shown;
`tests/test_preview.py` checks that README and the folder agree, `tests/test_front_page.py` that every link leads somewhere. Only drawn footage and made-up names go into them.

Tests open no window and no sound device, use small videos made with ffmpeg on the spot, never touch the real settings, and use the
internet only with `--online`. What they start ends with them. `TESTS_WITHOUT_GRAPHICS_CARD=1` leaves the graphics card alone.
A test that measures time or needs the graphics card is marked `alone`. All of them pass on a Windows PC before a merge into `main`; the Mac runs
them on request (`gh workflow run Mac`, [`docs/packaging.md`](docs/packaging.md) 8). Nothing runs on GitHub's own machines. In the app: Settings → Advanced → Run tests.

## 9. Adding a page

Read [`docs/contracts/pages.md`](docs/contracts/pages.md) and [`DESIGN.md`](DESIGN.md), then fill the folder: `__init__.py`, `tool.py`, `logic.py`, `ui.py`, both `texts` files, `tests/`
with its scenes. It appears in the menu, "Send to", "Open with" and the shared tests by itself; one that takes files also gets its switch for Explorer's menu.
