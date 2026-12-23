# Remove private info (`tools/private_info/`)

`ToolSpec`: `id='private_info'`, `order=30`, `section=EXTRAS`, `output='Without private info'`,
`accepts=('video', 'image', 'audio')`.

**Offers** Shows what one file tells (place, device, dates, names, texts, extra tracks and pictures) and saves a copy
without it. Nothing is encoded again.

**Needs** `core.media` (`probe`, `stream_hashes`), ffmpeg, Pillow, `pillow-heif`, `core.safety`.

**Takes** files through `accept_files(paths)`: the first picture, video or sound file of them.

**Announces** its line in the bottom bar. **Owns** the folder `Without private info`. It has no settings.

**Files** `pictures.py` cuts or blanks the blocks of JPG, PNG, WebP, GIF, HEIC and AVIF files; `films.py` video and sound
with ffmpeg; `logic.py` reading, saving and the proof; `findings.py`; `ui.py`.

**Rules** A copy is saved only after it has been read again: nothing private found, none of the old words in its bytes,
and the same pixels, or the same picture and sound tracks turned the same way. Otherwise it says what stayed and saves
nothing. The camera's turn and the colour profile stay. TIFF and other kinds that need encoding again are refused.
Not looked for: anything written into the picture or sound itself, or hidden inside a video track.

How a page is built and what the window calls: `docs/contracts/pages.md`.
