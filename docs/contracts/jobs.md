# Background jobs (`core/jobs.py`)

- `ctx.jobs.submit(title, tool, fn, on_done=..., on_failed=...) -> Job`, on the window's thread. `fn(job)` runs on its own thread.
  Say with `on_done` who gets the answer: a signal connected after `submit` can miss a job that is over at once. Or submit with `start=False`,
  connect, then `job.start()`.
- In `fn`: `job.report(percent, message)`, `job.log(text)` (no file names), `job.token` (pass it to everything that starts
  a program; `job.token.check()` in loops). Return the result; raise `MultitoolError` with a sentence for the user.
- `job.cancel()`; `job.state`: `Queued`, `Running`, `Done`, `Failed`, `Cancelled`. Signals `changed`, `finished(result)`,
  `failed(text)` arrive on the window's thread.
- Many files: `core.parallel.run_all(fn, items, workers=file_workers(), cancel=job.token)`: one failure never stops the rest;
  `NameOrder` keeps same-named results in list order; `Progress` adds up the parts. One video at a time by default, two at most.

- `submit(..., quiet=True)`: work nobody asked for (a new version is fetched). It stands in Activity and nowhere else: not in the bottom bar, no question when the window
  closes, no sign when it is done, and the computer may go to sleep over it. It never waits in line with videos (`heavy`). `jobs.at_work()`: the active ones without these.

`tool` is the page's title (shown in Activity). Closing the window asks when jobs run, then cancels them and waits.

**The log never names a file.** Do not put a path or a file name into `job.log(...)` or into a job's title, which stands before each of its lines; paths in tracebacks are taken out. An error
class whose sentence holds file names has `names_files = True` (`core/errors.py`): only its kind is logged, the page shows the rest.

**Starting a program:** ffmpeg and ffprobe with `core.proc` (`run`, `stream`), anything else with `core.hidden` (`run`, `popen`, `on_its_own` for
what goes on after the app ends). Never `subprocess`, `os.system` or `QProcess` directly: a black window could open on the user's screen, and
`tests/test_hidden.py` fails.
