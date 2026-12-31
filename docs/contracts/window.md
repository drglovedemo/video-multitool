# The main window (`app/window.py`)

What others may use of it, so that they can add something without editing it. Pages do not use this: they have their `ctx` ([pages.md](pages.md)).

## A quiet line above the bottom bar: `window.strip`

For one line that can wait ("Version … is ready"). `app.parts.QuietStrip`:

- `window.strip.show_line(widget)`: a widget as wide as the window, as high as it wants to be. The one before it is deleted. It takes no focus.
- `window.strip.clear()`: it goes, and the page gets the room back. `window.strip.line`: the widget that is there, or None.
- Without a line it takes no room. Tab reaches its controls after Activity and before the bottom bar.
- There is one place: whoever fills it asks first whether `line` is None, or takes over on purpose. The updates
  fill it (`app.update.panel.RestartLine`), and only when it is free. So does the offer to move the app (`app.moving.panel.Line`); what became of a move
  is said there in any case.

## The order of the tabs

- A page has a **number** (its place in `tabs.pages` and in the stack) that never changes. Where it stands is `window.tabs.line`: the numbers of the pages in the
  bar from left to right, those in More last. `tabs.pages[n].section` says whether it stands in the bar (`VIDEO`) or under Extras (`EXTRAS`) now; its `button` is
  None under Extras. So never take "the third page" for `tabs.pages[2]`.
- The person changes it by pulling a tab (`app/tabdrag.py`), with a right-click on a tab or on a line of More and Extras, and with "Standard order" in
  Settings, Look. All of them end in one setting, `core.settings.TAB_ORDER`; the window follows it (`_use_order`), whoever sets it.
- The setting is None while the order is the standard one, else `{'bar': [ids], 'extras': [ids]}` with every page (`app/pageorder.py`). A new page
  stands behind the page that comes before it as standard; one that is gone is left out; what cannot be read counts as None.
- What goes by it: `bus.tools` ("Send to", and which page gets dropped files the open one does not take), Ctrl+1 to Ctrl+9 with tooltips and F1's list
  (`_number_pages`), `pages_in_order()`, the order the waiting pages are built in, the first page of a start without a last one.

## Files handed in from outside

| Call | What it does | Who calls it |
|---|---|---|
| `open_paths(paths, more=False)` | opens them in the Player; the first one plays at once (a setting), the window comes forward (a setting) | a double-click, "Open with", `run.pyw file` |
| `queue_paths(paths)` | **only adds them to the Player's queue.** What plays or is open, also paused, stays; no page changes; the window stays where it is, also in the tray. The bottom bar says how many were added. If the queue was empty, the first one stands ready, paused | `--queue` on the command line |
| `come_to(page)`, then `give_to(page, paths)` | shows that page in front, and gives it the files as if they were dropped there: it adds them, opens the first, or asks about what is not saved. The Player plays the first. A page that is not there, and files that are gone, are said in one sentence. While a question is open they wait for its answer | `--to trim` on the command line |

`queue_paths` calls the page's `queue_files(paths) -> str | None` (why not, or None): [pages.md](pages.md). How the files get to the running copy is not the
window's business: `app/handover.py` sends them, `app/single.py` receives them (`Incoming.ready(paths, more)`, `Incoming.queued(paths)`), `app/main.py` connects the two.

**On the command line** (`app/handover.py`, `files_in`; paths that are not there are left out, relative ones are completed):

- `"Video Multitool.exe" <paths>` (from source `pythonw run.pyw <paths>`): `open_paths`. A selection of several files, one copy each, comes as one.
- `"Video Multitool.exe" --queue <paths>` (`pythonw run.pyw --queue <paths>`): `queue_paths`, for files and folders. For the entry in Explorer's menu (`app/rightclick.py`), which starts
  one copy per file: all that come within half a second of each other are added together, in name order. If no copy runs, the app starts with the Player open
  and the files in its queue; the others, started at the same moment, wait for that one and hand theirs over.
- `"Video Multitool.exe" --to <page's id> <paths>` (`--to trim "film.mp4"`): `come_to` at once, `give_to` when no more have come for half a second. For the pages'
  entries in Explorer's menu. The word after `--to` is never taken for a file. In the message between the copies it is `"to": "trim"`; `Incoming.coming(page)` and
  `Incoming.sent(page, paths)` are its signals. A copy up to v.0.14.0 that is still running does not know the word and opens the files in the Player.

**Explorer's menu** (`app/rightclick.py`; without Qt): `entries()` what there is, `states()` and `state(entry=None)` 'off', 'on' or 'moved', `turn_on(label, entry=)`,
`turn_off(entry=)`, `write_again()`. Without `entry` they mean all of them: `turn_on(label)` writes everything that is on anew for this copy of the app (nothing on: the
queue), `turn_off()` removes everything. The setting `right_click_group`: True or False as it was chosen, at any number of entries; nothing chosen: one submenu from three
on. `order(specs)` alone decides the order, that of the app's tabs; `follow(settings)` writes the menu anew when that order (`ORDER`) changes.

**When the open copy does not answer** (`app/handover.py`, `app/frozen/`): it says "ok" from its window's own thread, within milliseconds, also while a video is made. A start that
hears nothing waits, with its message on the way, so a copy that was only busy still takes it, once. After 8 seconds, and only if its window then takes no message for another 4
(without a window to ask, and on a Mac: after 20 seconds in all; with one that reacts: after a minute), the person is asked. Until then, and while the question stands there, an answer ends it. Of many starts one asks (Windows;
on a Mac only the command line makes a second start); the others wait without Qt. After the yes the copy is ended as by a crash, and this start opens its own files. An update's helper that waited a minute in vain starts the app with
`--not-closed <number>`: it brings the open copy forward, or gives it another minute to finish, and then asks. A copy whose number cannot be asked for, because all its
lines are taken, is never ended.

## A start with files

`MainWindow(lazy=True, files=..., queue=...)`: the page the files go to is the first and only one before the window appears. `open_before_shown()` lets that
page open its file first (0.06 s to read it, 0.3 s in all, at most), so the window appears with the picture. The other pages follow after the first picture, or
after 3 s. What a page can do for this: `warm_up`, `expect_files`, `opening_first` ([pages.md](pages.md)).

## Pages come later, Settings too

- In a real start (`MainWindow(lazy=True)`) only the first page is built before the window is seen. The other pages follow one by one, then Settings.
  Those under Extras are built when somebody opens them or sends them files, so `window.tool_widgets` may never hold them: ask `window.tool_widget(id)`, which
  builds the page, or `window.takes_files(id)`, which does not.
- `window.settings_page` is always right to ask: it builds the page if it is not there yet. So do not ask for it before the window is shown, or from
  something that happens at every start: that costs a tenth of a second there. `window._settings_page is None` means that nobody needed it yet.
- `window.start_updates()`: the updates' work at the start, now or as soon as Settings is there.
- `window.restart_for_move()`: the app closes, and its copy in Programs starts (`app/moving`). `may_make_way()`, `make_way()`: a newer copy asks this one to close
  (`single.Incoming.may_leave`, `.leave`); `other_started(program)`: another copy was started and gave way to this one (`.came`).
- `tabs.clicked_again(index)`: the name of the page that is open was clicked again. Settings goes back to its overview.
