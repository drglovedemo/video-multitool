# Library (`tools/library/`)

**Offers** `accept_files(paths)`: folders are added to the list; a single video too, and it is chosen.

- Folders of videos as a list: title, year, show, season, episode, cover, length, codec, size (file name and folder on request).
- Details: what is inside a file and why it may not play on a phone or TV, with one click to Convert.
- Edits title, year, show, season, episode and cover, into a copy or into the original ("Save to original", switched off for now:
  `core.tags.save.TO_ORIGINALS`).

**Needs** `core.media`, `core.tags` (reading, writing, `save`), `core.strip`, `core.sendto`, `core.columns`.

**Announces** its line in the bottom bar (`ctx.bus.status`) while it reads the folders or saves.

**Owns**

- The settings section `library`: `places` (the folders) and the hidden columns.
- `library.json` beside the settings: what was read from each file, so that the list is there at once. Only a memory; without it
  everything is read again.
- The folder `Library` in the output folder.

**Rules**

- The only page that may change an original, and only through `core.tags.save`, after a question. See `docs/contracts/tags.md`.
- One file is saved at a time. While it is saved nothing else on the page reads it.
- What was typed stays until it is saved or cancelled, also while another video is looked at or after a failure.
- The videos of a folder that is not there stay in the list as they were last seen.
- Which formats hold which details is asked from `core.tags.stores`, never decided here.
