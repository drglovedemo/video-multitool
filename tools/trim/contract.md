# Trim (`tools/trim/`)

**Offers** `accept_files(paths)`: opens the first video. Refuses while it saves; asks first when marked parts are not saved yet.

**Needs** `core.media` (`read`, `keyframes`), `core.playback` (`Player`, `Picture`), `core.strip.Frames`, `core.encode.make` for exact
cuts, `core.encode.cut` for lossless ones, `core.words`.

**Announces** its line in the bottom bar while it saves.

**Owns** the settings section `trim` (`how`: 'exact' or 'lossless') and the folder `Trimmed` in the output folder. Originals are
only read; marks are not kept when another video is opened.

**Rules**

- Parts never overlap, are at least a tenth of a second long, and stand in the order of the video.
- A lossless cut starts at the key frame at or before the mark. The page shows that start before anything is saved.
- One part that fails does not stop the others.
