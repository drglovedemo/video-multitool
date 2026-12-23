# Colour palette (`tools/palette/`)

`ToolSpec`: `id='palette'`, `order=40`, `section=EXTRAS`, `output='Palettes'`, `accepts=('image','video')`.

**Offers** The main colours of a picture or of a video frame (2 to 10), as swatches: a click copies the hex code, one
button copies all. Saved on request as a PNG (the picture with its colours) or as text.

**Needs** `core.frames.still`, `core.media`, `core.safety`; Pillow. HEIC photos are read when `pillow-heif` is installed.

**Takes** dropped or handed files through `accept_files(paths)`: the first picture or video of them.

**Owns** the settings section `palette` (`ui.DEFAULTS`) and the folder `Palettes`.

**Files** `colours.py` picking the colours (no Qt), `source.py` opening a picture or frame, `save.py` the PNG and text,
`background.py` the reading thread, `look.py` picture, swatches and state line, `ui.py` the page.

**Rules** Saves nothing until asked. The file that is read is never changed. Codes are sRGB: wide-colour photos are
converted first; pictures are turned as their camera says; see-through pixels do not count.

How a page is built and what the window calls: `docs/contracts/pages.md`.
