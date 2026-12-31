# Player (`tools/player/`)

`ToolSpec`: `id='player'`, `order=50`, `section=VIDEO`, `output=''`, `accepts=('video', 'audio')`.

**Offers**

- Plays videos and music: a queue, full screen, a small window that stays on top, equalizer, speed, volume, the sound tracks and
  text subtitles in the video or in a file beside it, chapters, a sleep timer, the keyboard's media keys, keys (F1 lists them).
- `accept_files(paths)`: files and folders join the queue. Nothing plays by itself: if nothing plays, the first new one is
  opened and stands ready. A file is in the queue once; sent again it is only chosen.
- `play_files(paths)`: the same for files opened with the app (a double-click in Explorer or Finder), but the first one plays at once,
  also in the place of another. The file of the last time goes on where it was. The setting is the app's (`core.settings.PLAY_OPENED`).
- `queue_files(paths)`: they only join the queue. What plays or is open, also paused, stays; with an empty queue the first one stands ready.
- Settings → Player: `core.settings.REOPEN_LIST` (off: it begins with an empty queue; the last list stays saved until files
  are added) and `media_keys` of its own
  section, the same value as in its "…" menu.
- With the files may come subtitle files (for the video with the same name, else for the open one) and playlists (.m3u, .m3u8: only files
  of this computer; addresses and other computers are never opened). Photos and what is neither video nor sound are left out with a sentence.
- What cannot be played says why, is passed over when the queue goes on by itself or when several files were opened together, and offers "Send to Convert".

**Needs** `core.playback` (`Player`, `Picture`, `equalizer`), `core.subtitles` (files beside a video, and reading them), `core.strip`, `core.frames`, `core.media`, `core.sendto`.

**Announces** what was added (`ctx.bus.message`). No line of its own in the bottom bar: it would hide how far a conversion is.

**Owns** its settings section `player`: queue (2000 files at most, those around the open one), current file and position, volume (`volume_scale` 1: the slider
follows the ear; a volume saved without it is taken over once), speed, repeat, shuffle, going on with the folder, the languages chosen last,
equalizer with the user's own settings, media keys, the small window's place. And `player.json` beside the settings (`places.py`): where the
last file and up to 200 films longer than 10 minutes were left, written in the background every 30 s while something plays. After a start the last file stands ready, paused.

**Rules**

- Writes no files but its own `player.json`.
- Every change of the queue is noted first (`Session._history`), so that Ctrl+Z takes it back.
- `incoming.py` decides in the background what files that arrive are.
- `mediakeys.py` takes the keys from Windows only while something plays, or is open and in sight; never in hidden runs.
- Pauses when its page is hidden, unless the small window is open; closing that on another page pauses too. A minimized app plays on.
- `session.py` is what plays; the page, the full screen and the small window only show and steer it, with the same parts
  (`parts.py`) and keys (`keys.py`).
- Only rows in sight are read (`loader.py`), so a long queue costs nothing.
- `parts.FAST_PICTURE` switches large videos to the graphics card's picture. Off until it was seen and measured on a real screen.

How a page is built and what the window calls: `docs/contracts/pages.md`.
