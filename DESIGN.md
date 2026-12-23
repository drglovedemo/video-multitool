# DESIGN.md: "Monitors"

Read this before touching a screen. Values live in one file, `core/theme.py`; this file says how they are used and why.
The look is settled: fix defects (cut-off words, contrast, long Spanish words, small windows), don't restyle.

## Brief

- **For:** people with a handful of videos and one job to do on them, often a batch that runs while they do something else.
- **First action:** drop videos on the page, or "Choose files…". Reachable without reading anything.
- **True only here:** a video in a list is shown as its own frames, and the row itself shows how far it is.
- **Real content:** 1 to about 200 files; names from `a.mp4` to 120 characters; 2 seconds to 4 hours; upright and wide.

## Direction

A wall of studio monitors: black and white, square, quiet. The pictures are the only colour.

- **Signature:** one row of separate frames per video. Finished frames are in colour, the rest grey under a half see-through veil;
  the frame being worked on has a red border, the frame where something broke an amber one.
- **Red** (`live`) means "working or playing right now" and nothing else. **Amber** (`warning`) means "needs attention", always
  with a sign or a word. No other colours, no green for "good": a check mark and the word "Done" say it.
- **Neutral greys**, because coloured surroundings change how the colours of a video look. Dark and light are equals.

**Never:** rounded corners, shadows, gradients, boxes inside boxes, a coloured bar at the side of something, tinted panels, film reels
and clapperboards, "REC" dots, emoji or letters as icons, small capitals above headings, words that only fill space.

## Type, icons, sizes

- **Spline Sans** (400, 500, 600) for words; **Spline Sans Mono** (400, 500) for figures: times, sizes, percentages in lines of data,
  codes. Both under the SIL Open Font License, in `assets/fonts/`.
- **Phosphor** icons, regular weight only (MIT), in `assets/icons/`; names in `core/icons.py`. An icon alone needs a tooltip and an
  accessible name. Prefer the word: "Clear" needs no icon.
- Sizes: body 13, data 12, ruler 11, a file's name 14, the open file and the main action 15, percentage 19, "Drop videos here" 26,
  the player's clock 34. Nothing smaller than 11.
- Page margin 20; gap between frames 6; buttons 28, in a command line 38, the main action 40; outlines 1, frames 2.

## Parts (`core/widgets.py`)

| Part | Use |
|---|---|
| `button(text)` | quiet, words only: lesser actions beside content (Add files…, Clear, Change…) |
| `button(text, role='outlined')` | an ordinary button in Settings and dialogs |
| `role='line'` | outlined, 38 px: a page's lesser actions, and "Stop" in the main action's place |
| `role='main'` | the page's one action, at the right end of its command line; one per page |
| `role='primary'` | the filled button of a dialog |
| `Segmented(options, value, big=True)` | two to five words in one outlined box: a choice worth seeing at once |
| `MenuButton` (`role='menu'`) | a longer list of choices in a command line |
| `Switch`, `Stepper`, `SettingRow`, `FoldRow` | Settings |
| `core.strip` | frame rows; every page uses it, none draws its own |

A page's controls read as a sentence in one line: *Smaller, fit under 100 MB as MP4*, then the action. What few people need folds
out behind "More options". There is no page title: the chosen name in the top bar says where you are.

## Window

- **Top bar** (42 px): pages in the menu's order, Extras, Settings, the app's name, window buttons. When the room ends, the app's
  name goes first, then the last pages move into "More". A menu that holds the open page shows that page's name as chosen.
- **Bottom bar** (34 px): what is happening, where results are saved with "Change…", Activity.
- Smallest window 960 × 600; default 1280 × 800.

## States every page shows

Empty (the whole area takes a drop), reading files, ready, working, done, failed, stopped, a very long name (shortened in the
middle, whole in the tooltip), switched-off controls that say why in a tooltip. Errors say what happened and what to do, on the row
they belong to. A finished row says what changed: *812 MB to 96.4 MB, 88% smaller*, and offers "Show file".

## Words

Short, plain, in the order of doing. Verbs on buttons. Units with a space (`96.4 MB`), times as `2:10`. English and Spanish (Mexico),
informal *tú*. Spanish runs about 30% longer: check it at 960 px.

## Motion

A page fades in and rises 6 px in 200 ms; buttons fade under the mouse; Activity slides. Progress is not animated: it is real.
Settings has a switch for all of it, and the computer's own "reduce motion" setting is followed.

## Access

Words 4.5:1, outlines and the red border 3:1, in both modes (`tests/test_look.py`). Every control is reachable with Tab and shows a
line in the text colour when it has the focus. A filled button (the main action, the open page, the chosen part of a choice) shows a
ring in the colour of its words, 2 px inside its edge, only while the keyboard is used (`tests/test_focus.py`). Tab goes as the window is
read: the pages' names, the page, Activity, the bottom bar. State is never colour alone. Frame rows have an accessible text (name, state, percentage).

## Checking

`python design/shots_qt.py --out shots` takes pictures of the real app without showing a window: `--mode light|dark`,
`--lang en|es`, `--size 960x600`, `--scale 1.5`, `--all-pages`. A page brings its own scenes in `tools/<id>/tests/scenes.py`.
`python design/contact_sheet.py shots` joins them into one sheet.
