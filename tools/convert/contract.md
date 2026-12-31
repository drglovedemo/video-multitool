# Convert (`tools/convert/`)

**Offers** `accept_files(paths)`: videos and folders join the list, also while it works (they are then converted after the others,
with the same choices). Never refuses.

**Needs** `core.media.read`, `core.encode` (`presets`, `limits`, `make`, `engine`), `core.strip`, `core.parallel.file_workers`,
`core.words`.

**Announces** its line in the bottom bar while it works; "Send to" and Play of a finished row hand on the new file, else the original.

**The selection** (click, Shift, Ctrl, Ctrl+A): Convert, Send to, Play and Delete are about the selected videos; without one about all of
them, and Convert then leaves out what was made exactly like this already. A row's own buttons are always about that row. Under the list
`core.result` offers all results, or those of the selected rows.

**Undo** (Ctrl+Z, Ctrl+Y) brings back what was taken out or cleared, in its place; what still waited goes back into the queue at work. It
never touches a file.

**Owns** the settings section `convert` (`logic.DEFAULTS`) and the folder `Converted` in the output folder. Originals are only read.

**Next to the originals** (`beside.py`, off at first, remembered): each new video goes into the folder of its original instead of
`Converted`; the work itself still happens in the output folder. Never in place of anything: a taken name gets " (1)", also when
the new video has the same file type as its original. Before the work: does that folder take files, and has its drive room? If
it cannot be saved there at the end after all, it goes to `Converted`, and the row and the summary say so.

**Long lists** (`listing.py`): a video is plain data (`videos.Video`, no Qt); only the rows in sight are widgets (`rows.Row`), about ten,
which get other videos as the list scrolls. What needs work for a video (its frames, its expected size) is done when its row is seen. Whatever
changes many videos brings the page up to date once. `tests/test_list.py` counts that work.

**Rules**

- One failed video never stops the others; its row says what happened and offers what helps.
- A result that fails a check is never published (`core.encode.make`).
- The limits of other companies stand in `core/encode/limits.py` only.
- There is no "save to original" here: the original is never replaced.
