# Playback (`core/playback/`)

One player engine for Trim, Player, Adjust, Join and Subtitles: `from core.playback import Picture, Player`.

- `Player(parent=None)`: `open(clip)`, `close()` (call it in the page's `shutdown()`), `play()`, `pause()`, `toggle()`,
  `seek(seconds, *, exact=False)`, `step(frames)` (pauses, then exactly that many frames on or back), `position` and `seconds`
  (the length; properties), `playing`, `busy` (the picture of the newest position is still on its way), `set_volume(0-1)`,
  `set_muted(bool)`, `set_rate(float)`.
  Signals: `opened()`, `moved(float)` (about 30 times a second while playing, once with each seek), `state_changed(bool)`,
  `ended()`, `failed(str)` (a sentence for the user).
- `Picture(player, parent=None, *, backdrop='ground')`: shows a player's picture, fitted; `backdrop='stage'` for the full
  screen. `show_still(QImage | None)` puts a picture on top until playback moves on. `place()`: where the picture lies in the
  widget, for things drawn over it. `shown()`: the picture itself.

Rules:

- `position` and `moved` follow a seek at once, the picture a moment later. While dragging, call `seek` for every move: only the
  newest position is asked for.
- Seeks aim at the middle of a frame. Where Qt lands beside it (TV recordings, varying frame rates), and with `exact=True` (cut
  points), ffmpeg draws the frame and it is put on top.
- Nothing plays while its page is hidden (`Picture` pauses its player).
- If Qt cannot play a file, `failed` says so, `play` does nothing, and `seek` and `step` go on working with ffmpeg's pictures.
- Turning a large picture into colours takes the window's own time, so while playing it rests as long after each one: 4K shows
  fewer pictures a second (about 15), and the app stays quick. A thread for it does not help: PySide keeps Python's lock during
  `QVideoFrame.toImage()`, so the window stood still just as long (4K, 4 s of playing: 67 holds of up to 74 ms with 16 pictures a
  second), and on Windows the program then hung at its end (measured with PySide6 6.12.1). The way to more is Qt's own video
  widget, which draws on the graphics card.

`core.playback.errands.Errands` is there for pages too: `send(kind, work, answer)` runs `work(cancel)` in the background and calls
`answer(result)`, a method, on the window's thread (None: it failed). Of each kind only the newest counts: a newer one ends the older. Song to video
draws its strip with it.

Sound: goes to the system's default output, also when that changes; tests and hidden runs never open a sound device
(`QT_QPA_PLATFORM=offscreen`).

**Needs** `core.media`, `core.frames`, `core.strip` (`image`), QtMultimedia with its ffmpeg engine (imported when a page first
opens a clip). **Owns** no files. Its background threads are named `frames-...`.
