# Video Multitool

**A free video toolbox for Windows and Mac: shrink, convert, trim and join videos, add subtitles, make GIFs and play your files.**
One app for everyday video jobs, open source, without ads or accounts.

[![Latest version](https://img.shields.io/github/v/release/drglovedemo/video-multitool?label=latest%20version&color=444)](https://github.com/drglovedemo/video-multitool/releases/latest)
[![Licence: GPL-3.0](https://img.shields.io/badge/licence-GPL--3.0-444)](LICENSE)

**[Download the latest release](https://github.com/drglovedemo/video-multitool/releases/latest)** · [Install](#install) · [What's new](CHANGELOG.md) · [User guide](docs/guide.md) · [Website](https://geruiz.com/video-multitool/) · [Report a problem](https://github.com/drglovedemo/video-multitool/issues)

![Convert: a list of five videos, two done, one under way, two waiting](docs/screenshots/convert.png)

## What it does
| Page | What you can do there |
|---|---|
| **Convert** | Shrink videos, change their format or keep them under a size limit, many at once. |
| **Trim** | Mark parts and save each one, all as one video, or everything else. |
| **Song to video** | A song and a picture become a video for TikTok, Reels, Shorts or YouTube. |
| **GIFs & frames** | GIF or animated WebP, exact still pictures, or one page of small pictures. |
| **Player** | Videos and music, with a queue, playlists, equalizer and subtitles. |
| **Library** | Your folders of videos with covers; edit titles, shows and years. |
| **Adjust** | Turn, crop, mirror, resize, change speed or sound, add music. |
| **Join** | Several clips into one video, with no loss of quality if they are alike. |
| **Subtitles** | Add subtitles (switchable or always visible), save them, or write them from speech. |
| **QR codes** (Extras) | For a link, text, Wi-Fi or a contact. |
| **Image converter** (Extras) | Format, shape and size of pictures, HEIC photos too. |
| **Remove private info** (Extras) | Copies without place, device, dates or names. |
| **Colour palette** (Extras) | The main colours of a picture or a video frame. |
| **Size calculator** (Extras) | How long a video fits under a size, or how big it gets. |

- **Your originals stay as they are:** results are new files, and nothing is overwritten.
- **Everything runs on this computer:** your files are never sent anywhere.
- **Straight from Explorer** (Windows): right-click a file and send it to the page you want.
- **No video downloading:** it works on files you already have. In English and Spanish (Mexico), light and dark.

## What it looks like
| | |
|---|---|
| ![Trim: two marked parts on the video's strip](docs/screenshots/trim.png) **Trim:** two parts marked | ![The Player: a video with a subtitle, the queue at the right](docs/screenshots/player.png) **Player:** subtitles and a queue |
| ![Subtitles: a line of words on the picture, the list of lines below](docs/screenshots/subtitles.png) **Subtitles:** words on the picture | ![Library: videos with covers, and the details of one](docs/screenshots/library.png) **Library:** films and series |
| ![Song to video: an upright picture and two songs](docs/screenshots/song-to-video.png) **Song to video:** part of a song | ![GIFs and frames: a marked part and the GIF choices](docs/screenshots/gifs.png) **GIFs & frames:** a GIF of a part |

## Install
From the **[latest release](https://github.com/drglovedemo/video-multitool/releases/latest)**, under **Assets**, take the file ending `-windows.zip` or `-mac.zip` (not "Source code"): no account, no Python needed.

**Windows 10 or 11**
1. Right-click the zip → **Properties** → tick **Unblock** → **OK**. This prevents the "Windows protected your PC" warning.
2. Right-click it → **Extract All…** → **Extract**. Any folder will do.
3. Double-click **Video Multitool.exe** in there. If Windows still warns: **More info → Run anyway**.

**Mac with Apple silicon, macOS 14 or newer:** double-click the zip, then **Video Multitool.app**. It is not
signed by Apple, so at the warning click **Done**, then **System Settings → Privacy & Security → Open Anyway**.

**The first start** asks for your language and a few choices, moves the app to Programs (Mac: Applications), then installs the free video engine (ffmpeg, up to 265 MB) with one click.
**Updates** download by themselves; click **Restart to update** to install one.

## More
| | |
|---|---|
| [User guide](docs/guide.md) | Every page, shortcuts, problems |
| [Run it from source](docs/from-source.md) · [Changelog](CHANGELOG.md) | Python 3.15 setup and tests · what each version changed |
| [Architecture](ARCHITECTURE.md) · [Design](DESIGN.md) · [Contracts](docs/contracts/README.md) | How the code is built and looks |
| [Packaging](docs/packaging.md) · [Speed](docs/speed.md) | Downloads and updates · how fast it is |
| [Licence](LICENSE) · [Notices](THIRD-PARTY-NOTICES.md) | GPL-3.0 or later, and what it is built on |
| [Audio Multitool](https://github.com/drglovedemo/audio-multitool) | The sister app for music files |

## Licence
Copyright (C) 2026 drglovedemo. Free software under the **GNU General Public License, version 3 or later** ([LICENSE](LICENSE)). The videos in the pictures are drawn and their names are made up.
