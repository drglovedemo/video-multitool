# QR codes (`tools/qr/`)

`ToolSpec`: `id='qr'`, `order=10`, `section=EXTRAS`, `output='QR codes'`, `accepts=()`.

**Offers**

- A link, text, Wi-Fi login or contact as a QR code: two colours, a logo in the middle, PNG (512 to 4096 px) or SVG.
- A preview while typing. Every code is read back before it is saved; one that cannot be read is not saved, and the page
  says why and what to change.

**Needs** `segno` (draws), `zxing-cpp` (reads back), `Pillow` (PNG and the logo), `PySide6.QtSvg` (to read a saved SVG
back as a picture), `core.safety` (workspace, `finalize`), `core.jobs`, `core.widgets`.

**Announces** its line in the bottom bar (`ctx.bus.status`, key `qr`) while it saves.

**Owns** the settings section `qr` (`ui.DEFAULTS`: kind, format, size, the two colours) and the folder `QR codes` in the
output folder.

**Files** `content.py` the text of each kind, `draw.py` squares to PNG or SVG, `readback.py` reading a picture or a saved
file back, `logic.py` preview and save (none of these four needs Qt, except drawing an SVG in `readback.py`),
`background.py` the preview's thread, `forms.py` the four forms, `look.py` the preview and the rows under it, `ui.py`
the page.

**Rules**

- What is typed into the forms (Wi-Fi names and passwords, contacts, links, texts) is never logged and never remembered.
  An unexpected error is logged by its kind only, since its words could quote what was typed.
- A file is made in a workspace, read back as it is on the drive, and only then given its name. Nothing is overwritten.
- A file's name holds no typed content, except the site of a link.
- Never a Micro QR. With a logo: strongest error correction, and the logo's plate takes at most a quarter of the width.
- The Wi-Fi and contact texts are escaped here, not by `segno`.
- Colours too alike to read are refused; light on dark and weak contrast are warned about.

How a page is built and what the window calls: `docs/contracts/pages.md`.
