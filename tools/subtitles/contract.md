# Subtitles (`tools/subtitles/`)

**Offers** `accept_files(paths)`: one video, and subtitle files (SRT, VTT, ASS/SSA) for it. Three things to do with them:

- **Put in**: the video with the file as a track that can be switched on and off. Picture and sound are copied, not converted.
- **Burn in**: the words become part of the picture. The video is converted (MP4, H.264, normal colours).
- **Take out**: a track of the video as an SRT, VTT or (when it is one) ASS file.

**Write from speech** turns what is said in the video into lines, with Whisper, on this computer. **Correcting**: every text in the
list can be changed line by line: other words, earlier or later, divided, deleted, and each step taken back.

**Needs** `core.encode` (`make` with `filters` for burning in; `run`, `check` for putting in), `core.media`, `core.frames`,
`core.playback.errands` (the still picture, in the background), `core.proc` (whisper.cpp's programs).

**Announces** its line in the bottom bar while it works. **Owns** the settings section `subtitles`, the folder `Subtitles` in the
output folder, the fonts in `tools/subtitles/fonts`, and the folder `speech` beside settings.json (Whisper, once it was fetched).

| File | What it does |
|---|---|
| `cues.py` | reads and writes SRT, VTT and ASS. No Qt, no ffmpeg |
| `letters.py`, `languages.py` | the likely old encoding of a file; language codes, also from a file name |
| `fonts.py`, `fonts/` | which font has which letters; copies for ffmpeg that all state the same height |
| `drawn.py` | the ASS text and the filter for burning in: look, size, place, a font for every run of letters |
| `maker.py` | the work: `take`, `save`, `put`, `burn`, and `still` for the page |
| `edit.py` | correcting lines: other words, times, dividing, deleting. No Qt |
| `engine.py` | which files Whisper needs, fetching them after a yes, checking, trying out, removing. No Qt |
| `extra.py` | Whisper's row in the setup window (`core.toolkit.Extra`): the normal model, fetched by `engine.py`. One download at a time |
| `speech.py`, `heard.py` | from the video's sound to lines: the programs; and, without any program, which word was said when |
| `speech_window.py`, `correcting.py` | the window that asks before anything is fetched; the controls under the lines |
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

**Rules for speech**

- Nothing is fetched before the person presses the button that names the size. No video, sound or word ever leaves the computer: the
  only requests are for the files `engine.py` lists, with fixed versions, sizes and SHA-256.
- Fetched files go into a hidden folder, are checked and tried out there, and only then take their place. Stopped or broken: nothing stays.
- whisper.cpp runs as its own hidden programs below normal priority, on the processor only, with at most six threads, so Stop really ends it.
- Times come from the silence detector, words from Whisper. Whisper's own times drift by seconds around pauses; the detector's do not.
  Whisper hears only the stretches where somebody speaks, packed into pieces of at most 28 s, so it has no silence to invent words for.
- Whisper sometimes stops in the middle of a piece. A stretch of speech with next to no words shows it: that piece is heard again in two parts.
- A row has at most 42 letters, a line two rows and six seconds. A line ends with a sentence or a pause of 0.7 s.
- What the computer wrote is marked "Written by the computer, check it" until the video is closed.
- Corrections change no file. They are in the page until the lines are put in, burned in or saved; closing asks. A corrected ASS file loses
  its colours and places, and the page says so.
- Mac: whisper.cpp offers no ready programs, so `packager/whisper_mac.py` builds them into `tools/subtitles/mac` (not in git) before the
  app is packaged. Without them the window says that this copy cannot write from speech.
- The real model is tested apart: `python -m pytest --online -s tools/subtitles/tests/test_real_speech.py` (190 MB).
