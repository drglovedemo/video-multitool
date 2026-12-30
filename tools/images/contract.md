# Image converter (`tools/images/`)

`ToolSpec`: `id='images'`, `order=20`, `section=EXTRAS`, `output='Images'`, `accepts=('image',)`.

**Offers** HEIC, WebP, AVIF, JPG and PNG (and the other picture kinds the app opens) into JPG, PNG, WebP, AVIF or HEIC:
three qualities, a shape to cut them to (1:1, 16:9 and others, with a frame to drag for each picture), a longest side, a largest file size, many at a time.

**Needs** `core.media.collect`, `core.safety`; Pillow (AVIF and WebP are built in) and `pillow-heif` for HEIC.

**Takes** files and folders through `accept_files(paths)`, also while it converts.

**Announces** its line in the bottom bar (`ctx.bus.status`) while it converts. **Owns** the settings section `images`
(`ui.DEFAULTS`) and the folder `Images`.

**Files** `convert.py` one picture (no Qt), `shapes.py` the shapes and which part stays (no Qt), `framer.py` the frame on the picture,
`ui.py` the page.

**Rules** The picture is turned as its camera says; camera details (EXIF) and the colour profile are handed to the new
file explicitly; see-through parts made white are said; of a moving picture only the first frame, and that is said.
A picture is cut before it is made
smaller, never stretched; one that has the shape already is not cut; the small preview among the camera details of a cut picture is left out.
Every new file is read back before it is saved, and nothing is written over. XMP data is not carried over.

How a page is built and what the window calls: `docs/contracts/pages.md`.
