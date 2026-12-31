# Song to video (`tools/song_video/`)

**Offers** `accept_files(paths)`: songs join the list, pictures (JPG, PNG, WebP, HEIC, AVIF) go to the open song; songs that come along with
pictures: to the first of them. Refuses while it makes videos, and pictures alone while there is no song.

**Needs** `core.encode` (`run`, `check`; it builds its own command), `core.media`, `core.playback` (`Player` to hear the part,
`errands` to draw in the background), `core.strip.draw_frame`, `core.words`.

**Announces** its line in the bottom bar while it makes videos.

**Undo and redo** (Ctrl+Z, Ctrl+Y, Ctrl+Shift+Z): songs added or taken off the list (also by "Clear list"), and a picture taken off a
song or moved. A part, a fade or an added picture is no step and is never taken back with another one. Not while videos are made.

**After a batch** of two or more videos the line under the list offers all of them (Open folder, Play, Copy, Send to), until another song
is opened, the list changes or one of them is no longer what is asked for.

**Owns** the settings section `song_video` (`shape`, `fit`, `colour`, `fade_in`, `fade_out`) and the folder `Song videos` in the
output folder. The list, the pictures and the marked parts are not kept when the app closes.

| File | What it does |
|---|---|
| `logic.py` | songs, parts, shares, fades, and the one ffmpeg command. No Qt |
| `sound.py` | reads a song once from start to end: its real length, its loudness for the strip; its cover. No Qt |
| `pictures.py` | reads a picture (turned as the camera noted, in sRGB) and puts it into the shape: `compose` |
| `maker.py` | makes the videos one after the other: pictures, ffmpeg, check, publish |
| `drawer.py` | the finished pictures for the page, in the background |
| `ui.py`, `rows.py`, `preview.py`, `songstrip.py` | the page, a line of the list, the picture, the strip |
| `steps.py` | the steps of Undo and Redo, and a song that has no line at the moment. No Qt |
| `undoing.py` | the part of the page that takes songs off, brings them back, undoes and redoes |

**Rules**

- The page and the video get the same picture from `pictures.compose`, in full size. Nothing is drawn a second way.
- MP4, H.264 High, yuv420p, 30 pictures a second, AAC 320 kbit/s stereo, fast start. The sound is encoded once, from the song itself.
- The length of a song is measured by listening through it, never taken from what the file states.
- Pictures share the part evenly: picture `n` of `count` begins at frame `n * frames / count`.
- Fades are for the sound; the picture stays. The page plays the part with the same fades, multiplied with the app's listening volume
  (`core.volume`), which is never in the file.
- Lengths of sites (`core/encode/limits.py`) are hints. They never stop a video from being made. No longest Reel is stated.
