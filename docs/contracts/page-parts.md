# Parts all pages share

Use these in place of an own copy. Their words stand in `core/page_texts.py` (English and Spanish), so a page needs no texts for them.

## Files that come in (`core/intake.py`, `core/folders.py`; no Qt)

```python
taken = intake.take(paths, ('video',))      # in a job: folders are gone through
taken.files                                 # each once, resolved; a folder in the order people count in (Episode 2 before 10)
taken.left('subtitles')                     # files left out that are of this kind, if the page has a use for them after all
taken.said(added, already)                  # the line for the bottom bar; taken.note(): only what was left out and why
raise MediaError(taken.nothing())           # when taken.files is empty
```

- `kind_of(path)`: 'video', 'audio', 'image', 'subtitles', 'playlist', 'other' (a text, a program), or None (nobody knows the ending: it is
  tried). `core.media.kind_of` still knows only the first three.
- A file by itself is tried unless its ending says plainly that it is something else. Tried all the same: sound on a page of videos (an
  `.ogg` can hold a video), a video on a page of sound, a GIF on a page of videos.
- `media.collect(paths, kinds)` is the short form: `(files, words for what was not used)`.
- Order: `Bus.send` puts files that were dropped, pasted or opened together in the order of their names (a drop begins with the file the mouse
  held). "Send to" keeps the order of the list it comes from (`arranged=True`). After a file dialog the page does it: `folders.in_order(chosen)`.
- Late files of one selection (Windows starts the app once per file): `bus.rest` is True while they are handed over. The page puts them among
  those they came with: `folders.put_among(listed, group, late, path_of=...)`.

## Many rows (`core/ingroups.py`)

`InGroups(self, put, done)`: `add(items)` puts the first ones in at once, the others in small groups, so the window never stands still.
`left`: what still waits; `drop(which)`; `finish()`: all the rest now; `stop()`: in `shutdown`. After a file was read, change its row only and
bring the rest of the page up to date for several together (a single-shot timer, as in Join). `set_role` and `chevron_icon` cost nothing when
nothing changed.

## After saving (`core/result.py`)

```python
self.result = ResultRow(ctx.bus, 'trim')                    # the page's own id: it is not offered
self.result.say(words, [path, ...])                         # check mark, words, Show file, Play, Copy, Send to
self.result.say(problem, sign='warning')                    # amber, no buttons
self.result.say('Mark a part first.', role='dim'); self.result.say()        # quiet words; nothing
self.result.say(words, paths, newest=path, means='all')     # under a list: "Send all to… (3)"; Open folder shows the newest. 'chosen': the selected rows'
add_result_actions(menu, bus, 'convert', paths, parent)     # the same in the right-click menu of a finished row, or of several (newest=path)
```

`ResultRow(..., room=theme.KEY)` keeps that height while it says nothing, so a list above it does not move. `text()` is what it says, whole;
a name that is longer than the line is shortened in the middle. `say(..., tip=words)`: a tooltip.

With several files "Show file" becomes "Open folder" and all of them are played, copied and sent. Play is there only for what the Player
takes, and only when there is a Player. The buttons go under the words where the room ends (a column
from about 190 px); there "Show file" is only "Show" when that saves a line. In a list's rows a plain
"Show file" stays, with the rest in the right-click menu. `row.words`, `row.show_button`, `row.buttons` are its parts.

## Copy and paste (`core/clipboard.py`)

`copy_files(paths)`, `files()` (what is on the clipboard), `paste_key(window, take, say)`: Ctrl+V for the whole window, as if the files
had been dropped. The window calls it once; pages do nothing. A box one writes in keeps its own Ctrl+V.

## An empty page (`core/emptypage.py`)

```python
self.empty = EmptyPage(texts.DROP_HERE, texts.DESCRIPTION, [(texts.CHOOSE_FILE, self.choose_file)], under_keys=False)
self.empty.say(texts.OPENING); self.empty.say(); self.empty.problem(words)
```

Large words, the buttons beside them, below them one plain sentence on what the page is for (`more`: a second one). `under_keys=True` when a command
line stands above. `EmptyArea` is the area without the margins. A table keeps `EmptyHint(view, words, does)` in its middle.

## A page of one video (`core/onevideo.py`)

`class TrimPage(OneVideoPage)` with `texts = texts`: the empty page, choosing, opening in the background, "Opening…", why it did not work, one
at a time. The page adds `show_clip(clip)`, `keeps()` (words when the open video has to stay) and its work: `self.lay_out(self._work())`. The
page's long work is `self.job`; `working()` says whether it runs. Trim, GIFs and Adjust are made this way.

## Small ones

- `core/latest.py`, `Latest(work, done, parent)`: slow work asked again and again while a person drags or types; only the newest answer
  counts, the one before is stopped (`work(what, cancel)`). It is no job and does not show in Activity.
- `core.widgets.Pick(names, name, value)`: one of several from a menu; `picked`, `value`, `set_value`.

## The time of a mark (`core/timefield.py`)

```python
self.begins = TimeMark(texts.BEGINS, parent)                # shows 0:07.25; a click (or Tab, Space) makes it a field that takes 12:30
self.begins.typed.connect(self._begins_typed)               # seconds; Enter or a click elsewhere takes it, Esc leaves it as it was
self.begins.set_seconds(part.start, most=clip.seconds)      # after every change of the mark; a later time than `most` is refused with the reason
```

A button without a frame, `timefield.LINE` px high and as wide as its figures: put it in a layout or `move` it on a strip that paints itself. The
field lies over it in the same parent, so that needs about 100 px of width. While it is open the page's plain keys (Space, I, arrows, Esc) wait.
The page decides what the typed time does (stops at a neighbour, goes to the nearest picture) and shows it again with `set_seconds`.
`set_name`, `setEnabled(False)` while something is made, `close_field()` when something else is opened (hiding it does that too).
`timefield.read('1:02:03.5')` gives seconds or None.

## How loud it is heard (`core/volume.py`)

One volume and one mute for the whole app. Every page that plays something has the control beside its play buttons:

```python
self.volume = PageVolume(self.ctx, self.player)             # the speaker and the line; all of the page's players go in, Adjust has two
self.volume.add_keys(self, up_down=False)                   # M; with True also Up and Down, where these mean nothing else on the page
self.volume.set_possible(bool(clip.audio))                  # False: dimmed, "There is no sound to hear."; its keys rest too
self.volume.be_small(low, self)                             # only the speaker; the line opens above it (Trim in a low window)
```

- It changes only what is heard. Nothing that saves a file may read it, and what a page does to the sound itself stays in `player.set_volume`.
- `volume.of(ctx)` is the `Listening` they all share: `volume` (0 to 100), `muted`, `loudness` (0 to 1, by ear), `set_volume`, `set_muted`, `changed`.
- It is saved in the Player's section of the settings (`volume`, `volume_scale`, `muted`; `core/loudness.py`), where every version has had it.
- The keys rest while something is typed. The Player has its own (`tools/player/keys.py`) and the larger `Volume` with the percentage.
- `gives_way=True`, for a row of its own in a page that calls `be_small`: the window may still become lower than that row needs.

## Undo (`core/history.py`, no Qt)

`History(state)`; `change(state)` after each change; `change(state, joins='crop')` while something is dragged and `settle()` when it is let go, so
a drag is one step; `undo()` and `redo()` give the state to show, or None; `can_undo`, `can_redo`; `start(state)` when something else is opened.
A state must not be changed afterwards: a frozen dataclass or a tuple. `core.widgets.add_undo_keys(page, undo, redo)`: Ctrl+Z, Ctrl+Y and
Ctrl+Shift+Z.
