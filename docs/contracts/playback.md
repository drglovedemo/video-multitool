# Playback (`core/playback/`)

One player engine for Trim, Player, Adjust, Join and Subtitles: `from core.playback import Picture, Player`.

- `Player(parent=None)`: `open(clip)`, `close()` (call it in the page's `shutdown()`), `play()`, `pause()`, `toggle()`,
  `seek(seconds, *, exact=False)`, `step(frames)` (pauses, then exactly that many frames on or back), `position` and `seconds`
  (the length; properties), `playing`, `busy` (the picture of the newest position is still on its way), `set_volume(0-1)`,
  `set_muted(bool)`, `set_rate(float)`.
  Signals: `opened()`, `moved(float)` (about 30 times a second while playing, once with each seek), `state_changed(bool)`,
  `ended()`, `failed(str)` (a sentence for the user).
- `Picture(player, parent=None, *, backdrop='ground', pauses=True, fast=False)`: shows a player's picture, fitted;
  `backdrop='stage'` for the full screen. `show_still(QImage | None)` puts a picture on top until playback moves on. `place()`:
  where the picture lies in the widget, for things drawn over it. `shown()`: the picture itself. `covered`: how many px at its lower end
  something lies over (subtitles stay above that; `update()` after changing it). `pauses=False`: hiding it does
  not pause the player (for a page with several pictures of one player, which then sees to that itself).

- `get_ready(video=True)`: loads the engine before there is a clip, without holding the window up (the Player's page asks for it soon after the start).
  `loading`: a clip was handed over and Qt has not opened it yet.

For the Player, usable by all:

- Sound tracks: `sound_track` (which of `clip.audio` is heard), `set_sound_track(number)`.
- Subtitles in the file: `subtitle_track` (which of `clip.subtitles`, None: none), `set_subtitle_track(number | None)`; only
  those with `text=True`. `Picture` writes them over the picture; `subtitle` holds the words shown now, signal
  `subtitle_changed(str)`. Both choices end with the clip and may be made right after `open`.
- Subtitles from a file: `show_words(cues | None)`, by time (`core/subtitles` finds and reads such files).
- `not_shown()`: from `Picture`, when Qt's pictures cannot be turned into colours: `failed` says so, and ffmpeg's exact pictures remain.
- Equalizer: `set_equalizer(gains | None)`: ten gains in dB, -12 to 12, for `core.playback.equalizer.BANDS`; stays for the
  following clips. `equalizer.available()`: whether Qt's library with the Fourier transform is there.
  `equalizer.lowered(equalizer.boost_of(gains), volume)`: how many dB everything gets softer for a raised band, because the volume leaves no room.
- `set_volume(volume, fade=1.0)`: `fade` is a share of it for a sound that gets softer by itself (the sleep timer); it gives a boost no room.
- `follow(listening)`: the app's one volume and mute (`core/volume.py`), from now on multiplied with what the page itself sets by `set_volume` and
  `set_muted` (a song's fade, music under a video's sound). A page never calls it: `PageVolume` does. `set_volume` may then go above 1, for a sound that
  is made louder: it is heard as far as the app's volume leaves room. `heard`: (how loud, the share a fade leaves, silent), all of it worked in.
- `outputs` (`outputs.py`): the sound outputs of this computer. `there`: a list of `Output(key, name)`, known from the first clip with sound on;
  `choose(key, name)`, `''`: the system's own; `used`, `missing`; signals `listed`, `moved`. While the chosen one is not connected the system's own is
  used, and the choice comes back with it. The computer is asked in the background, and a slow driver without Python's lock (`get_ready`).

Rules:

- `position` and `moved` follow a seek at once, the picture a moment later. While dragging, call `seek` for every move: only the
  newest position is asked for.
- Seeks aim at the middle of a frame. Where Qt lands beside it (TV recordings, varying frame rates), and with `exact=True` (cut
  points), ffmpeg draws the frame and it is put on top.
- Nothing plays while its page is hidden (`Picture` pauses its player).
- When Qt leaves a paused seek unanswered for 1.2 s, ffmpeg draws the frame meanwhile; `busy` ends with whichever comes first.
- On Windows the first video opens one Direct3D device that is never used and stays open (`card.py`). Without it the graphics
  driver came and went with every file, and no thread could start meanwhile: opening held the window for 0.3 to 2 s, and a 4K
  seek that ffmpeg helped with for up to 14 s (now about 0.03 s, and no seek above 2 s).
- In TV recordings (TS, MPEG) Qt has no moving picture after a seek before the next key frame: usually half a second later, up to
  10 s in unusual files. The picture there is right (ffmpeg draws it), and stays until then. From the start of a file just opened
  it plays at once.
- If Qt cannot play a file, `failed` says so, `play` does nothing, and `seek` and `step` go on working with ffmpeg's pictures.
- Turning a large picture into colours takes the window's own time (4K: 45 ms). `Picture` first makes it as small as it is painted
  (`shrink.py`, with `libswscale` from QtMultimedia), as the video stores it: the same colours, a third of the time. While playing
  it rests half as long after each one, so the app stays quick. Measured hidden, 1280 x 720 on the page: 4K with 30 pictures a
  second shows 29 (before: 10), at 1920 x 1080 17, 4K HDR with 60 a second 17 (before: 11). `shown()` still gives the whole
  picture, the slow way. A thread for it does not help: PySide keeps Python's lock during `QVideoFrame.toImage()`, and on Windows
  the program then hung at its end (measured with PySide6 6.12.1). The way to more is Qt's own video
  widget, which draws on the graphics card: `Picture(..., fast=True)` lays it over itself while a video of more than about
  2000 x 1100 plays, and paints by itself as soon as it pauses, steps or shows an exact frame. **It is off everywhere until it has
  been seen and measured on a real screen.** It is a window inside the window: whatever should lie over it needs
  `WA_NativeWindow`.
- With the equalizer on and not flat, the sound takes a way of its own (`sound.py`): Qt hands it over piece by piece, a thread
  filters it (`equalizer.py`) and, at another speed, keeps its pitch (`stretch.py`). It is then heard 0.165 s later than Qt thinks
  (0.265 s at another speed), so pictures, `position` and `ended` are held back as long. Without the equalizer none of this runs.
- On that way the equalizer applies the volume, not the speaker: only so a boost can use the room the volume leaves. Mute and less volume are heard
  at once all the same (`_Worker._set_speaker`). `limiter.py` looks 5 ms ahead and turns loud moments down; nothing comes out above 0.95. A sample
  that is no number, or absurdly loud, is made harmless before anything is worked out with it (`without_damage`).
- After a seek while paused, a subtitle that began before that moment appears when playing goes on (Qt sends it only then).

`core.playback.errands.Errands` is there for pages too: `send(kind, work, answer)` runs `work(cancel)` in the background and calls
`answer(result)`, a method, on the window's thread (None: it failed). Of each kind only the newest counts: a newer one ends the older. Song to video
draws its strip with it.

Sound: goes to the system's default output, also when that changes, unless another one was chosen (`outputs`); tests and hidden runs never open a sound device
(`QT_QPA_PLATFORM=offscreen`). Tests set `player.make_speaker` to a stand-in that keeps the equalizer's samples.

**Needs** `core.media`, `core.frames`, `core.strip` (`image`), QtMultimedia with its ffmpeg engine (imported when a page first
opens a clip). **Owns** no files. Its background threads are named `frames-...`; the equalizer's is a
`QThread` that ends with its player.
