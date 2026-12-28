# Library (`tools/library/`)

**Offers** `accept_files(paths)`: folders are added to the list; a single video too, and it is chosen. The disk is asked beside the window: a
refusal that does not come at once is said in the bottom bar instead of returned.

- Folders of videos as a list: title, year, show, season, episode, cover, length, codec, size; in a wide window also the size of the
  picture and when the file came to its drive (file name and folder on request). It can be narrowed to what cannot be read, has no
  cover or is missing.
- Double-click, Enter and Play send all the chosen videos to the Player (`ctx.bus.send('player', paths, play=True)`). When that page
  is not offered, they edit. F2 always edits.
- Details: what is inside a file and why it may not play on a phone or TV, with one click to Convert.
- Edits title, year, show, season, episode and cover, into a copy or into the original ("Save to original", switched off for now:
  `core.tags.save.TO_ORIGINALS`).
- Edits show, season and year of several videos at once. Only what was changed is written, one file after another; one that fails
  does not keep the others from being saved, and the result says which and why. Where the videos differ, the box says so and can be
  given one value, but not be emptied for all of them.

**Needs** `core.media`, `core.tags` (reading, writing, `save`), `core.strip`, `core.sendto`, `core.columns`.

**Announces** its line in the bottom bar (`ctx.bus.status`) while it reads the folders or saves.

**Owns**

- The settings section `library`: `places` (the folders) and the hidden columns.
- `library.json` beside the settings: what was read from each file, so that the list is there at once. Only a memory; without it
  everything is read again. One from an earlier version keeps its lines, and those files are read once more. Files that are no
  videos stand in it by themselves (`unreadable`), with the sentence that says why: in another language they are read again.
- The folder `Library` in the output folder.

**Rules**

- The page looks again by itself when it is opened (after 60 s) and when the app comes to the front (after 30 s). It first compares
  beside the window; only a difference starts the job that is a line in Activity.
- A file that cannot be read as a video is read again when it has changed or Look again / F5 asks for it. A problem with a drive or a
  right is not remembered.
- A file that is missing while its folder is there is "no longer there"; words about drives are only for a folder that is missing.
- The only page that may change an original, and only through `core.tags.save`, after a question. See `docs/contracts/tags.md`.
- One file is saved at a time. While it is saved nothing else on the page reads it, nor the others that wait for their turn.
- What was typed stays until it is saved or cancelled, also while another video is looked at or after a failure.
- The videos of a folder that is not there stay in the list as they were last seen.
- Which formats hold which details is asked from `core.tags.stores`, never decided here.
