# Video Multitool

One app for everyday work on video files, on Windows and Mac. The pages so far:

- **Convert:** make videos smaller, change their format, fit them under a size, or get them ready for a phone, Discord or a TV.
  Many at once if you like.
- **Trim:** watch a video, mark one or more parts, save each part, or all of them as one video. *Exact* cuts right at your marks; *Fast* keeps the original quality and
  shows where each part can really start.
- **Song to video:** a song and a picture become a video for TikTok, Reels, Shorts, Stories or YouTube.
- **GIFs & frames:** a GIF or animated WebP from a part of a video, exact still pictures, or a sheet with pictures from the whole video.
- **Player:** watch videos and listen to music: a queue, full screen, a small window that stays on top, an equalizer, speed, sound tracks and
  subtitles.
- **Library:** your folders of videos as a list with title, year, cover, length and video type. Change those details in a copy, and see why a file may
  not play on a phone or TV.
- **Adjust:** turn, mirror, crop, resize, make faster or slower, change the sound and add music, all in one go.
- **Join:** several clips one after the other in one video, copied without losing quality when they match.
- **Subtitles:** put a subtitle file into a video, burn the words into the picture, or take subtitles out as a file.
  It can also write them from what is said in the video, on your own computer. You can correct every line, or write them yourself.
- **Extras:** QR codes, an image converter (also for HEIC photos), removing private info such as the place from photos and videos, the main
  colours of a picture, and a calculator for how long a video can be under a given size.

Everything happens on your computer. **Your original files are never changed**: results are new files, in a folder of their own unless you
choose otherwise, and nothing that exists is overwritten. The app is in English and Spanish (Mexico), light and dark. It works on files you already have; it does not download videos.

## What it looks like

![The Convert page: five videos in a list, each shown as a row of its own pictures; two are done, one is at 62%, two are waiting](docs/screenshots/convert.png)

**Convert** with five videos: the part that is finished is in colour, the rest is still grey.

| | |
|---|---|
| ![The Trim page: a video with two marked parts on the strip below it](docs/screenshots/trim.png) **Trim:** two parts marked, ready to save | ![The Player: a video with a subtitle, and the queue at the right](docs/screenshots/player.png) **Player:** with subtitles and a queue |
| ![Song to video: an upright picture, two songs and the marked part of the song](docs/screenshots/song-to-video.png) **Song to video:** three pictures for a part of a song | ![The Library: a list of videos with covers, and the details of one of them](docs/screenshots/library.png) **Library:** films and series with their covers |
| ![GIFs and frames: a video with a marked part, and the choices for the GIF](docs/screenshots/gifs.png) **GIFs & frames:** a GIF of a marked part | |

The videos in these pictures are drawn and their names are made up.

## Get it

On the [Releases page](https://github.com/drglovedemo/video-multitool/releases/latest), download the zip for your computer and unpack it.

- **Windows 10 or 11:** open the folder and double-click `Video Multitool.exe`. Windows may show "Windows protected your PC", because the app is
  not signed: **More info → Run anyway**.
- **Mac with Apple silicon, macOS 14 or newer:** drag `Video Multitool.app` into Applications and open it. The first time, macOS refuses because the app is not
  signed: open **System Settings → Privacy & Security**, scroll down and click **Open Anyway**.

The first time it starts, a setup window asks for your language and whether the app is light or dark (you can change both later
in **Settings**). Then it lists what the app can download, each free and with its size. Nothing is downloaded without a click:

- **Video engine (ffmpeg)**, needed: it does the work on videos (about 265 MB on Windows, 57 MB on a Mac).
- **Subtitles from speech (Whisper)**, optional: it writes down what people say in a video (about 200 MB). You can also get it later on the Subtitles page.

Both are checked before use. To see the window again: **Settings → General → Run setup again**. New versions: **Settings → General → Check for updates**.

## Use it

**Convert:** drop videos or folders on the page, pick what they are for, press **Convert**. "Fit under" accepts any size you type. *More options*
has the picture size, frames per second, video type, sound, the graphics card, and *Save next to the originals*. *Custom* can also change only the kind of file without loss, or save only the sound (MP3, M4A, Opus, FLAC or WAV). Select several videos to convert only those. If a video cannot look acceptable under your size, the app says so and
names a size that works.

**Trim:** drop a video, go to a place, press **Start part here** and **End part here**. Drag the edges on the strip to correct them, or
click a time and type it. The menu at the right says what the parts become: separate files, one video, or everything but the marks. **Split…** marks
equal pieces, and "Fit under" keeps each file under a size. Press **Save**. *Exact* converts the picture in high quality; *Fast* copies it.

**Song to video:** drop songs, and pictures if you like; a song with a cover already has one. Pick the shape (9:16 for a phone), what fills the room
around the picture, and press **Make video**. **Start here** and **End here** use only a part of the song.

**GIFs & frames:** drop a video, mark a part as on Trim and press **Make GIF**. "Fit under" makes it as small as you type. *Pictures* saves
the picture you see, or one every few seconds; *Sheet* puts pictures from the whole video on one page.

**Player:** drop videos, music or folders; they join the queue. Double-click one to play it. Files opened with the app (a double-click, "Open with") go here too and play at once;
**Settings → Player → Play at once when I double-click a video** switches that off. The last list is there again at the next start, unless you switch that off too. Subtitle files beside a video are shown by themselves, and long films go on
where you left them. **Sound → Play on** chooses the speakers or headphones. The "…" menu saves the queue as a playlist and makes the rows compact; **Ctrl+I** says what is in a file.

**Library:** add a folder; choose a video to see what is inside it. Change its title, year, show, season, episode or cover and save a copy; later changes go into
that same copy. What you typed waits until you save it, and can be undone. Choose several to change show, season and year of all of them, or to tidy their names and number
episodes. A double-click plays them in the Player.

**Adjust:** drop a video. Turn it, drag the frame on the picture to crop it, and choose size, speed and sound; the picture shows the result while
you change it. Press **Save**.

**Join:** drop the clips and drag them into order. The page says whether they can be copied as they are or have to be converted, and why.

**Subtitles:** drop a video and a subtitle file (SRT, VTT or ASS). *Optional* adds them so that they can be switched on and off; *Always visible* makes them
part of the picture; *As a file* saves subtitles of the video as a file. *Write from speech* makes them from what is said; the first time it downloads
**Whisper** (200 MB or more) and asks before. Double-click a line to correct it,
or press **Write yourself**. **Play this line** lets you hear whether it fits.

The pages under **Extras**:

- **QR codes:** type what the code should hold and press **Save code**. Try it with your phone before you print many.
- **Image converter:** drop pictures or folders, choose the kind of file, and a side length or a largest file size if you like. **Shape** cuts them to
  1:1 (song covers), 16:9 and others: drag the frame to choose what stays. Press **Convert**.
- **Remove private info:** drop pictures, videos or sound files. The page lists what they tell about you; **Save a clean copy** leaves that out.
- **Colour palette:** drop a picture or a video. Click a colour to copy its code, or press **Save palette**.
- **Size calculator:** type a size to see how long a video can be, or a length to see how big it gets.

| Keys on Trim | |
|---|---|
| Space | play, pause |
| Left, Right | one frame back or on (with Shift: one second) |
| Up, Down | previous or next mark |
| I, O | start or end the part here |
| Delete | remove the part you are in |
| Ctrl+Z, Ctrl+Y | undo, redo |
| Ctrl+O, Ctrl+S | open a video, save |

F1 lists all shortcuts. In every list, Ctrl+A selects all of it and Ctrl+Z takes the last change back.

**Settings** (the gear) shows six sections and how each of them stands. Type in **Find a setting** (Ctrl+F) to get to one at once, such as "dark mode" or
"folder"; another click on the gear, or Esc, leads back.

## Good to know

- Results are in `Videos/Video Multitool` (Mac: `Movies/Video Multitool`). Change the folder at the bottom of the window.
- Size and length limits of other services, such as Discord's or Instagram's, can change. The date they were looked up shows when you point at them.
- HDR videos keep their HDR in H.265 and get normal colours in H.264, which plays everywhere.
- HDR videos look darker and paler while they play in the app than they are. Saved files have the right colours.
- In AVI files, the preview and an exact cut can be one or two pictures away from the mark. Other kinds of files are exact.
- 4K videos play less smoothly in the preview on Adjust. Saved files are not affected.
- Subtitles that are always visible can have Latin, Greek, Cyrillic, Arabic, Hebrew, Thai and Hindi letters and common signs, but not Chinese, Japanese, Korean or
  emoji. The page names letters it cannot draw. *Optional* subtitles have no such limit.
- *Remove private info* finds what is stored beside the picture and sound. It does not look inside them: not for what can be seen or heard, such as
  a street sign, and not for data a camera hides in the picture stream itself. Some kinds of files (TS, WMV and a few others) cannot be looked at
  fully; the page says so. In HEIC photos the picture of the depth stays in the copy.
- *Write from speech* makes mistakes, most of all with names: read the lines before you use them. Of several sound tracks
  you choose one. No video and no sound leaves your computer.
- Something went wrong? **Activity**, at the bottom right, has every job with its messages. In the downloaded app, **Settings → Advanced → Check the
  app** tells you in a few seconds what does not work, as text you can copy.
- If the power went off in the middle of an update and the app no longer opens: next to the place where the app was is a folder whose name begins
  with `.Video Multitool-update-` (hidden on a Mac: press ⌘⇧. in Finder). The folder `old` in it (on a Mac: the app `old`) is your old copy. Move it back to where the app was and name it
  `Video Multitool` again (Mac: `Video Multitool.app`).

## Run it from the source

You need [Python 3.15](https://www.python.org/downloads/).

Windows:

```
git clone https://github.com/drglovedemo/video-multitool
cd video-multitool
py -m venv .venv
.venv\Scripts\python -m pip install -r requirements-lock.txt
.venv\Scripts\python -m app.shortcut --desktop
```

Then double-click **Video Multitool** on the desktop.

Mac:

```
git clone https://github.com/drglovedemo/video-multitool
cd video-multitool
python3.15 -m venv .venv
.venv/bin/python -m pip install -r requirements-lock.txt
.venv/bin/python run.pyw
```

After you get a newer version with `git pull`, run the `pip install` line once more. Without it, a page that needs a new part says that it could not be loaded.

Tests: **Settings → Advanced → Run tests**, or `python -m pytest -q`. How the code is built: [ARCHITECTURE.md](ARCHITECTURE.md).

## Licence

Copyright (C) 2026 drglovedemo. Free software under the GNU General Public License, version 3 or later: see [LICENSE](LICENSE). What the app
contains from others: [THIRD-PARTY-NOTICES.md](THIRD-PARTY-NOTICES.md).
