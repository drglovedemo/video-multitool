# What changed

Newest first. Versions are MAJOR.MINOR.PATCH: PATCH for a fix, MINOR for something new, MAJOR for a change that breaks something. Below 1.0.0 a
breaking change raises MINOR.

## v.0.1.1 — 2026-12-22

Fixes.

- **Trim:** a part that ends while a subtitle is on screen is no longer longer than what you marked; the subtitle ends with the part.
- **Trim:** a lossless part from before the sound starts can be saved.
- **Convert:** the sound choices are only those that change something. Smaller has no "As it is" any more (the sound is always made anew to fit),
  and Discord has "With sound" and "No sound".
- **Convert:** the note about a video that was already under the size said that only its format was changed, which was not always true.
- **Settings:** a new output folder is checked in the background, so a network drive that is off no longer freezes the window.
- The download now holds the licence text of the FFmpeg libraries inside it and says where to get the source code of the libraries.
- Known limit: in AVI files, the preview and an exact cut can be one or two pictures away from the mark. Other kinds of files are exact.

## v.0.1.0 — 2026-12-22

The first version.

- **Convert:** make videos smaller, fit them under a size, or get them ready for a phone, Discord or a TV. Or choose the format, quality, picture
  size, frames per second, codec and sound yourself. Many videos in a row; more can be added while it works. Each video shows as a strip of
  its own frames that fills with colour as it is converted.
- **Trim:** watch a video, mark one or more parts and save each. Exact cuts right at your marks. Lossless keeps the original quality and shows
  where a part can really start.
- Every result is checked before it is saved. Originals are never changed and nothing is overwritten.
- English and Spanish (Mexico), light and dark.
- The app installs ffmpeg by itself when it is missing, and can update itself.
