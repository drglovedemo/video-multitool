# Frames and frame strips

## `core/frames.py` (no Qt): pictures out of a video

- `grab(path, times, *, height, cancel=None, on_frame) `: calls `on_frame(number, Picture)` for each time as it is ready, in any
  order; small pictures, already turned the right way, HDR toned down. `Picture`: `width`, `height`, `rgb` (bytes).
- `still(clip, seconds, *, max_width, max_height, cancel=None) -> Picture`: the exact frame shown at that moment.
- Black frames at the very start and end are avoided for strips (`strip_times(seconds, count)`).

## `core/strip.py` (Qt): the strip every page uses

- `Frames(QObject)`: the pictures of one clip. `Frames.of(clip)` shares them between pages; `want(count, upright)`; `at(part)`
  -> `(QImage colour, QImage grey)` or None while not ready; signal `ready`. Loads in one shared background queue, a few at a
  time; `drop()` stops loading. Kept in memory only (never on disk) and forgotten when no page holds them.
- `layout(width, upright) -> (count, frame width, frame height)`: how many separate frames fit so the row ends at the margin.
- `paint(painter, rect, frames, *, done, state)`: the row: finished frames in colour, unfinished ones grey, the working frame with
  the red border, the failed one with the amber border. `done` 0-1; `state` 'waiting', 'working', 'done', 'failed'.

**Needs** `core.media`, `core.proc`, `core.theme`. **Owns** the pictures in memory, with a size cap.
