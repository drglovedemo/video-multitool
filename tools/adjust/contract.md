# Adjust (`tools/adjust/`)

`ToolSpec`: `id='adjust'`, `order=70`, `section=VIDEO`, `output='Adjusted'`, `accepts=('video',)`.

**Offers**

- One video: turn (0, 90, 180, 270), mirror (left and right change places), crop (dragged on the picture, any shape or a fixed one), resize (short side, never
  bigger), speed (0.25× to 4×, the sound keeps its pitch), and the sound: as it is, louder or quieter, evened out to a usual
  loudness, none, another file's sound, or music under its own sound.
- A live picture of the result. While it stands still it is one frame made by ffmpeg with the filters of the saved file; while
  it plays it is the player's picture, turned and cropped the same way.
- Several changes are made in one ffmpeg run from the original, never one after the other. When only the sound changes, the
  picture is copied as it is.
- A turn alone, in MP4 and MOV, is a mark in the file (`logic.marked`): the picture is copied. "Old player? Convert it instead" is
  there for players that do not follow the mark. A file whose own mark also mirrors is always made anew.
- Undo and redo (`core.history`): each change is one step, a drag and a volume being moved count once.
- The result is MP4, MOV, MKV or WebM as the source was, else MP4; H.264, H.265 when the source is (VP9 in WebM). H.265 and VP9 with
  more than 8 bits keep HDR; else it is made normal when the picture is encoded. The page says which before saving. Text subtitles, chapters and the title are kept, their times following the speed. The place where it was taken is
  left out.
- Every result is read back and decoded before it gets its name. Nothing is replaced; sources are only read.

**Rules**

- The order is turn, mirror, crop, resize. A crop is kept in the pixels of the picture as it is seen, after turning (the way
  `Clip.video.width/height` count), so turning afterwards keeps the same things in the frame.
- Music: `save.listen` finds how loud both sounds are; `logic.music_gain` turns that and the slider into one gain, used for what is heard
  and for what is saved. The middle of the slider is 12 dB under the video's own sound (alone: -16 LUFS). It repeats, fades out at the end,
  and a limiter keeps the sum below the top.
- The page plays the music as loud as it is saved (`logic.played_volumes`). A player can only make a sound quieter, so a quiet song is
  played from a louder copy in a temporary folder (`save.louder_copy`). A video with one sound channel is heard 3 dB more quietly than saved, with
  the right balance.
- Unsaved changes are asked about after the dropped file was read, so never for one that cannot be used.
- The volume beside the play buttons (`core.volume`) is for listening and never in the file; "Louder or quieter" and the music slider are. Both players
  follow it, multiplied with what `_hear` sets. A sound made louder is heard so as far as that volume leaves room; at 100 % not at all.
- A replacing sound plays at its own speed; it is cut at the picture's end or followed by silence.

**Needs** `core.media`, `core.frames`, `core.strip`, `core.playback` (with its `errands`), `core.safety`, `core.jobs`, and from
`core.encode`: `check`, `run`, `Settings`, `picture`, `tracks`, `codecs`, `plan.counted_from_start`, `damage`, `progress`,
`problems`. A save that encodes the picture is a heavy job: it waits for other videos being made and says for which.
One that copies it (`logic.copied`) starts at once; if the copy fails, it waits for its turn before it encodes.

**Announces** its line in the bottom bar (`ctx.bus.status`, `adjust`) while it saves. **Owns** the folder `Adjusted` in the output
folder. It keeps no settings: every video starts unchanged.

How a page is built and what the window calls: `docs/contracts/pages.md`.
