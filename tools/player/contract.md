# Player (`tools/player/`)

`ToolSpec`: `id='player'`, `order=50`, `section=VIDEO`, `output=''`, `accepts=('video', 'audio')`.

**Offers**

- Plays videos and music: a queue, full screen, a small window that stays on top, equalizer, speed, volume, the sound tracks and
  the text subtitles in the file, keys (F1 lists them).
- `accept_files(paths)`: files and folders join the queue. Nothing plays by itself: if nothing plays, the first new one is
  opened and stands ready. A file is in the queue once; sent again it is only chosen.
- `play_files(paths)`: the same for files opened with the app (a double-click in Explorer or Finder), but the first one plays at once,
  also in the place of another. The file of the last time goes on where it was. The setting is the app's (`core.settings.PLAY_OPENED`).
- What cannot be played says why, is passed over when the queue goes on by itself, and offers "Send to Convert".

**Needs** `core.playback` (`Player`, `Picture`, `equalizer`), `core.strip`, `core.frames`, `core.media`, `core.sendto`.

**Announces** what was added (`ctx.bus.message`). No line of its own in the bottom bar: it would hide how far a conversion is.

**Owns** its settings section `player`: queue (2000 files at most), current file and position, volume, repeat, shuffle, equalizer,
the small window's place. After a start the last file stands ready, paused.

**Rules**

- Writes no files.
- Pauses when its page is hidden, unless the small window is open; closing that on another page pauses too. A minimized app plays on.
- `session.py` is what plays; the page, the full screen and the small window only show and steer it, with the same parts
  (`parts.py`) and keys (`keys.py`).
- Only rows in sight are read (`loader.py`), so a long queue costs nothing.
- `parts.FAST_PICTURE` switches large videos to the graphics card's picture. Off until it was seen and measured on a real screen.

How a page is built and what the window calls: `docs/contracts/pages.md`.
