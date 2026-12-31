# The main window (`app/window.py`)

What others may use of it, so that they can add something without editing it. Pages do not use this: they have their `ctx` ([pages.md](pages.md)).

## A quiet line above the bottom bar: `window.strip`

For one line that can wait ("Restart to finish the update"). `app.parts.QuietStrip`:

- `window.strip.show_line(widget)`: a widget as wide as the window, as high as it wants to be. The one before it is deleted. It takes no focus.
- `window.strip.clear()`: it goes, and the page gets the room back. `window.strip.line`: the widget that is there, or None.
- Without a line it takes no room. Tab reaches its controls after Activity and before the bottom bar.
- There is one place: whoever fills it asks first whether `line` is None, or takes over on purpose. The updates
  fill it (`app.update.panel.RestartLine`), and only when it is free.

## Files handed in from outside

| Call | What it does | Who calls it |
|---|---|---|
| `open_paths(paths, more=False)` | opens them in the Player; the first one plays at once (a setting), the window comes forward (a setting) | a double-click, "Open with", `run.pyw file` |
| `queue_paths(paths)` | **only adds them to the Player's queue.** What plays or is open, also paused, stays; no page changes; the window stays where it is, also in the tray. The bottom bar says how many were added. If the queue was empty, the first one stands ready, paused | nobody yet (an entry in Explorer's menu) |

`queue_paths` calls the page's `queue_files(paths) -> str | None` (why not, or None): [pages.md](pages.md). How the files get to the running copy is not the
window's business: `app/handover.py` sends them, `app/single.py` receives them (`Incoming.ready(paths, more)`), `app/main.py` connects the two.

## Settings comes later

- In a real start (`MainWindow(lazy=True)`) only the first page is built before the window is seen. The other pages follow one by one, then Settings.
- `window.settings_page` is always right to ask: it builds the page if it is not there yet. So do not ask for it before the window is shown, or from
  something that happens at every start: that costs a tenth of a second there. `window._settings_page is None` means that nobody needed it yet.
- `window.start_updates()`: the updates' work at the start, now or as soon as Settings is there.
- `tabs.clicked_again(index)`: the name of the page that is open was clicked again. Settings goes back to its overview.
