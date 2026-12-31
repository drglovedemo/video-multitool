# Join (`tools/join/`)

`ToolSpec`: `id='join'`, `order=80`, `section=VIDEO`, `output='Joined'`, `accepts=('video',)`.

**Offers**

- Clips in a row become one video, in the order shown (dragged, or moved with arrows; a clip may be in it twice). No layers,
  transitions or effects.
- `plan.decide(looks, size=None, may_copy=True) -> Decision`: pure. What happens, why (a sentence), and what changes for each clip:
  - `COPY`: pictures and sound are copied. Only when the files say exactly the same about both (size, turn, colours, steady frame rate,
    the encoder's own description) and each clip begins with a picture a player can start with.
  - `SOUND`: the pictures match and are copied; the sound is made anew once, because it differs, is missing somewhere, is Vorbis (two
    files of it never fit together exactly), or ends before the picture so that more than 0.03 s would be missing in all.
  - `CONVERT`: every clip is encoded once, in high quality, to one shape: the biggest picture of the way most of the time is turned (or
    the size that was chosen), the highest frame rate up to 60, black where the shape differs. H.264 in MP4; H.265 with HDR when all clips
    have the same kind of HDR, else normal colours.
- `work.join(looks, decision, guard, folder, name, ...) -> encode.Made`; `plan.ClipProblem` (`.number`, `.at`) names the clip that
  stopped it; `work.NotTheSame` when a copy did not come out identical: nothing is saved, and the page then offers to convert.

**Proof before the file gets its name.** A copy: every stored picture of the clips is in the result, bit for bit and in order. All: the
checks of `core.encode` (length, shape, sound, plays to the end), and for converted clips the exact number of pictures.

**Sound in step.** Converted, or made anew: each clip's sound is kept as samples and cut, or filled up with silence, to exactly the length of
its pictures; the whole is encoded once. Copied: stored pieces of sound cannot be cut, so at a join up to one piece (AAC 21 ms, AC-3 32 ms)
of the clip before is left out, and what is over is carried on. `plan.sound_ends` keeps that account by what is really stored at each clip's
end, not by the length a file states, so it also holds for players that only play piece after piece: they are off by half a piece and at
most 0.03 s of missing sound. Not looked for: holes in the middle of a clip's sound; players that follow the stored times play those right.
Sound that goes on after a picture is kept, with the last picture standing.

**Left out:** subtitles, chapters, titles, the place a video was taken. Of clips with different numbers of sound tracks only the main one.

**Needs** `core.encode` (`check`, `run`, `picture`, `codecs`, `damage`, `cut.container_for`, `plan.counted_from_start`), `core.media`, `core.strip`.

**Keeps** its list (the clips in their order, and the chosen picture size) in the settings section `join`, and puts it back when the page
is first shown or a file is added. A clip whose file is gone stays in the list and says so. A crash's offer (`leftover.py`) takes the place
of that when it is about the same list. **Undo/Redo** (`core/history.py`): adding, taking out, clearing, moving.

**Announces** its line in the bottom bar (`ctx.bus.status`) while it works. **Owns** the folder `Joined` in the output folder.

**Rule** Says which clips are encoded and why before the work starts.
