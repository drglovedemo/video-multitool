# File safety (`core/safety.py`, no Qt)

- `current_guard() -> OutputGuard` for the output folder in use; pages get it as `ctx.guard()`. Ask for it when a job starts and
  keep that one for the whole job.
- `guard.workspace(output)`: a hidden temporary folder; work happens there. Gone afterwards, also after a crash (swept later).
- `guard.finalize(temp, guard.folder(output), name, source=..., kind=...)`: gives a finished file its name. A taken name gets
  " (1)": nothing is ever replaced.
- `guard.check_room(bytes)`: raises `FileProblem` when the drive has too little room for the job (`encode.make` calls it).
- `guard.replace_original(...)`, `publish_beside(...)`: exist for later pages. **No page may use them until the app can prove that
  picture and sound are unchanged.**

`output` is the page's `ToolSpec.output`. **Owns** the list of created files (`.videomultitool-manifest.json`) in the output
folder. The list holds names, because overwrite protection needs it; the log never does.
