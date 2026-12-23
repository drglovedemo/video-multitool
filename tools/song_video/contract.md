# Song to video (`tools/song_video/`): planned, not built yet

`ToolSpec`: `id='song_video'`, `order=30`, `section=VIDEO`, `output='Song videos'`, `accepts=('audio', 'image')`.

**Offers**

- One or more audio files with one or more pictures become videos (MP4, H.264 + AAC) for sharing.
- Several pictures are shared evenly across the song. No picture: the song's cover, else the page asks for one.
- Shapes 9:16, 4:5, 1:1, 16:9. Fit: fill and crop, blurred copy behind, plain colour. Whole song or a marked section; fades.
- Several songs at once: each its own video. The sound is encoded once, at high quality.

**Needs** `core.encode` (`run`, `check`; it builds its own command), `core.media`, `core.playback` to hear the marked section, the picture dialog. Length limits of sites go in `core/encode/limits.py` with the date they were looked up.

**Announces** its line in the bottom bar (`ctx.bus.status`) while it works. **Owns** its settings section `song_video` and the folder `Song videos` in the output folder.

**Rule** `accept_files` takes songs and pictures together: songs join the list, pictures the open song.

How a page is built and what the window calls: `docs/contracts/pages.md`. A folder without `__init__.py` is not a page yet, so the
app does not show it.
