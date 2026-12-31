# Library (`tools/library/`)

**Offers** `accept_files(paths)`: folders are added to the list; a single video too, and it is chosen. The disk is asked beside the window: a
refusal that does not come at once is said in the bottom bar instead of returned.

- Folders of videos as a list: title, year, show, season, episode, cover, length, codec, size; in a wide window also the size of the
  picture and when the file came to its drive (file name and folder on request). It can be narrowed to what is not saved, failed, has no
  cover, has the same title as another one, cannot be read or is missing.
- Double-click, Enter and Play send all the chosen videos to the Player (`ctx.bus.send('player', paths, play=True)`). When that page
  is not offered, they edit. F2 always edits.
- Details: what is inside a file and why it may not play on a phone or TV, with one click to Convert.
- Edits title, year, show, season, episode and cover, into a copy or into the original ("Save to original", switched off for now:
  `core.tags.save.TO_ORIGINALS`). A cover can be chosen, pasted or dropped, any picture `core.tags.cover_of` reads.
- Edits show, season and year of several videos at once. Only what was changed is written, one file after another; one that fails
  does not keep the others from being saved, and the result says which and why. Where the videos differ, the box says so and can be
  given one value, but not be emptied for all of them.
- Tidy names, Number episodes (both make ordinary edits), Rename files (only the app's own), and the list as a CSV file.

**Needs** `core.media`, `core.tags` (reading, writing, `save`), `core.tidynames`, `core.history`, `core.unfinished`, `core.strip`, `core.sendto`, `core.columns`.

**Announces** its line in the bottom bar (`ctx.bus.status`) while it reads the folders or saves.

## Which file a line means

A line of the list is a file in one of the folders (`Video`, by its `key`). Once this app saved a copy with details of it, the line **means
that copy** (`Video.now`): the list shows its details with a check mark, and play, send, convert, show, edit and rename are about it. The
panel says so and offers "Use original" (until the app is closed). `library-copies.json` says from which file each copy was made, down to its size and
date, so this holds after a restart, but never for another video that took over the name; before a copy is updated the contents are compared too
(`copies.mark_of`). A copy whose drive is off is not taken for gone. Copies from before this file are not in it: their lines mean the originals.

- **Saving again updates that copy** (`save.to_own`), and only when the list says it is a copy with details that this app made, it is byte for byte
  what the app put there, and nobody protected it. Otherwise there is a new copy (" (1)"), made of what the line means.
- A copy that is open in another program is no reason for a second one: it is said, and the edits stay.
- What the page did (saved, renamed, "Use original") while the folders are looked through wins over what is found, and one more look follows.
- "Keep folders" (off at first, remembered): a new copy goes into the same folders, from the folder in the list on.

## Edits that are not saved (`edits.py`)

- One edit per video: the words of the boxes that differ from the file. The list shows them at once, with a dot. A failure has a triangle.
- Undo and redo go through the edits of the whole page; many videos at once are one step. In a box the letters go first. What was saved leaves
  the history: undo never touches a file.
- They stay until they are saved or cancelled, also while another video is looked at, after a failure, and when the file is gone (its line stays
  then, `Video.kept`). Sending asks first ("Save edits and send" sends nothing if one could not be saved), taking a folder out of the list too.
- An edit knows size and date of the file it was typed for (`Edits.about`). When an original is another one at the moment of saving, that is said and
  nothing is saved; after that look the next save is right.
- Two lines can mean one file (an original, and its copy in a listed folder). Different words for it are never both reported as saved: the second line keeps its own.
- `recovery.py` writes them down a moment after each change (`unfinished/library-*.json`, new covers in `unfinished/library-covers-*/`); after a crash
  the page offers them (`notes.py`). An edit whose file says something else by now comes back marked, and asks for a
  look before it is saved. Those for a copy whose drive is off wait, unless they are asked for again. Without an answer the offer stays.

**Owns**

- The settings section `library`: `places` (the folders), `keep_folders`, `file_names` (the pattern used last) and the hidden columns.
- `library.json` beside the settings: what was read from each file and copy, so that the list is there at once. Only a memory; without it
  everything is read again. One from an earlier version keeps its lines, and those files are read once more. Files that are no
  videos stand in it by themselves (`unreadable`), with the sentence that says why: in another language they are read again. `probe` is
  what `core.frames` needs for a picture, so the list's pictures do not ask ffprobe again.
- `library-copies.json` beside the settings: which copy was made from which file. Without it every line means its original, and saving makes new copies.
- The folder `Library` in the output folder.

**Rules**

- The page looks again by itself when it is opened (after 60 s) and when the app comes to the front (after 30 s). It first compares
  beside the window; only a difference starts the job that is a line in Activity.
- A file that cannot be read as a video is read again when it has changed or Look again / F5 asks for it. A problem with a drive or a
  right is not remembered.
- A file that is missing while its folder is there is "no longer there"; words about drives are only for a folder that is missing.
- The only page that may change an original, and only through `core.tags.save`, after a question. See `docs/contracts/tags.md`.
- One file is saved or renamed at a time. Meanwhile nothing else on the page reads it, nor the others that wait for their turn.
- Rename files takes only files on the app's list of created files, unchanged since, and never a safety copy; names of the user's files stay.
- The videos of a folder that is not there stay in the list as they were last seen.
- Which formats hold which details is asked from `core.tags` (`stores`, for a long list `stores_by_name`), never decided here.

**Files:** `ui.py` the page, `saving.py` its part that saves, renames and sends, `notes.py` the offer after a crash, `names.py` and `windows.py` the three
windows, `table.py` the list, `panel.py`, `form.py`, `parts.py`, `pasted.py` what is seen; `logic.py`, `copies.py`, `edits.py`, `recovery.py`, `tidy.py`,
`rename.py`, `listing.py`, `work.py`, `plays.py` without a window; `background.py` small reads beside it.
