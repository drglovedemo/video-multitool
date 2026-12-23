# Adjust (`tools/adjust/`)

`ToolSpec`: `id='adjust'`, `order=70`, `section=VIDEO`, `output='Adjusted'`, `accepts=('video',)`.

**Offers**

- One video: turn (0, 90, 180, 270), crop (dragged on the picture, any shape or a fixed one), resize (short side, never
  bigger), speed (0.25× to 4×, the sound keeps its pitch), and the sound: as it is, louder or quieter, evened out to a usual
  loudness, none, or another file's sound.
- A live picture of the result. While it stands still it is one frame made by ffmpeg with the filters of the saved file; while
  it plays it is the player's picture, turned and cropped the same way.
- Several changes are made in one ffmpeg run from the original, never one after the other. When only the sound changes, the
  picture is copied as it is.
- The result is MP4, MOV, MKV or WebM as the source was, else MP4; H.264 (VP9 in WebM). HDR is made normal when the picture is
  encoded. Text subtitles, chapters and the title are kept, their times following the speed. The place where it was taken is
  left out.
- Every result is read back and decoded before it gets its name. Nothing is replaced; sources are only read.

**Rules**

- The order is turn, then crop, then resize. A crop is kept in the pixels of the picture as it is seen, after turning (the way
  `Clip.video.width/height` count), so turning afterwards keeps the same things in the frame.
- A replacing sound plays at its own speed; it is cut at the picture's end or followed by silence.

**Needs** `core.media`, `core.frames`, `core.strip`, `core.playback` (with its `errands`), `core.safety`, `core.jobs`, and from
`core.encode`: `check`, `run`, `Settings`, `picture`, `tracks`, `codecs`, `plan.counted_from_start`, `damage`, `progress`,
`problems`.

**Announces** its line in the bottom bar (`ctx.bus.status`, `adjust`) while it saves. **Owns** the folder `Adjusted` in the output
folder. It keeps no settings: every video starts unchanged.

How a page is built and what the window calls: `docs/contracts/pages.md`.
