# Size calculator (`tools/size_calc/`)

`ToolSpec`: `id='size_calc'`, `order=50`, `section=EXTRAS`, `output=''`, `accepts=()`.

**Offers**

- How long a video can be under a given size (Discord's limits, or a number of MB), or how big a length gets; for each of
  Convert's three qualities, with the picture, frame rate, codec and sound chosen.
- "At the very most": the longest video Convert would still accept under that size.

**Needs** `core.encode.limits`, `core.encode.fit`, `core.encode.plan._BITS` (the figures Convert uses), `core.words`,
`core.stepper`, `core.widgets`.

**Announces** nothing: every answer is there at once. **Owns** the settings section `size_calc` (`ui.DEFAULTS`).

**Files** `logic.py` the arithmetic (no Qt), `ui.py` the page.

**Rules** Writes no files and starts no program. The figures are estimates and the page says so.

How a page is built and what the window calls: `docs/contracts/pages.md`.
