# GIFs & frames (`tools/gifs/`)

`ToolSpec`: `id='gifs'`, `order=40`, `section=VIDEO`, `output='GIFs and frames'`, `accepts=('video',)`.

**Offers** `accept_files(paths)`: opens the first video. Refuses while something is made. From a marked part (or the whole video;
the first 5 s for an animation):

- A GIF or an animated WebP: size, frames per second, forever or once, "fit under X MB" (at most 2 minutes).
- Pictures (stills) as PNG or JPG: the frame shown now, or one every N seconds (at most 500).
- A picture sheet as PNG or JPG: up to 8 × 10 frames with their times, in the app's fonts.

**Needs** `core.media`, `core.frames`, `core.encode` (`run`, `picture`, `engine`, `progress`, `damage`, `problems`, `checks`),
`core.playback`, `core.strip`, `core.parallel`, `core.history` (undo of the marks), `core.timefield` (times that are typed), `core.volume` (listening only).

**Announces** its line in the bottom bar (`ctx.bus.status`) while it works, or for what it waits: an animation is a heavy job, a few pictures are not.

**Owns** its settings section `gifs` and the folder `GIFs and frames` in the output folder. Several stills go into a new folder
of their own inside it. Originals are only read.

**Rules**

- A frame in any result is the one the video shows at that moment: exact for stills, and for each picture of an animation.
- An animation is read back before it is published: its size, frame count and length must be what was asked for.
- A file over the wanted size is never published. When the size would not look acceptable (under 240 px on the longer side or
  under 10 pictures a second), the page says what would work.
- GIF rates are only those that are a whole number of hundredths of a second per picture.
- A file that is cut off gives an error, never its last frame as a later moment.
- In half a download the video is as long as there is something to see (`logic.ends_at`).
- A stopped or failed job leaves nothing behind.
- A typed time that cannot be stays in its field with the reason, and nothing is made until it is put right or left with Esc.
