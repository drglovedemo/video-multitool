# Image converter (`tools/images/`): planned, not built yet

`ToolSpec`: `id='images'`, `order=20`, `section=EXTRAS`, `output='Images'`, `accepts=('image',)`.

**Offers**

- HEIC, WebP, AVIF, JPG and PNG into each other: quality, resize, "fit under", batches.

**Needs** `core.media.kind_of`, `core.safety`; HEIC support to be chosen per system.

**Announces** its line in the bottom bar (`ctx.bus.status`) while it works. **Owns** its settings section `images` and the folder `Images` in the output folder.

**Rule** Keeps the picture's turn and colour profile; says when see-through parts are lost.

How a page is built and what the window calls: `docs/contracts/pages.md`. A folder without `__init__.py` is not a page yet, so the
app does not show it.
