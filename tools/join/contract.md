# Join (`tools/join/`)

`ToolSpec`: `id='join'`, `order=80`, `section=VIDEO`, `output='Joined'`, `accepts=('video',)`.

**Offers**

- Clips in a row become one video, in the order shown (dragged, or moved with arrows; a clip may be in it twice). No layers,
  transitions or effects.
- `plan.decide(looks, size=None, may_copy=True) -> Decision`: pure. What happens, why (a sentence), and what changes for each clip:
  - `COPY`: pictures and sound are copied. Only when the files say exactly the same about both (size, turn, colours, steady frame rate,
    the encoder's own description) and each clip begins with a picture a player can start with.
  - `SOUND`: the pictures match and are copied; the sound differs or is missing somewhere, so it is made anew once.
  - `CONVERT`: every clip is encoded once, in high quality, to one shape: the biggest picture of the way most of the time is turned (or
    the size that was chosen), the highest frame rate up to 60, black where the shape differs. H.264 in MP4; H.265 with HDR when all clips
    have the same kind of HDR, else normal colours.
- `work.join(looks, decision, guard, folder, name, ...) -> encode.Made`; `plan.ClipProblem` (`.number`, `.at`) names the clip that
  stopped it; `work.NotTheSame` when a copy did not come out identical: nothing is saved, and the page then offers to convert.

**Proof before the file gets its name.** A copy: every stored picture of the clips is in the result, bit for bit and in order. All: the
checks of `core.encode` (length, shape, sound, plays to the end), and for converted clips the exact number of pictures.

**Sound in step.** Converted: each clip's sound is kept as samples and cut, or filled up with silence, to exactly the length of its pictures;
the whole is encoded once. Copied: stored pieces of sound cannot be cut, so at a join up to one piece (AAC 21 ms) of the clip before is left
out; what is over is carried on and never adds up. Sound that goes on after a picture is kept, with the last picture standing.

**Left out:** subtitles, chapters, titles, the place a video was taken. Of clips with different numbers of sound tracks only the main one.

**Needs** `core.encode` (`check`, `run`, `picture`, `codecs`, `damage`, `cut.container_for`, `plan.counted_from_start`), `core.media`, `core.strip`.

**Announces** its line in the bottom bar (`ctx.bus.status`) while it works. **Owns** the folder `Joined` in the output folder. It keeps no
settings: the picture size belongs to one list of clips.

**Rule** Says which clips are encoded and why before the work starts.
