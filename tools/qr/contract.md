# QR codes (`tools/qr/`): planned, not built yet

`ToolSpec`: `id='qr'`, `order=10`, `section=EXTRAS`, `output='QR codes'`, `accepts=()`.

**Offers**

- A link, text, Wi-Fi login or contact as a QR code: colours, a logo in the middle, PNG or SVG.
- Every code is read back before it is saved; one that cannot be read is not saved.

**Needs** A QR library with a free licence (to be chosen; add it to THIRD-PARTY-NOTICES.md).

**Announces** its line in the bottom bar (`ctx.bus.status`) while it works. **Owns** its settings section `qr` and the folder `QR codes` in the output folder.

**Rule** Wi-Fi passwords are never logged and never remembered.

How a page is built and what the window calls: `docs/contracts/pages.md`. A folder without `__init__.py` is not a page yet, so the
app does not show it.
