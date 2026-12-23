# What changed

Newest first. Versions are MAJOR.MINOR.PATCH: PATCH for a fix, MINOR for something new, MAJOR for a change that breaks something. Below 1.0.0 a
breaking change raises MINOR.

## v.0.2.0 — 2026-12-23

Three new pages.

- **Song to video:** turns a song and a picture into a video for TikTok, Reels, Shorts, Stories or YouTube. The song's own cover is used when it
  has one. Upright, square or wide; choose what fills the room around the picture, a part of the song, and a gentle start and end. Many songs in a row.
- **GIFs & frames:** a GIF or an animated WebP from a part of a video, as small as you need it; single pictures at the exact place, or one every few
  seconds; and a sheet with pictures from the whole video.
- **QR codes** (in Extras): for a link, a text, a Wi-Fi network or a contact, in your colours and with a logo, as PNG or SVG. Every code is read back
  before it is saved, to be sure that it holds what you typed. What you type is not remembered.
- **Preview and strips:** HD videos that do not say how their colours are stored are now shown in the right colours; they looked slightly off before.
  Converted and trimmed files were already right.
- **Preview of HDR videos:** colours could come out badly wrong (skin turned magenta) when the picture was shown at the video's own size.
  Converted and trimmed files were already right.
- **Trim:** opening an empty folder could leave the page at "Opening…" for good; now it always says that there is no video in it.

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
