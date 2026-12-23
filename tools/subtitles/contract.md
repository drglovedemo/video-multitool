# Subtitles (`tools/subtitles/`)

**Offers** `accept_files(paths)`: one video, and subtitle files (SRT, VTT, ASS/SSA) for it. Three things to do with them:

- **Put in**: the video with the file as a track that can be switched on and off. Picture and sound are copied, not converted.
- **Burn in**: the words become part of the picture. The video is converted (MP4, H.264, normal colours).
- **Take out**: a track of the video as an SRT, VTT or (when it is one) ASS file.

Not here yet: an editor for times and words, and subtitles from speech.

**Needs** `core.encode` (`make` with `filters` for burning in; `run`, `check` for putting in), `core.media`, `core.frames`,
`core.playback.errands` (the still picture, in the background).

**Announces** its line in the bottom bar while it works. **Owns** the settings section `subtitles`, the folder `Subtitles` in the
output folder, and the fonts in `tools/subtitles/fonts`.

| File | What it does |
|---|---|
| `cues.py` | reads and writes SRT, VTT and ASS. No Qt, no ffmpeg |
| `letters.py`, `languages.py` | the likely old encoding of a file; language codes, also from a file name |
| `fonts.py`, `fonts/` | which font has which letters; copies for ffmpeg that all state the same height |
| `drawn.py` | the ASS text and the filter for burning in: look, size, place, a font for every run of letters |
| `maker.py` | the work: `take`, `save`, `put`, `burn`, and `still` for the page |
| `ui.py`, `entries.py`, `lines.py`, `controls.py` | the page, the list of subtitles, their lines and the picture, two small controls |

**Rules**

- Text files are read as UTF-8 (or UTF-16 with its mark), else in the likely old encoding. The page says which and lets you change it.
- Every file is read into `Cue`s and written anew, by one reader and one writer; ASS keeps its own text and look.
- Subtitles made of pictures cannot become text. The page says so and does not offer them.
- Burned-in words use only the fonts in `fonts/` (SIL Open Font License) and fonts the video itself carries. Never a font of the
  computer: its licence is unknown, and the result would differ from one computer to the next. Each run of letters names its font, whatever the style says.
  Letters no font has are named before anything is made.
- The still on the page is drawn by the same filter, from the same file, as the video.
- Putting in is checked before it is published: picture and sound are the source's bit for bit (or play through without a fault when the
  kind of file changes), and the words are read back and compared, times included.
- The new track is the one players show. The kind of file stays (MP4, MOV, MKV, WebM); anything else becomes MKV.
- MP4 and MOV cannot hold two texts at once: such lines are joined for the time they share. Curly braces become round ones and a
  backslash a slash outside MKV, since ffmpeg takes them for commands.
- Fonts a video carries are written under names of the app's own, never under the name the video states.
- In upright videos the words stand a fifth above the edge, where apps do not cover them.
- The packager must ship `tools/subtitles/fonts`. Without it nothing can be burned in.
