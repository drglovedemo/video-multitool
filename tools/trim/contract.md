# Trim (`tools/trim/`)

**Makes** of the marked parts: a file each; one video of them all; or one video of everything else ("Cut out the marks"). `logic.wanted` says
which parts of the video that is. Separate files are cut exactly (picture made anew) or lossless; one video is always made anew
(`encode.make_parts`). "Fit under" gives a size in bytes: for each file, or for the one video.

**Offers** `accept_files(paths)`: opens the first video. Refuses while it saves; asks first when marked parts are not saved yet.

**Needs** `core.media` (`read`, `keyframes`), `core.playback` (`Player`, `Picture`), `core.strip.Frames`, `core.encode.make` for exact
cuts, `core.encode.make_parts` for one video, `core.encode.cut` for lossless ones, `core.encode.damage.stops_at`, `core.history`
(undo of the marks), `core.timefield` (times that are typed), `core.volume` (listening only; never in the file), `core.words`.

**Announces** its line in the bottom bar while it saves, or for what it waits (saving is a heavy job).

**Owns** the settings section `trim` (`how`: 'exact' or 'lossless') and the folder `Trimmed` in the output folder. Originals are
only read; marks are not kept when another video is opened.

**Rules**

- Parts never overlap, are at least a tenth of a second long, and stand in the order of the video.
- A lossless cut starts at the key frame at or before the mark. The page shows that start before anything is saved.
- One part that fails does not stop the others. One video of all is made without pieces too short for a single picture.
- A change of the marks is one step for Undo; one pull with the mouse is one step; a click only goes there. What is saved and how is not part of it.
- A typed time may be anywhere: the part goes there. It never moves another part; where one is, nothing changes and the page says so.
- A time that cannot be stays in its field with the reason, and nothing is saved until it is put right or left with Esc.
- Under a narrow part stands its number only; the part the video is in always has all of its words, its cross and its times.
- In half a download parts can only be marked up to where it ends.
