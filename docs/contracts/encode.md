# Making video files (`core/encode/`, no Qt)

**Offers** (from `core.encode`)

- `engine() -> Engine`: what this computer's ffmpeg can do; asked once, remembered for that ffmpeg file. `Engine.has(encoder)`;
  `Engine.works(encoder)` (a real one-second encode: a graphics-card encoder may be listed and still fail);
  `Engine.find_graphics(codec)` (the first graphics-card encoder that works, tried once) and `Engine.graphics(codec)` (what that
  found, starts nothing); `Engine.formats()` (format -> codecs to offer); `Engine.filters`.
- `Settings` (frozen dataclass): `format` ('mp4', 'mkv', 'webm', 'mov'), `codec` ('h264', 'hevc', 'av1', 'vp9'), `quality`
  ('high', 'good', 'small') or `fit_bytes`, `box` (longest and shortest side at most, whichever way the clip is turned; None:
  as it is), `fps` (most), `sound` ('aac', 'opus', 'copy', 'none'), `sound_kbps` (for stereo), `one_sound` (only the default
  sound track, in stereo; always so with `strict` and `fit_bytes`), `graphics_card` (bool; not used with `fit_bytes`), `strict`
  (the widest compatibility: H.264 High 4.0, 8 bit, stereo, 48 kHz, 1920x1080 and 30 fps at most), `start`, `end` (seconds;
  None: whole; exact, moved to the nearest picture), `filters` (extra video filters, for Adjust and Subtitles; they see the upright
  picture with square pixels and normal colours if it gets those), `filtered_size` (needed when they change the picture's size),
  `sound_filters`, `stay` (when the picture is copied instead of made anew: '' never on its own, 'same' when it has the wanted
  codec and nothing about it changes, 'any' also with another codec that everything in use plays, 'only' always, or an error;
  `fit_bytes` alone means 'same'). A combination that cannot be is a ValueError. `settings.FORMATS`: format -> codecs it can hold.
- `presets.PHONE`, `presets.TV`, `presets.CUSTOM`, `presets.AS_IT_IS` (only the kind of file changes),
  `presets.smaller(megabytes)`, `presets.discord(limit)`: ready `Settings`.
- `plan(clip, settings, engine) -> Plan`: pure, no program started: the ffmpeg `runs`, the `notes` for the user, `seconds` and
  `bytes` to expect (a rough guess unless `fit_bytes`), `size`, `fps`, `encoder` ('': the picture is copied). Quick enough to ask
  for a whole list while the choices change (Convert shows the size before the work with it).
  `CannotFit` (`.smallest`, bytes) when the wanted size is too small for the length.
- `make(clip, settings, guard, folder, name, *, progress, notice, cancel, publish, log) -> Made(path, size, seconds, notes)`:
  plan, free-space check, encode in a workspace, **check the result**, publish. Nothing is published when a check fails.
  `name` is without the file type. `folder` is a name, or a tuple of names for folders inside each other. `notes` are whole
  sentences in the language in use; `notice(text)` gets each as it comes up.
- `make_sound(clip, SoundOnly(format, end), guard, folder, name, ...) -> Made`: only the sound, as 'mp3' or 'm4a', copied where the
  video holds that kind already; `sound_only.plan(clip, settings)` says what to expect. Its own check: it reads back, has only
  sound, has the right length and decodes to the end.
- `make_parts(clip, parts, settings, guard, folder, name, ...) -> Made` (`parts.py`): one video of several parts ((start, end) in seconds), in the
  order given. Each part's picture is encoded once by the plan of an exact cut; the pieces are copied together, and the sound is encoded once,
  cut to the pictures, so nothing drifts. `fit_bytes` counts for the whole; `stay`, `graphics_card` and `sound_filters` are not used. All sound
  tracks are kept; subtitles and chapters are left out, with a note. The result is checked, decoded and its pictures are counted.
- `damage.stops_at(clip) -> float | None`: where a file that is cut short (a download that stopped) ends; asks a few packets, so
  it takes less than a second. `make` asks it before the work and raises `Damaged` at once.
- `run(args, *, seconds, progress, cancel, log, cwd) -> Report`: one ffmpeg run with progress, at below-normal priority. `args`
  without the program. `run.source(path)` gives the arguments that open a file safely.
- `check(path, *, seconds, picture_seconds, sound_seconds, size, sound, most_bytes, part, ...) -> Clip`: the checks, for pages that build
  their own command (Join, Song to video). `part`: a part of a source, so subtitles must not outlast it either.
- `cut.cut_plan(clip, start, end, keyframes) -> (real_start, end)`: pure. The key frame at or before `start`, else the first one.
- `cut.cut_lossless(clip, start, end, guard, folder, name, *, keyframes, ...) -> Made`: copies picture and sound, starting visibly
  at that key frame; same kind of file where possible, else MP4 or MKV. The end can be up to a few pictures late (B-frames).
- `limits.py`: every size limit that depends on somebody else (Discord, e-mail...), with the date it was looked up. The only place to
  edit them.
  `read_size(text, least, most)` reads a size somebody types ("20", "1,5 GB"): bytes, None for nothing, False when it is no size.

`progress(percent, seconds_left)`: 0-100, never going back, and the estimate in seconds, or None while unknown.

**Problems** are all `MultitoolError`s with a sentence for the user: `CannotFit`, `Damaged` (`.at`: seconds in the source),
`TooShort`, other `ConversionError`s, `FileProblem`, `MediaError`, `ToolMissing`, `Cancelled`.

**Checks before publishing:** reads back as a video; length within tolerance; decodes to the end without errors; the picture's
shape and turn are right; sound is there when the source had sound; under `fit_bytes` when set. A lossless cut also: begins with
the key frame, and every stored picture is the source's.

**Never bigger without a word:** `fit_bytes` aims for the original's size at most; a new file that still came out bigger says so in
its first note. The first note is the most important one: a row shows it.

A source with a small damaged spot is converted, with a note that says where. With more damage (0.4 s, for long recordings
0.5 % of the length up to 10 s), or when it ends too early, it is refused.

Title, chapters, languages and text subtitles are kept. The place where a video was taken is never carried into a new file,
lossless cuts included, and a note says so when there was one (`tracks.other_args` leaves it out, `tracks.choose` gives the note).
Cover pictures are left out (a note says so), and so are tracks the result cannot hold: sound ffmpeg cannot
read (the second track of iPhone clips with spatial sound), teletext and captions in MKV.

**Making sound:** a page that calls ffmpeg itself takes the encoder from `tracks.encoder('aac' or 'opus', channels, kbps, number)`,
never by name: ffmpeg 9.1 can hang for good while it makes mono AAC at a high rate, so that stays at 96 (`tests/test_sound_encoder.py`).

**HDR to normal colours** follows BT.2100 in `picture.py` and in `core/frames.py` alike, with white at 203 nits, so a saved picture and
a converted video show the same colours.

**Times are the clip's** (`media.md`): recordings (TS, VOB) are counted from their earliest track also when that one is not used
(`plan.counted_from_start`). Marks go on real pictures: `track.start + n / fps`, never `n / fps`. An exact cut starts reading a second early,
because MP4 can store pictures behind the key frame they are shown before; subtitles and chapters then come from the file
opened a second time. In a lossless cut a subtitle that was up before the start is lost: ffmpeg drops it. In both kinds of cut a
subtitle still up at the end ends with the part.

**Needs** `core.media`, `core.proc`, `core.safety`. **Announces** nothing (callers pass callbacks). **Owns** only its workspace.
