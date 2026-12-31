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

**Since then** (30 December 2026; the old and the new code in turns, from the source, while the PC was also used for other things, so compare the two with each
other and not with the table above):

| What | v.0.9.2 | v.0.11.0 |
|---|---|---|
| Start, from the source | 604 | 522 |
| Light / dark | 299 | 208 |
| Light / dark with 200 videos in Convert | 746 | 573 |

**Start and opening** (31 December 2026, after v.0.11.0; old and new in turns, 7 to 12 runs each):

| What | v.0.11.0 | now | when |
|---|---|---|---|
| Start with a video until its first picture, from the source | 1120 | **690** | the PC nearly quiet, not in the same minutes |
| The same, packaged | 1340 | **800** | in turns, five other programs at work |
| The same, from the source | 1340 | **840** | in turns, five other programs at work |
| Handing the file to the open app, packaged | 160 | **45** | the PC nearly quiet, not in the same minutes |
| The same | 325 | **63** | in turns, five other programs at work |
| Start without a file, from the source | 525 | 492 | in turns, the PC nearly quiet |
| First video since the start, the Player's page open | 496 | about 400 | from the source, two comparisons put together |
| 100 packaged copies with `--queue` at once, until all have handed over | – | 0.9 s; 1.1 s if no copy ran | one run |
| A page under Extras, opened for the first time (it is built then) | 5–9 | 35 (31–77) | each page once |
| Memory with the Player's page open and empty | 104 MB | 151 MB | |

What it is made of, for a start with a video: the file is read while Qt loads (`core/early.py`); only the Player's page is built; the graphics driver
loads on the side; Qt opens the video before the window is shown (`MainWindow.open_before_shown`); the other pages and Settings wait for the first picture.
In the hand-over nothing slow is imported and Qt is not loaded at all. The 47 MB more are the graphics driver, which the first video needs anyway; it
is not loaded in the tray, nor while another page is open.

Settings is built after the window (v.0.11.0). A change between light and dark no longer lays every part out in Qt's plain look in between (v.0.10.0,
`theme._Aside`, `theme._lay_out`); what is left is Qt putting the style on about 4,000 parts.

## 2. Where the time goes

Largest first. The reasons marked "probably" come from reading the code, not from a measurement.

1. **Convert, clearing a long list:** two minutes without an answer for 2,000 videos, 1.2 s for 200 (one run). It grows with the square of the number.
   Probably because `_take_out` works out the whole page again (`_refresh`) after each single row.
2. **Convert, adding 2,000:** the window stays usable, but the last row is there only after 29 s, and each row costs about 0.3 MB; half of the memory
   is still held after clearing. Every video is a set of widgets of its own, also when it is out of sight.
3. **Image converter, adding 2,000:** the window stands still for some seconds, very differently from run to run. Probably because `_read` goes
   through all rows again for each picture that was read.
4. **First picture of a video opened with the app: was 1.1 s**, see "Start and opening" above. What is left: Python and Qt until the window's code is there
   (0.27 s), the window with the Player's page (0.15 s), Qt opening the video and its decoder (0.11 s), showing the window (0.1 s).
5. **Handing a file to the open app, packaged:** was 172 ms, see above.
6. **Light / dark:** a quarter of a second, more than twice that with 200 videos in Convert.
7. **After a video:** a paused one keeps 300 MB, and 140 MB stay when it is closed. Looked at closer (31 December 2026), nothing was changed: about half of a
   paused video's processor time is Qt's sound output, which goes on playing silence; without it 0.9 instead of 1.9 % (a busy moment). Taking it away and
   back with every pause could click or come late, and that cannot be heard in a hidden test. The memory that stays is the graphics driver's: giving Qt's
   player back frees none of it, giving the kept device back 10 MB, and that device is what keeps the window from standing still (`core/playback/card.py`).
8. **Which graphics-card encoders work** is found out once in each run of the app: 0.4 s per codec, 0.8 s in all, in the background when Convert opens. Keeping the answer
   between two runs would only show one option of Convert's 0.8 s sooner: a conversion has to try the encoder anyway. Not done.

Not a problem: other pages (under 10 ms), doing nothing (almost no processor time), the lists of the Library and the Player with 2,000 files.

## 3. What keeps it quick: rules

- **No event filter on the whole app** (`QApplication.installEventFilter`): it puts every event of every widget through Python, about 17,000 while the
  window is built (150 ms), and every mouse move after. Watch the one widget, or the one window: a filter on `widget.window().windowHandle()` sees each click
  in that window before any widget does (`core/timefield.py`). The Mac's open-file events are the one exception (`app/single.py`).
  `tests/test_open_files.py` looks for others.
- **`app/handover.py`, `app/focus.py`, `core/system.py`, `core/identity.py`, `core/__init__.py`:** nothing slow at the top (json, re, logging, pathlib, socket...).
- **Before the first picture nothing is built that is not seen.** What a page needs for its first use goes into `warm_up()` ([contracts/pages.md](contracts/pages.md)),
  on a thread.
- Pages under Extras are built when they are opened. Ask `window.tool_widget(id)`, not `window.tool_widgets`.

## 4. Measuring again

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
