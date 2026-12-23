# File safety (`core/safety.py`, no Qt)

- `current_guard() -> OutputGuard` for the output folder in use; pages get it as `ctx.guard(root)`. Call it **inside the job**, with
  `root = safety.output_folder()` taken when the job starts, and keep that one for the whole job: looking at a network drive that
  is off takes 20 seconds, and the window must not wait for it.
- `output_folder() -> Path`: the chosen folder without touching the drive; the window uses only this. It is never inside the app's
  own folder, which an update replaces whole (and an update refuses a folder with files that are not the app's).
- `guard.workspace(output)`: a hidden temporary folder; work happens there. Gone afterwards, also after a crash (swept later).
- `guard.finalize(temp, guard.folder(output), name, source=..., kind=...)`: gives a finished file its name. A taken name gets
  " (1)": nothing is ever replaced. A long name is shortened where Windows' limit for whole paths asks for it.
- `guard.check_room(bytes, place=None)`: raises `FileProblem` when the drive (of the output folder, or of `place`) has too little
  room for the job (`encode.make` calls it).
- `guard.publish_beside(temp, original, name, kind=...)`: a new file in the folder of one of the user's files, for Convert's "Save
  next to the originals". Same naming as `finalize`, never in place of anything. On another drive it is copied under a hidden name
  first (swept after a crash) and gets its name when it is whole. It stands in the change log, not in the list of created files.
- `guard.check_beside(original)`: raises `FileProblem` when that folder takes no new files; ask before long work.
- `guard.replace_original(...)`: exists for later pages. **No page may use it until the app can prove that picture and sound are
  unchanged.**

`output` is the page's `ToolSpec.output`. **Owns** the list of created files (`.videomultitool-manifest.json`) in the output
folder. The list holds names, because overwrite protection needs it; the log never does.
