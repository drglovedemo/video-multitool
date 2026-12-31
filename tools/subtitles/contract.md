# Subtitles (`tools/subtitles/`)

**Offers** `accept_files(paths)`: one video, and subtitle files (SRT, VTT, ASS/SSA) for it; files that lie beside the video are on the list by themselves (`core.subtitles.files`). Three things to do with them:

- **Optional** (`put`): the video with the file as a track that can be switched on and off. Picture and sound are copied, not converted.
- **Always visible** (`burn`): the words become part of the picture. The video is converted (MP4, H.264, normal colours).
- **As a file** (`take`): a track of the video as an SRT, VTT or (when it is one) ASS file.

**Write from speech** turns what is said in the video into lines, with Whisper, on this computer. **By hand**: lines
or a title typed into the list. **Correcting**: every text can be changed line by line: other words, typed times, earlier or later, new
lines, divided, deleted, and each step taken back. **Playing**: the video with its words, all of it or one line.

**Needs** `core.subtitles` (reading and writing the files, old encodings, files beside a video), `core.unfinished` (lines for the case of
a crash), `core.playback` (`Player`, `Picture`), `core.encode` (`make` with `filters` for burning in; `run`, `check` for putting in), `core.media`, `core.frames`,
`core.playback.errands` (the still picture, in the background), `core.proc` (whisper.cpp's programs), `core.volume` (listening only).

**Announces** its line in the bottom bar while it works. **Owns** the settings section `subtitles`, the folder `Subtitles` in the
output folder, the fonts in `tools/subtitles/fonts`, and the folder `speech` beside settings.json (Whisper, once it was fetched).

| File | What it does |
|---|---|
| `languages.py` | language codes, also from a file name |
| `fonts.py`, `fonts/` | which font has which letters; copies for ffmpeg that all state the same height |
| `drawn.py` | the ASS text and the filter for burning in: look, size, place, a font for every run of letters |
| `maker.py` | the work: `take`, `save`, `put`, `burn`, and `still` for the page |
| `edit.py` | correcting lines: other words, times, new lines, dividing, deleting. No Qt |
| `recovery.py`, `offer.py` | lines that are in no file yet, written down for the case of a crash (no Qt); the row that offers them at the next start |
| `engine.py` | which files Whisper needs, fetching them after a yes, checking, trying out, removing. No Qt |
| `extra.py` | Whisper's row in the setup window (`core.toolkit.Extra`): the normal model, fetched by `engine.py`. One download at a time |
| `speech.py`, `heard.py` | from the video's sound to lines: the programs; and, without any program, which word was said when |
| `speech_window.py`, `correcting.py` | the window that asks before anything is fetched; the controls under the lines |
| `ui.py`, `entries.py` | the page and the list of subtitles |
| `table.py`, `lines.py` | the list of the lines: choosing, typing into it, a new line; its model, and the still |
| `stage.py`, `transport.py`, `linebar.py` | the still with the playing video over it; the row under it; the bar with all lines |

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

- Half a download still names its whole length. The page and the result say where it really ends (`maker.ends`), and lines after that are
  left out. Burning in refuses such a file.
- Files that come while the page works are refused at once, in the bottom bar and on the page, for 6 seconds or until the work ends.

**Rules for correcting and playing**

- Ctrl+O opens another video, Ctrl+S does what the large button does. Neither does anything while the page works.
- The list chooses rows as blocks and reads the choice from its ranges. Row by row, or with `selectedRows`, a whole film takes seconds.
- A new line is only in the list until its words are there (`LineTable.fresh`): nothing without words can be saved.
- What is half typed counts as soon as anything else happens to the lines (`LineTable.finish`).
- Lines in no file yet are written down 0.7 s after a change, beside the settings, on this computer only. They are only offered at the
  next start, and are gone once saved, taken back, refused or given up. A video that is not there keeps the offer.
- The still shows exactly what is burned in. While the video plays, its words are the player's, in the player's look; when it stops, the
  still takes over again. The player is opened at the first play, never for correcting alone.

**Rules for speech**

- Nothing is fetched before the person presses the button that names the size. No video, sound or word ever leaves the computer: the
  only requests are for the files `engine.py` lists, with fixed versions, sizes and SHA-256.
- Fetched files go into a hidden folder, are checked and tried out there, and only then take their place. Stopped or broken: nothing stays.
- whisper.cpp runs as its own hidden programs below normal priority, on the processor only, with at most six threads, so Stop really ends it.
- Times come from the silence detector, words from Whisper. Whisper's own times drift by seconds around pauses; the detector's do not.
  Whisper hears only the stretches where somebody speaks, packed into pieces of at most 28 s, so it has no silence to invent words for.
- Whisper sometimes stops in the middle of a piece. A stretch of speech with next to no words shows it: that piece is heard again in two parts.
- A row has at most 42 letters, a line two rows and six seconds. A line ends with a sentence or a pause of 0.7 s.
- Of several sound tracks the person chooses one; the one the file marks is suggested. The chosen one is also heard when the page plays.
- Burning in and listening are `heavy` jobs: they wait while another page makes a video, and the page says for which. Copying is not.
- What the computer wrote is marked "By computer, check it" until the video is closed.
- Corrections change no file. They are in the page until the lines are put in, burned in or saved; closing asks. A corrected ASS file loses
  its colours and places, and the page says so.
- Mac: whisper.cpp offers no ready programs, so `packager/whisper_mac.py` builds them into `tools/subtitles/mac` (not in git) before the
  app is packaged. Without them the window says that this copy cannot write from speech.
- The real model is tested apart: `python -m pytest --online -s tools/subtitles/tests/test_real_speech.py` (190 MB).
