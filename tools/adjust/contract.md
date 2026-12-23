# Adjust (`tools/adjust/`): planned, not built yet

`ToolSpec`: `id='adjust'`, `order=70`, `section=VIDEO`, `output='Adjusted'`, `accepts=('video',)`.

**Offers**

- Crop, rotate, resize, speed; mute, replace or level the sound. One video, with a live picture of the result.
- Several changes are made in one encode, never one after the other.

**Needs** `core.encode.Settings.filters` / `sound_filters`, `core.playback`, `core.frames.still` for an exact preview.

**Announces** its line in the bottom bar (`ctx.bus.status`) while it works. **Owns** its settings section `adjust` and the folder `Adjusted` in the output folder.

**Rule** A crop is stored in the pixels people see (after rotation), the way `Clip.video.width/height` count.

How a page is built and what the window calls: `docs/contracts/pages.md`. A folder without `__init__.py` is not a page yet, so the
app does not show it.
