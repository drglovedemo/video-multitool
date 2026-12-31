# DESIGN.md: "Monochrome"

Read this before touching a screen. The app has one look, in light and in dark. Values live in one file, `core/theme.py`; this file says
how they are used and why. The look was picked from pictures on 26 December 2026 and is settled: fix defects (cut-off words,
contrast, long Spanish words, small windows), don't restyle.

## Brief

- **For:** people with a handful of videos and one job to do on them, often a batch that runs while they do something else.
- **First action:** drop videos on the page, or "Choose files…". Reachable without reading anything.
- **True only here:** a video in a list is shown as its own frames, and the row itself shows how far it is.
- **Real content:** 1 to about 200 files; names from `a.mp4` to 120 characters; 2 seconds to 4 hours; upright and wide.

## Direction

Black, white and grey. Every control is a soft, filled key with round corners and a thin rim. The pictures are the only colour.
References: cobalt (one tray with a white chosen part), Blender and DaVinci Resolve (tools as a row of tabs that belong to the page
under them), Zed (a thin line does the work of a box), WinUI 3 and Apple's guidelines (focus, sizes, contrast).

- **Signature 1, the strip:** one row of separate frames per video. Finished frames are in colour, the rest grey under a half
  see-through veil; the frame being worked on has a white frame (black in light), the one where something broke an amber one.
- **Signature 2, the tray:** a choice is one rim with its parts inside, the chosen part a white key (black in light).
- **What is being worked on or played** (`live`) has the colour of the words: a frame and its percentage; where a strip plays, a line with
  a round head and darker sides. **Amber** (`warning`) means "needs attention", always with a sign or a word. No other colours,
  no red, no green for "good": a check mark and the word "Done" say it.
- **Neutral greys**, because coloured surroundings change how the colours of a video look. Dark and light are equals.
- **Edges:** every key, field, box and tray has a rim (`edge`) with 3:1 against the window in both modes. The fill alone is not
  enough: in light it is nearly the colour of the window.
- **Corners:** key 9, the page's one action and a tray 11, menu 11 with items 7, list 12, drop area 16, check box 5. Pictures and
  frames keep square corners: they are the video, not a control.

**Never:** shadows, gradients, glass, a second grey for the same job, round corners on pictures, boxes inside boxes, a coloured bar at
the side of something, tinted panels, film reels and clapperboards, "REC" dots, emoji or letters as icons, small capitals above
headings, words that only fill space.

## Type, icons, sizes

- **Spline Sans** (400, 500, 600) for words; **Spline Sans Mono** (400, 500) for figures: times, sizes, percentages in lines of data,
  codes. Both under the SIL Open Font License, in `assets/fonts/`.
- **Phosphor** icons (MIT), in `assets/icons/`; names in `core/icons.py`. Regular weight, and the filled one for the open page only
  (`assets/icons/fill/`). Ten were drawn for this app on Phosphor's grid (256, lines 16, round ends). An icon alone needs a tooltip
  and an accessible name. Prefer the word: "Clear" needs no icon.
- **The logo:** four frames on a black square with round corners (28 of 128): two white, one only an outline, one grey (`#f2f2f2`,
  `#8c8c8c` on `#000000`). Black, white and grey only, and the same picture in light and dark. `core/theme.py` draws every
  size on whole pixels; small ones get a wider gap and larger frames.
- **The Mac app's icon** is the same four frames in layers (`packager/mac_icon.py`): the ground, the frame still to come, the two that are
  done, and in front the one being worked on. macOS adds glass, edge light and shadow. Dark frames on light grey as standard, white ones on
  black in dark; clear and tinted follow from the brightness.
- Sizes: body 13, data 12, ruler 11, a file's name 14, the open file and the main action 15, percentage 19, "Drop videos here" 26,
  the player's clock 34. Nothing smaller than 11.
- Page margin 20; gap between frames 6; buttons 28, in a command line 38, the main action 40; outlines 1, frames 2, the keyboard's line 2.

## Parts (`core/widgets.py`)

| Part | Use |
|---|---|
| `button(text)` | quiet, words only: lesser actions beside content (Add files…, Clear, Change…) |
| `button(text, role='outlined')` | an ordinary button in Settings and dialogs |
| `role='line'` | outlined, 38 px: a page's lesser actions, and "Stop" in the main action's place |
| `role='main'` | the filled key: the page's one action, at the right end of its command line; one per page |
| `role='primary'` | the filled button of a dialog |
| `Segmented(options, value, big=True)` | two to five words in one tray: a choice worth seeing at once |
| `MenuButton` (`role='menu'`) | a longer list of choices in a command line |
| `Switch`, `Stepper`, `SettingRow`, `FoldRow` | Settings |
| `core.strip` | frame rows; every page uses it, none draws its own |
| `core.volume.PageVolume` | the speaker and the line under or beside the play buttons: how loud it is heard, never what is saved |

A page's controls read as a sentence in one line: *Smaller, fit under 100 MB as MP4*, then the action. What few people need folds
out behind "More options". There is no page title: the chosen name in the top bar says where you are.

## Window

- **Top bar** (48 px, `app/bars.py`): the pages are tabs with their pictures, in the order the person gives them (a tab is pulled, or moved from
  its right-click menu); at the right end, always there, Extras, Settings (only its picture) and the window buttons. The open tab has the window's own ground and is open towards its page; one line runs
  along the bar and over that tab. When the room ends, the pictures go first, then the last pages move into "More". A menu that
  holds the open page shows that page's name and picture as chosen; the lines of both menus have their page's picture too.
- **Bottom bar** (34 px): what is happening (with a thin line that fills while something is made), where results are saved with
  "Change…", Activity.
- **Files held over the window:** a 2 px line in the text colour round the open page, and at the bottom "Let go to open in Trim". If no
  page takes them, only the words, as a problem.
- **Settings:** an overview with a row per section (picture, name, how things stand), one section at a time, and a search that shows the settings
  themselves. A setting is its title and its control; a note only for what a title cannot say (`docs/contracts/settings.md`).
- **Setup:** one window size for its four steps (language, light or dark, options, downloads), "Step 1 of 4" beside the buttons.
- **Windows that open from the app** (Windows): the app's own bar, with the title at the left margin and the close key; none where the contents begin with the
  same words. On a Mac the system's own.
- **The line about a ready update** (40 px) stands above the bottom bar, one sentence and two keys. It never takes the keyboard and covers nothing.
- Smallest window 960 × 600; default 1280 × 800.

## States every page shows

Empty (the whole area takes a drop), reading files, ready, working, done, failed, stopped, a very long name (shortened in the
middle, whole in the tooltip), switched-off controls that say why in a tooltip. Errors say what happened and what to do, on the row
they belong to. An empty list says in one sentence what will stand there. A finished row says what changed: *812 MB to 96.4 MB, 88%
smaller*, and offers "Show file", in Activity too.

## Words

Short, plain, in the order of doing. Verbs on buttons. Units with a space (`96.4 MB`), times as `2:10`. English and Spanish (Mexico),
informal *tú*. Spanish runs about 30% longer: check it at 960 px.

## Motion

Things move only where something would otherwise jump: it appears, goes, changes its place or its size. One system for all of it: `core/motion.py` holds the times, the curves and the clock.

| What | Time | How |
|---|---|---|
| A button's colours under the mouse | 100 ms | its two looks are mixed |
| A menu or drop-down list | 120 ms | fades in at its place beside the button, never over it |
| One notch of the mouse wheel | 130 ms | the page goes as far as it would have jumped; notches add up |
| Other words in the bottom bar, the line round the page | 120 ms | the words go over into the new ones; news of the same job are there at once |
| Small things: a message, a picture that arrives, a row that changes | 150 ms | fades, or glides to its new place |
| A tab that is pulled | 150 ms | the tab is where the hand is, the others glide out of its way; the line round the open tab comes along; nobody's letters are seen through it |
| Another step of setup, Jobs and Log | 160 ms | as another page |
| Another page | 160 ms | the page that is seen goes over straight into the new one, never through an empty ground (in the dark that is a black flash); the mark under its name slides there at the same time, and fades over the empty gap to Extras and Settings |
| A panel, a list, rows that come and go | 200 ms | the parts glide, new ones fade in, what goes is gone after 60 % of the time |
| Light and dark | 200 ms | the whole window goes over into its new colours |
| To the full screen and back, window or video | 230 ms | grows from its place and returns there; whoever clicks, types or scrolls has the window at once |
| Activity | 250 ms | slides over the page; the page's parts go along (words in the middle of a box too), a video gets its new size on the way |

- Fast at the start, soft at the end. No bounce, no glow, nothing that loops, nothing at start-up.
- Nobody waits for a movement: the change is done at once, and what moves is a picture of it that lets clicks and keys through. Whoever
  presses again half-way sees it turn round from there.
- What the hand moves is where the hand is. The box that is being typed in is never covered.
- A video that plays goes on playing on the way.
- The same for one video after another: the last picture stays until the next video has its first one (at most 400 ms) and goes over into it.
- Progress is not animated: it is real.
- As many steps a second as the screen shows pictures (30 to 240). Even steps are worth more than many.
- A slow computer takes larger steps: no movement takes longer than twice its time. A page opened while Activity slides comes along in
  the same movement.
- At rest a page looks exactly as it does without motion, and no clock runs.
- Settings has a switch for all of it, and the computer's own "reduce motion" setting is followed. Then every change is there at once.

A new page uses `moves.change`, `moves.around`, `moves.show` or `moves.turn` (`core/moves.py`) and one of the times above, no time or curve
of its own.

## Access

Words 4.5:1, rims and frames 3:1, in both modes (`tests/test_look.py`). Every control is reachable with Tab and shows a 2 px line in the
text colour in the place of its rim when it has the focus (1 px round a button of words alone, which has no room beside its letters);
it never changes its size or place for that. A filled button (the main action, the chosen part of a choice) shows a
ring in the colour of its words inside its edge, only while the keyboard is used (`tests/test_focus.py`). Tab goes as the window is
read: the pages' names, the page, Activity, the bottom bar. State is never colour alone. Frame rows have an accessible text (name, state, percentage).

## Checking

`python design/shots_qt.py --out shots` takes pictures of the real app without showing a window: `--mode light|dark`,
`--lang en|es`, `--size 960x600`, `--scale 1.5`, `--all-pages`. A page brings its own scenes in `tools/<id>/tests/scenes.py`.
`python design/contact_sheet.py shots` joins them into one sheet. The scene `controls` shows every kind of control in every state.

**A change that must not change the look:** take all pictures before and after it and compare them by program
(`python design/compare_shots.py before after`). Two runs of the same code give the same pictures, so any difference comes from the change.

## Building with it

- A page takes colours from `theme.PALETTE`, draws boxes with `theme.box` and `theme.fill`, and gets the rest from the parts in
  `core/widgets.py`. `tests/test_look.py` fails when a page holds a colour of its own.
- A new part needs a rule in the style sheet (`theme.build_qss`) only when it has a box of its own. A widget that paints itself or keeps
  a coloured picture needs `retheme()` (or `theme.bind`), else it keeps the colours of light in the dark. No control gets a font by hand.
