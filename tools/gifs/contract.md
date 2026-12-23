# GIFs & frames (`tools/gifs/`): planned, not built yet

`ToolSpec`: `id='gifs'`, `order=40`, `section=VIDEO`, `output='GIFs and frames'`, `accepts=('video',)`.

**Offers**

- A marked part of a video as a GIF or an animated WebP: size, frames per second, "fit under X MB".
- Stills: the frame shown now, or one every N seconds, as PNG or JPG.
- A contact sheet: a grid of frames with their times.

**Needs** `core.frames.still`, `core.encode.run`, `core.playback`, `core.strip`.

**Announces** its line in the bottom bar (`ctx.bus.status`) while it works. **Owns** its settings section `gifs` and the folder `GIFs and frames` in the output folder.

**Rule** Animated results are read back and their length and frame count checked before they are published.

How a page is built and what the window calls: `docs/contracts/pages.md`. A folder without `__init__.py` is not a page yet, so the
app does not show it.
