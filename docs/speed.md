# Speed: what was measured, and with what

The base for making the app faster: how version 0.9.2 behaves (the same as 0.9.0 in everything timed here). All numbers with their spread are in
`perf/results-windows.json`. Measured on 30 December 2026 on a Windows PC with 24 processors (8 fast cores, 8 slow ones), 32 GB and a fast
disk. Nothing else was at work, but the PC was not locked away: small differences (under a tenth) say nothing.

## 1. The numbers (median; ms unless it says otherwise)

| What | This app | Spread | Sister app |
|---|---|---|---|
| Start, packaged, until the window is there | 536 | 522–570 | 502 |
| Start, from the source | 551 | 547–562 | 517 |
| Start of a new copy, from the disk, past the virus scanner | 1040 | 984–1061 | 963 |
| Start with a video until its first picture, packaged (sister app: first sound of a song) | 1100 | 1060–1200 | 620 |
| Video opened while the app is open, until its first picture | 257 | 208–294 | |
| The same, the first video since the start (one run) | 368 | | |
| Handing the file to the open app, packaged | 172 | 155–290 | 36 |
| Another page | 4–7 | 3–8 | |
| Light / dark | 237 | 235–247 | |
| Light / dark with 200 videos in Convert | 565 | 538–578 | |

| 2,000 files | in the list | all read | longest standstill | clearing | memory before → with them |
|---|---|---|---|---|---|
| Convert | 29 s | 35 s | 0.11 s | **124 s, the window stands still all that time** | 104 → 752 MB |
| Library | 0.1 s | 30 s | 0.13 s | 0.04 s | 107 → 126 MB |
| Player (reads only the rows in sight) | 0.1 s | – | 0.14 s | 0.07 s | 106 → 247 MB |
| Image converter | 0.2 s | 12 s | **4.6 s** (0.4–6.2) | 0.03 s | 107 → 121 MB |

| Doing nothing | Part of one processor | Memory |
|---|---|---|
| Window open, empty | 0.04 % | 104 MB |
| Video paused | 1.0 % | 402 MB |
| Put away as in the tray, with the paused video | 1.2 % | 402 MB |
| Put away, empty again | 0.12 % | 246 MB |
| For comparison: a video of 1920x1080 plays | 36 % | 402 MB |

**Since then: v.0.12.0** (31 December 2026, the same PC, other small programs at work; start, light and dark with nothing else running). The tables above stay as the base.

| What | v.0.9.2 | v.0.12.0 |
|---|---|---|
| Start, from the source | 551 | 467 (v.0.11.0 in turns with it: 462) |
| Start with a video until its first picture, from the source | | 1020 (v.0.11.0: 1000) |
| Light / dark | 237 | 117 |
| Light / dark with 200 videos in Convert | 565 | 132 |

| 2,000 files, v.0.12.0 | in the list | all read | longest standstill | clearing | memory before → with them |
|---|---|---|---|---|---|
| Convert | 0.16 s | 32 s | 0.04 s | 0.04 s | 105 → 152 MB |
| Library | 0.4 s | 32 s | 0.12 s | 0.06 s | 107 → 128 MB |
| Player (the rows in sight; the lengths of the others follow quietly) | 0.1 s | 1.6 s | 0.20 s (0.15–0.25) | 0.11 s | 106 → 247 MB |
| Image converter | 0.8 s | 1.7 s | 0.06 s | 0.05 s | 107 → 122 MB |

What made the difference: Convert's rows are widgets only while they are in sight, and what changes many of them brings the page up to date once. The Image converter collects
what was read for a tenth of a second. Settings is built after the window. A change between light and dark no longer lays every part out in Qt's plain look in between
(`theme._Aside`, `theme._lay_out`). The Player's sound with the equalizer on costs the same as before (about 6 % of one processor), with a limiter that looks ahead.

## 2. Where the time goes

What is left after v.0.12.0, largest first (long lists in Convert and the Image converter stood here before). The reasons marked "probably" come from reading the code, not from a measurement.

1. **First picture of a video opened with the app: 1.1 s.** The window is there after 0.67 s. The file is looked for and read only then (0.1 s), Qt's
   player is loaded after that, and from there to the first picture it takes another 0.3 s, while the other pages are still being built. The sister app
   warms its ffmpeg up at the very start and builds its other pages only after the first sound.
2. **Handing a file to the open app, packaged:** 172 ms against 36 ms. The sister app does this before Python's larger parts are loaded.
3. **After a video:** a paused one keeps 300 MB, and 140 MB stay when it is closed.

Not a problem: other pages (under 10 ms), doing nothing (almost no processor time), light and dark, lists of 2,000 files.

## 3. Measuring again

Windows only, except `design/smooth.py`. Run them one at a time with nothing else at work; `--save` puts the numbers into the results file.

```
.venv\Scripts\python perf\cold_start.py --cold 5 . "dist\Video Multitool\Video Multitool.exe"     starts: this source and a packaged app
.venv\Scripts\python perf\warm_open.py                                                             a file handed to the open app
.venv\Scripts\python perf\open_timing\drive.py                                                     opening a video, step by step
.venv\Scripts\python perf\in_use.py                                                                pages, light and dark
.venv\Scripts\python perf\bench.py --only library,player,images                                    2,000 files (Convert alone takes 8 minutes)
.venv\Scripts\python perf\idle_cpu.py                                                              doing nothing, and memory
.venv\Scripts\python design\smooth.py                                                              how even the movements are
```

Several apps or copies on one command line take turns, so that a busy moment hits all alike: that is how to compare before and after.
`cold_start.py` also takes a sister app's folder or program. After a slow start of a real copy, `startup-times.log` beside the settings has the steps.

- **Nothing is seen or heard.** The apps run on a desktop of their own that no screen shows, with the volume at 0 and muted, and with throw-away
  settings. `design/silent.py` swallows Windows' own sounds; a tool that measures inside the app fails if the app asked for one.
- **As quick as in real use.** Windows gives a program without a visible window only the slow cores: everything took 1.5 to 3 times as long.
  `packager/share.py` (`as_in_front`) asks for what a real window gets. A measurement without it is worth nothing.
- **"In the tray" is the window put away by hand:** the invisible desktop has no tray.
- **"From the disk"** is a copy written past Windows' memory for files. Really the first start after switching the PC on, with nothing of Windows
  loaded either, was not measured.
- Only made-up files are used. They are small, so "all read" says how the app copes with many files, not with large ones.
