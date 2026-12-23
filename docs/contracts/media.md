# Reading media files (`core/media.py`, no Qt)

**Offers**

- `read(path, *, cancel=None) -> Clip`: what a file holds, from one ffprobe run (a second one measures the length
  when the file does not state it). Raises `MediaError` with a sentence for the user.
- `Clip` (frozen): `path`, `size` (bytes), `seconds` (float or None), `container` (ffprobe's name), `video` (`VideoTrack` or
  None), `audio` (tuple of `AudioTrack`), `subtitles` (tuple of `SubtitleTrack`), `covers` (indexes of cover pictures),
  `chapters` (count), `tags` (dict), `info` (ffprobe's whole answer), `current()` (False once the file changed on disk),
  `sound` (the track a player starts with, or None).
- `VideoTrack`: `index`, `codec`, `width`, `height` (as shown: after rotation and pixel shape), `coded_width`,
  `coded_height`, `rotation` (0, 90, 180, 270), `square` (pixel shape is 1:1), `fps` (Fraction or None), `variable` (frame rate
  varies), `pixels` (pixel format), `bits`, `hdr` ('' , 'pq', 'hlg'), `dolby_vision` (bool), `interlaced`, `upright` (taller
  than wide), `start` (seconds after the clip's start), `seconds` (this track's stated length or None).
- `AudioTrack`: `index`, `codec`, `channels`, `rate`, `language`, `title`, `default`, `start`, `seconds`.
- `SubtitleTrack`: `index`, `codec`, `text` (False: picture subtitles), `language`, `title`, `default`.
- `keyframes(path, index, *, cancel=None) -> list[float]`: times where a lossless cut can start, in seconds from the clip's
  start as players show it.
- `packets(path, index, *, around=None, cancel=None) -> list[Packet]`: a track's stored pieces in file order (`time`, `seconds`,
  `key`, `hidden`, `decoded`); `clip_zero(info)`: the file's own time at the clip's start.
- `stream_hashes(path, *, cancel=None) -> dict[int, str]`: SHA-256 of every track's packets, nothing decoded (proof that a copy
  is a copy).
- `probe(path)`, `collect(paths, kinds=('video',))`, `kind_of(path)`, `suffixes_of(kinds)`, `folder_files(...)`.

**Needs** ffprobe (`core.proc`). **Announces** nothing. **Owns** nothing; never writes.

A cover picture is never "the video". A video without sound is normal. A damaged file is a `MediaError`, never a crash.
