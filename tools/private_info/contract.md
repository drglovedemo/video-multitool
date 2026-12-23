# Remove private info (`tools/private_info/`): planned, not built yet

`ToolSpec`: `id='private_info'`, `order=30`, `section=EXTRAS`, `output='Without private info'`, `accepts=('video', 'image', 'audio')`.

**Offers**

- Shows what a file tells about you (place, device, dates, names) and writes a copy without it. Nothing is encoded again.

**Needs** `core.media.stream_hashes`: picture and sound of the copy must be the same as the original's.

**Announces** its line in the bottom bar (`ctx.bus.status`) while it works. **Owns** its settings section `private_info` and the folder `Without private info` in the output folder.

**Rule** The copy is read again afterwards; anything still in it is listed, never hidden.

How a page is built and what the window calls: `docs/contracts/pages.md`. A folder without `__init__.py` is not a page yet, so the
app does not show it.
