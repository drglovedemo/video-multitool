# Colour palette (`tools/palette/`): planned, not built yet

`ToolSpec`: `id='palette'`, `order=40`, `section=EXTRAS`, `output='Palettes'`, `accepts=('image', 'video')`.

**Offers**

- The main colours of a picture or a frame, as swatches with hex codes to copy; saved as PNG or text.

**Needs** `core.frames.still`.

**Announces** its line in the bottom bar (`ctx.bus.status`) while it works. **Owns** its settings section `palette` and the folder `Palettes` in the output folder.

**Rule** Saves nothing until asked.

How a page is built and what the window calls: `docs/contracts/pages.md`. A folder without `__init__.py` is not a page yet, so the
app does not show it.
