# Contracts

What each part offers, what it needs, what it announces and which data it owns. Code may change freely behind a contract;
changing a contract means checking everyone who uses it (`grep` the names) in the same commit.

| Shared part | File |
|---|---|
| Pages: how one is added, what it may use | [pages.md](pages.md) |
| Parts all pages share: files coming in, long lists, after saving, empty pages, undo | [page-parts.md](page-parts.md) |
| Reading media files | [media.md](media.md) |
| Making video files | [encode.md](encode.md) |
| Frames and frame strips | [frames.md](frames.md) |
| Playback | [playback.md](playback.md) |
| File safety and output | [safety.md](safety.md) |
| Details inside video files | [tags.md](tags.md) |
| Background jobs | [jobs.md](jobs.md) |
| Settings: its sections, a new row, what the window uses | [settings.md](settings.md) |
| The main window: a line above the bottom bar, files from outside, when Settings is built | [window.md](window.md) |

Each page has its own contract in its folder: `tools/<id>/contract.md`. Folders that hold only a contract are pages that are
planned but not built; the app does not show them.

Rules for all parts:

- Pages never import each other. Everything shared is in `core/`. `core/` never imports from `tools/` or `app/`.
- Work code has no Qt. Qt code never waits for a program or a slow disk: that happens in a job or a thread.
- Every program is started through `core.hidden`; ffmpeg and ffprobe through `core.proc`, with the job's `CancelToken`.
- Files are written only through `OutputGuard`. Source files are only ever read.
- Every text people read stands in a `texts.py` with its Spanish twin `texts_es_mx.py`. Logs contain no file names.
