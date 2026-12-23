# Size calculator (`tools/size_calc/`): planned, not built yet

`ToolSpec`: `id='size_calc'`, `order=50`, `section=EXTRAS`, `output=''`, `accepts=()`.

**Offers**

- How long a video can be under a given size, or how big it gets, for a chosen quality.

**Needs** `core.encode.limits` for the sizes of Discord and others.

**Announces** its line in the bottom bar (`ctx.bus.status`) while it works. **Owns** its settings section `size_calc`.

**Rule** Writes no files and starts no program.

How a page is built and what the window calls: `docs/contracts/pages.md`. A folder without `__init__.py` is not a page yet, so the
app does not show it.
