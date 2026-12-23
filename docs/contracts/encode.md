# Making video files (`core/encode/`, no Qt)

**Offers**

- `engine() -> Engine`: what this computer's ffmpeg can do; asked once, remembered for that ffmpeg file. `Engine.has(encoder)`;
  `Engine.works(encoder)` (a real one-second encode: a graphics-card encoder may be listed and still fail);
  `Engine.formats()` (the formats to offer); `Engine.filters`.
- `Settings` (frozen dataclass): `format` ('mp4', 'mkv', 'webm', 'mov'), `codec` ('h264', 'hevc', 'av1', 'vp9'), `quality`
  ('high', 'good', 'small') or `fit_bytes`, `box` (longest and shortest side at most, whichever way the clip is turned; None:
  as it is), `fps` (most), `sound` ('aac', 'opus', 'copy', 'none'), `sound_kbps`, `graphics_card` (bool), `strict` (the widest
  compatibility: H.264 High 4.0, 8 bit, stereo, 48 kHz), `start`, `end` (seconds; None: whole), `filters` (extra video
  filters, for Adjust and Subtitles), `sound_filters`.
- `plan(clip, settings, engine) -> Plan`: pure, no program started: the ffmpeg runs, the notes for the user, the length and size
  to expect. `CannotFit` when the wanted size is too small for the length (says what would fit).
- `make(clip, settings, guard, folder, name, *, progress, notice, cancel, publish) -> Made(path, size, seconds, notes)`:
  plan, free-space check, encode in a workspace, **check the result**, publish. Nothing is published when a check fails.
- `run(args, *, seconds, progress, cancel, log)`: one ffmpeg run with progress; `check(...)`: the checks, for pages that build
  their own command (Join, Song to video, lossless Trim).
- `limits.py`: every size limit that depends on somebody else (Discord...), with the date it was looked up. The only place to
  edit them.

`progress(percent, seconds_left)`: 0-100 and the estimate in seconds, or None while unknown.

**Checks before publishing:** reads back as a video; length within tolerance; decodes to the end without errors; the picture's
shape and turn are right; sound is there when the source had sound; under `fit_bytes` when set.

**Needs** `core.media`, `core.proc`, `core.safety`. **Announces** nothing (callers pass callbacks). **Owns** only its workspace.
