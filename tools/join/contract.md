# Join (`tools/join/`): planned, not built yet

`ToolSpec`: `id='join'`, `order=80`, `section=VIDEO`, `output='Joined'`, `accepts=('video',)`.

**Offers**

- Clips in a row become one video, in the order shown. No layers, transitions or effects.
- Clips of the same kind are joined without encoding when the check proves it plays; else they are brought to one shape first.

**Needs** `core.encode.run` and `check`, `core.strip` for the row of clips.

**Announces** its line in the bottom bar (`ctx.bus.status`) while it works. **Owns** its settings section `join` and the folder `Joined` in the output folder.

**Rule** Says which clips are encoded and why before the work starts.

How a page is built and what the window calls: `docs/contracts/pages.md`. A folder without `__init__.py` is not a page yet, so the
app does not show it.
