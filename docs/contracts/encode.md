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
  `sound_filters`. A combination that cannot be is a ValueError. `settings.FORMATS`: format -> codecs it can hold.
- `presets.PHONE`, `presets.TV`, `presets.CUSTOM`, `presets.smaller(megabytes)`, `presets.discord(limit)`: ready `Settings`.
- `plan(clip, settings, engine) -> Plan`: pure, no program started: the ffmpeg `runs`, the `notes` for the user, `seconds` and
  `bytes` to expect (a rough guess unless `fit_bytes`), `size`, `fps`, `encoder` ('': copied, because it fits already).
  `CannotFit` (`.smallest`, bytes) when the wanted size is too small for the length.
- `make(clip, settings, guard, folder, name, *, progress, notice, cancel, publish, log) -> Made(path, size, seconds, notes)`:
  plan, free-space check, encode in a workspace, **check the result**, publish. Nothing is published when a check fails.
  `name` is without the file type. `notes` are whole sentences in the language in use; `notice(text)` gets each as it comes up.
- `run(args, *, seconds, progress, cancel, log, cwd) -> Report`: one ffmpeg run with progress, at below-normal priority. `args`
  without the program. `run.source(path)` gives the arguments that open a file safely.
- `check(path, *, seconds, picture_seconds, sound_seconds, size, sound, most_bytes, part, ...) -> Clip`: the checks, for pages that build
  their own command (Join, Song to video). `part`: a part of a source, so subtitles must not outlast it either.
- `cut.cut_plan(clip, start, end, keyframes) -> (real_start, end)`: pure. The key frame at or before `start`, else the first one.
- `cut.cut_lossless(clip, start, end, guard, folder, name, *, keyframes, ...) -> Made`: copies picture and sound, starting visibly
  at that key frame; same kind of file where possible, else MP4 or MKV. The end can be up to a few pictures late (B-frames).
- `limits.py`: every size limit that depends on somebody else (Discord...), with the date it was looked up. The only place to
  edit them.

`progress(percent, seconds_left)`: 0-100, never going back, and the estimate in seconds, or None while unknown.

**Problems** are all `MultitoolError`s with a sentence for the user: `CannotFit`, `Damaged` (`.at`: seconds in the source),
`TooShort`, other `ConversionError`s, `FileProblem`, `MediaError`, `ToolMissing`, `Cancelled`.

**Checks before publishing:** reads back as a video; length within tolerance; decodes to the end without errors; the picture's
shape and turn are right; sound is there when the source had sound; under `fit_bytes` when set. A lossless cut also: begins with
the key frame, and every stored picture is the source's.

A source with a small damaged spot is converted, with a note that says where. With more damage (0.4 s, for long recordings
0.5 % of the length up to 10 s), or when it ends too early, it is refused.

Title, chapters, languages and text subtitles are kept. The place where a video was taken is not carried into converted files; a
lossless cut keeps it. Cover pictures are left out (a note says so), and so are tracks the result cannot hold: sound ffmpeg cannot
read (the second track of iPhone clips with spatial sound), teletext and captions in MKV.

**Making sound:** a page that calls ffmpeg itself takes the encoder from `tracks.encoder('aac' or 'opus', channels, kbps, number)`,
never by name: ffmpeg 9.1 can hang for good while it makes mono AAC at a high rate, so that stays at 96 (`tests/test_sound_encoder.py`).

**Times are the clip's** (`media.md`): recordings (TS, VOB) are counted from their earliest track also when that one is not used
(`plan.counted_from_start`). Marks go on real pictures: `track.start + n / fps`, never `n / fps`. An exact cut starts reading a second early,
because MP4 can store pictures behind the key frame they are shown before; subtitles and chapters then come from the file
opened a second time. In a lossless cut a subtitle that was up before the start is lost: ffmpeg drops it. In both kinds of cut a
subtitle still up at the end ends with the part.

**Needs** `core.media`, `core.proc`, `core.safety`. **Announces** nothing (callers pass callbacks). **Owns** only its workspace.
