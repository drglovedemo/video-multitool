# Player (`tools/player/`): planned, not built yet

`ToolSpec`: `id='player'`, `order=50`, `section=VIDEO`, `output=''`, `accepts=('video', 'audio')`.

**Offers**

- Plays videos: queue, big view, a small always-on-top window, equalizer, speed, subtitles that are in the file.
- Other pages hand videos over through "Send to"; nothing plays without a click.

**Needs** `core.playback.Player` (the same engine as Trim); a richer engine goes behind the same contract, never beside it.

**Announces** its line in the bottom bar (`ctx.bus.status`) while it works. **Owns** its settings section `player`.

**Rule** Writes no files. Its queue is remembered in its own settings section.

How a page is built and what the window calls: `docs/contracts/pages.md`. A folder without `__init__.py` is not a page yet, so the
app does not show it.
