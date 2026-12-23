# Playback (`core/playback/`)

One player engine for Trim, Player, Adjust, Join and Subtitles.

- `Player(QObject)`: `open(clip)`, `close()`, `play()`, `pause()`, `toggle()`, `seek(seconds, *, exact=False)`, `step(frames)`,
  `position` and `seconds` (properties), `playing`, `set_volume(0-1)`, `set_muted(bool)`, `set_rate(float)`.
  Signals: `opened()`, `moved(float)` (about 30 times a second while playing, once after each seek), `state_changed(bool)`,
  `ended()`, `failed(str)` (a sentence for the user).
- `Picture(QWidget)`: shows a `Player`'s picture, fitted, on the stage colour; `show_still(QImage | None)` puts an exact frame on
  top until playback moves on.

Rules: while dragging only the newest position is asked for; seeks aim at the middle of a frame; `exact=True` also draws the frame
with ffmpeg and shows it when it arrives (cut points). Nothing plays while its page is hidden. If Qt cannot play a file, the page
still works with stills (`failed` says so, seeking keeps working).

Sound: goes to the system's default output; tests and hidden runs never open a sound device (`QT_QPA_PLATFORM=offscreen`).

**Needs** `core.media`, `core.frames`, QtMultimedia (imported only when a page first plays). **Owns** no files.
