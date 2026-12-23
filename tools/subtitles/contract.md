# Subtitles (`tools/subtitles/`): planned, not built yet

`ToolSpec`: `id='subtitles'`, `order=90`, `section=VIDEO`, `output='Subtitles'`, `accepts=('video',)`.

**Offers**

- Take subtitles out (SRT, VTT), put a file in, or burn them into the picture. Later: make them from speech.
- A small editor for times and words.

**Needs** `core.encode` (`filters` for burning in), `core.media` (`SubtitleTrack.text`: picture subtitles cannot become text), `core.playback`.

**Announces** its line in the bottom bar (`ctx.bus.status`) while it works. **Owns** its settings section `subtitles` and the folder `Subtitles` in the output folder.

**Rule** Text files are read as UTF-8, else in the likely old encoding, and the page says which.

How a page is built and what the window calls: `docs/contracts/pages.md`. A folder without `__init__.py` is not a page yet, so the
app does not show it.
