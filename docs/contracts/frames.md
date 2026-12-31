# Frames and frame strips

## `core/frames.py` (no Qt): pictures out of a video

Times are seconds from the clip's start. `clip` is a `core.media.Clip`. `Picture`: `width`, `height`, `rgb` (bytes); turned the
right way, square pixels, HDR toned down, and HD video without colour tags read as BT.709, the same as `encode` does.

- `still(clip, seconds, *, max_width, max_height, cancel=None) -> Picture`: exactly the frame shown at that moment, never larger
  than the video; after the last frame, the last one. Raises `MediaError`.
- `small(clip, seconds, *, height, cancel=None) -> Picture | None`: a small picture close to that moment, quicker and at
  below-normal priority. None when it cannot be read.
- `grab(clip, times, *, height, cancel=None, on_frame)`: `small` for many times, a few side by side: calls `on_frame(number,
  Picture)` as each is ready, in any order and from several threads. Pictures that cannot be read are left out.
- `strip_times(seconds, count)`: evenly spread, without the often black first and last moments.
- `frame_times(clip, seconds, *, after=2.0, cancel=None) -> list[float]`: when the frames around a moment start.
- `steady(clip)`: every frame lasts exactly as long; only then a frame's time follows from its number (`number_at(track,
  seconds)`). `last_moment(clip)`: a moment inside the last frame.

## `core/strip.py` (Qt, the window's thread only): the strip every page uses

- `Frames.of(clip)`: the pictures of one clip, shared between pages. Hold it as long as you show it; they are forgotten when
  nobody does. Signal `ready`: more pictures are there (repaint).
- `paint(painter, rect, frames, *, done, state)`: the row, filling `rect`'s width from its top left: finished frames in colour,
  unfinished ones grey under the veil, the working frame with a border in the colour of the words, the failed one with the amber border (2 px, just
  outside the frame: leave room). `done` 0-1; `state` 'waiting', 'working', 'done', 'failed'. It calls `want` by itself.
- `layout(width, upright) -> (count, frame width, frame height)`: the last frame ends at the margin.
- For pages that paint their own strip: `want(count, upright)` (cheap, call it with every paint), `at(part)` (0-1) ->
  `(QImage colour, QImage grey)` or None while it is not there, and `draw_frame(painter, picture, rect)` (fills it, cropped).
- `drop()`: stop loading when the clip is out of sight; `want` goes on from there.
- `image(picture) -> QImage`. `stop_all()`: the app closes (called by itself when it quits).

A place whose picture is not there, or cannot be read, has the colour 'raised'. There is no error message for it.

**Needs** `core.media`, `core.proc`, `core.parallel`, `core.theme`. **Owns** the pictures in memory (256 MB at most for all
clips; those not looked at for the longest time go first). Nothing is written to disk. Threads are named `frames-...`.
