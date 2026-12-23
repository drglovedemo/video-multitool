# Library (`tools/library/`): planned, not built yet

`ToolSpec`: `id='library'`, `order=60`, `section=VIDEO`, `output='Library'`, `accepts=('video',)`.

**Offers**

- Folders of videos as a list: title, year, show, season, episode, cover, length, codec, size.
- Details: what is inside a file and why it may not play on a phone or TV, with one click to Convert.
- Edits details into a copy, or into the original through "Save to original".

**Needs** `core.media`, `core.safety`. "Save to original" and publishing beside originals stay switched off until picture and sound are proven unchanged (`core.media.stream_hashes` of every track, before and after).

**Announces** its line in the bottom bar (`ctx.bus.status`) while it works. **Owns** its settings section `library` and the folder `Library` in the output folder.

**Rule** The only page that may use `guard.replace_original`. Its list is kept in its own file next to the settings.

How a page is built and what the window calls: `docs/contracts/pages.md`. A folder without `__init__.py` is not a page yet, so the
app does not show it.
