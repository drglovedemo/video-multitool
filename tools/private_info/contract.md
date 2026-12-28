# Remove private info (`tools/private_info/`)

`ToolSpec`: `id='private_info'`, `order=30`, `section=EXTRAS`, `output='Without private info'`,
`accepts=('video', 'image', 'audio')`.

**Offers** Shows what files tell (place, device, dates, names, texts, extra tracks and pictures) and saves copies
without it. One file fills the page; several stand in a list, one line each. Nothing is encoded again.

**Needs** `core.media` (`probe`, `stream_hashes`), ffmpeg, Pillow, `pillow-heif`, `core.safety`.

**Takes** files through `accept_files(paths)`: every picture, video and sound file of them, in place of those on the page.

**Announces** its line in the bottom bar. **Owns** the folder `Without private info`. It has no settings.

**Files** `pictures.py` cuts or blanks the blocks of JPG, PNG, WebP, GIF, HEIC and AVIF files; `films.py` video and sound
with ffmpeg; `inside/` reads the file's own structure (MP4 and MOV boxes, Matroska elements, RIFF and AIFF chunks, the
tags and frames of sound files, Ogg pages) for what ffprobe does not report; `tags.py` sorts a tag into its kind;
`logic.py` reading, saving and the proof; `plain.py` what the page shows of it (dates and places as people write them,
equal ones once); `findings.py`; `ui.py`.

**Rules** A copy is saved only after it has been read again: nothing private found, none of the old words in its bytes
(a word may stand there as often as the subtitles say it, and not once more),
and the same pixels, or the same picture and sound tracks turned the same way. Otherwise it says what stayed and saves
nothing. The camera's turn and the colour profile stay. TIFF and other kinds that need encoding again are refused.
"Nothing found" is said only of a file whose every part is known or listed: an unknown box, element or chunk is listed
as data the app cannot read. Kinds that cannot be looked at this way (TS, MPG, FLV, WMV, fragmented MP4 and others) say
so instead, and a copy can still be saved. Previews inside HEIC files are blanked. The header of a track in an MKV (`inside/headers.py`:
ASS, WebVTT, VobSub, Vorbis, FLAC) is copied by ffmpeg as it is, so what is private there is blanked in the copy. Not looked for: anything written into
the picture or sound itself, or hidden inside a video track (the page says so for every video). Depth and brightness pictures inside HEIC files stay; what is written about them is blanked.
With several files whatever was not cleaned is named after saving, and only files without a clean copy are saved again.

How a page is built and what the window calls: `docs/contracts/pages.md`.
