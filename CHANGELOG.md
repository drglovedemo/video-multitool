# What changed

Newest first. Versions are MAJOR.MINOR.PATCH: PATCH for a fix, MINOR for something new, MAJOR for a change that breaks something. Below 1.0.0 a
breaking change raises MINOR.

## v.0.15.1 — 2026-12-31

- **An open copy that no longer reacts does not hold up a new start.** After a short while the app asks: keep waiting, or close it and start again. Nothing is
  closed without your yes, and the files you opened are not lost.
- **Mac: saving a HEIC picture no longer slows the whole app** until you close it. Only the saving itself gives way to other programs.

## v.0.15.0 — 2026-12-31

- **The tabs stand as you like them.** Pull a tab to its place, or right-click it to move it, put it under Extras or bring it back. Ctrl+1 to Ctrl+9, "Send to"
  and Explorer's menu follow. "Standard order" is in Settings → Look.
- **One volume on every page that plays something:** Trim, Song to video, GIFs & frames, Adjust and Subtitles have the speaker and the line beside the play
  buttons too. Set it anywhere and it holds everywhere. It is only for listening: a saved file never changes with it. **M** switches the sound off and on.
- **Explorer's right-click menu sends files straight to a page:** Convert, Trim, Join and nine more. Settings → Windows → Right-click menu has a switch for each;
  from three on they stand together under "Video Multitool".
- **Mac:** the app's icon is made in layers, in the style of macOS 26.
- In Adjust, "Louder or quieter" above 100 % is heard in the preview when the volume is below 100 %.

## v.0.14.0 — 2026-12-31

- **The app moves itself to its place.** Unpack it anywhere and start it: setup moves it to Programs (on a Mac to Applications) and goes on there. The old
  folder goes to the Recycle Bin, unless it holds other files. Whoever uses it from another folder is asked once; the switch is in Settings → Windows or Mac.
- **An older copy no longer gets in the way.** If one is open, the app asks whether it may close it; if one is in Programs, it is replaced.
- **Opening all videos with the app is shorter.** On Windows a small window beside Windows' own page counts along, "7 of 22". On a Mac one press does it, and
  macOS asks where another app has a type. Settings says which types really open with the app.

## v.0.13.0 — 2026-12-31

- **Videos open faster.** A video you double-click while the app is closed shows its first picture sooner, and one opened while the app runs is handed over
  almost at once.
- **Updates get themselves ready.** The app downloads and tests a new version in the background; a quiet line at the bottom then offers **Restart to
  update**, or **Later**. How often it looks, and whether it only tells you, is in Settings → General. A download that was cut off goes on where it stopped.
- **Setup has a new step, Options:** Start menu, tray, start with Windows, opening videos, Explorer and the last list, in one place. The same switches are in
  Settings.
- **New for Windows:** the app can be in the Start menu, and "Add to Video Multitool's queue" in Explorer's right-click menu. Both are in Settings → Windows.
- The tray icon's menu opens the Player's **small window**.
- **Clicks and menus:** buttons and page names react as the mouse button goes down, up to the edge of the window. Menus and lists open beside their button and
  never cover it. The mouse wheel only scrolls: it no longer changes a choice it happens to pass over.
- Questions and other windows of the app have its own title bar (Windows). A click, a key or the wheel ends the way to the full screen (F11).
- A plain sentence says so when a drive cannot hold a file over 4 GB.

## v.0.12.0 — 2026-12-31

**Player**
- The queue shows how many files it has, how long they are and how much is left. It follows the playing file; Ctrl+L goes back to it.
- "Play next" and "Take out" on the row under the mouse, compact rows (in the "…" menu and in Settings), and a search that ignores accents and finds
  titles and artists.
- Save the queue as a playlist, open one of the last five folders again, and see everything about a file with **File info** (Ctrl+I).
- Songs show their title and artist, and one cover goes softly over into the next.
- **Choose where the sound goes** (Sound › Play on). When that output is unplugged, the computer's own is used until it is back.
- An equalizer boost is really louder where the volume leaves room, and loud moments are no longer distorted. Own presets can be renamed.

**Library**
- **Edits wait until you save them**, also while you look at other videos. They can be undone, and they survive a crash.
- Saving again updates the copy the Library made before, in place of making another one. Your own files are only read, as always.
- Tidy names, number episodes, rename the files the app made, edit show, season and year of many videos at once, and save the list for a spreadsheet.
- A cover can also be pasted or dropped, from almost any kind of picture.

**Convert**
- Two thousand videos are in the list at once and cleared at once. That took half a minute and two minutes before.
- Select several videos to convert, send, play or take out only those. Undo brings back what was taken out.
- "Only the sound" also makes Opus, FLAC and WAV, with a choice of quality.

**Everywhere**
- Undo and Redo work in every list: Convert, Join, Song to video, Image converter, Library and Player. Subtitles has Redo too.
- Ctrl+A selects the whole list. After a batch, "Send all to…" hands on all results.
- Join keeps its list until the next start.
- Far fewer words on every page.

## v.0.11.1 — 2026-12-30

A second look at the new Settings found these, all put right:
- With **Reopen the last list** switched off, the last list stays saved. It is there again when you switch it on, as long as you added nothing in between.
- **Esc** in a text box of Settings takes back what you typed. It used to save the half-typed folder on the way out. In a search, Esc ends the search from anywhere.
- The first page of Settings says right away when the video engine is gone, or back. "Open Settings" in the details of a failed job leads straight to it.
- **Find a setting** knows the words of both languages, whichever the app is in.
- If "Start with Windows" cannot be changed, its switch shows how things really are.
- Some useful words are back, such as that the app starts hidden in the tray, and that the old version returns if an update goes wrong.

## v.0.11.0 — 2026-12-30

**A new Settings**
- It begins with six sections, each saying how things stand in it: General, Look, Player, Files, Windows (Mac) and Advanced. Open one with a click; "All
  settings", Esc or another click on the gear leads back.
- **Find a setting** (Ctrl+F): type a word and the settings that have to do with it are there, ready to be changed. It knows other words for them, such as
  "dark mode" or "autostart", in English and Spanish, and accents do not matter.
- If the video engine is missing, the first page of Settings shows it, and its section has the button to install it.
- New under Player: **Reopen the last list when the app starts** can be switched off. The switch for the media keys is there too, besides the Player's own menu.
- "Run setup again" and the updates are under General now, the video engine under Advanced.
- Far fewer words in Settings, in setup and around updates. No setting is gone, and every one keeps its value.
- While the video engine was being checked, Settings said "Checking the app". That is right now.

## v.0.10.0 — 2026-12-30

- **The app has one look now: Monochrome.** The older look, Monitors, is gone, and with it the choice in Settings and in the setup window. Whoever
  still used Monitors finds the app in Monochrome after the update, with every other setting as it was.
- Light, dark or the same as the computer can still be chosen, in Settings and in the second step of setup.
- Changing between light and dark is quicker, most of all with many videos in Convert.

## v.0.9.2 — 2026-12-30

- **No more Windows alert sounds.** Windows played its alert sound for every message at the bottom of the window, such as "Saved 1 file", on computers
  where a program listens as a screen reader does. Messages and question boxes are silent now; screen readers still read them out.
- The app's speed was measured, as a base for making it faster (`docs/speed.md`).
- After a start with a video, `startup-times.log` beside the settings now follows it to the first picture: when the video was read, when the player
  was loaded and when the picture was there. A slow start says which step was slow.

## v.0.9.1 — 2026-12-30

Nothing in the app itself changes. This is about how it is tested and built.

- Tests and downloads are now made on a PC of our own and on a rented Mac, only when asked. Nothing runs on GitHub's machines any more.
- All tests run in parts beside each other and keep to half of the computer, so it can be used meanwhile.
- The notes of a release now also list the versions before it that were never published.

## v.0.9.0 — 2026-12-29

**Image converter (under Extras): pictures in another shape**
- New choice **Shape**: 1:1 (a square, for song covers), 4:3, 3:2, 16:9, 21:9, 4:5, 3:4, 2:3 and 9:16. The picture is cut, never stretched.
- The picture is shown with a frame of that shape. Drag the frame, or move it with the arrow keys, to choose what stays. With many pictures each
  one keeps its own frame; those you leave alone are cut around the middle.
- It goes together with the kind of file, the side length and the largest file size, and the original stays as it is.
- The small preview some cameras hide in a photo is left out of a cut picture, because it would still show what was cut off.

## v.0.8.1 — 2026-12-28

One round of polish. Nothing new to learn.

**Every page**
- A typed time that cannot be, such as one after the end, stays in its field with the reason, and nothing is saved until it is right. Before, it was
  forgotten and the old time was used.
- **Ctrl+O** opens or adds files and **Ctrl+S** saves on Trim, GIFs, Adjust, Subtitles, Join and Song to video too. F1 lists all keys.
- Settings are saved in the background, so a slow disk no longer holds up the window, and Settings opens more quickly the first time.
- What the bar at the bottom says about a page goes when you leave the page.
- Clearer sentences: for files of an unknown kind, a drive that is not connected, a video that was moved.
- On the first start only the setup window changes to the language you choose there. The rest follows after the restart.

**Trim, Join and Convert**
- Trim: one video made of several parts keeps which sound track plays by itself. A piece too short for a single picture no longer stops the whole.
- Join says when the place where clips were taken is left out. **Delete** takes the selected clip off the list.
- Join and Song to video: **Details** says all about a file that failed.
- **Smaller** now converts H.264 videos with 10 bits or finer colours, which many phones and TVs cannot play.
- **As it is** keeps the sound of Blu-rays and old QuickTime files in an MKV without loss.
- Convert and Adjust: where ffmpeg makes WebM with ordinary colours only, as on many Macs, HDR now becomes normal colours and the page says so. Before,
  the result was marked as HDR and showed stripes.
- One small damaged spot no longer stops saving the sound as M4A.

**Adjust and Subtitles**
- Turning a phone video no longer waits behind a long conversion.
- Added music sounds on the page as loud as in the saved video.
- Dropping a file Adjust cannot use no longer asks about your unsaved changes, and a new crop frame says what to do.

**Player and Library**
- When several files are opened together, the first one that can be played plays, and missing ones are named.
- Your own equalizer settings can no longer take the name of a ready-made preset.

**Extras**
- Image converter: going back to a format you already made makes no second copies. It says when a HEIC or AVIF loses its extra brightness for HDR screens.
- **Remove private info** finds more hidden words in sound files, keeps "(clean)" in very long names, and says what stays inside a video's picture data.
- Colour palette says when it opened only the first of several files. The size calculator has no gap in its form any more.

**Repairs behind the scenes**
- A job the computer cannot start says so instead of holding up all later ones.
- The note that brings your work back after a crash is kept when another program holds it for a moment.
- Settings that another program holds for a moment at the start are read all the same.
- A second open copy of the app no longer clears away what the first one still uses.

## v.0.8.0 — 2026-12-28

**What works differently now**
- **Remove private info** takes all the files you give it, not only the first one.
- **Image converter:** pressing **Convert** again makes only what is missing. To make all of them again, change a choice.
- **Trim, GIFs, Adjust and Subtitles** also wait while another video is being made, as Convert, Join and Song to video do. The page says what it waits
  for, and Stop works meanwhile. Still pictures, sheets, and subtitles that are only put in do not wait.
- **Size calculator** counts 128 kbps for the sound, as Convert does (it was 160). Its answers are a little different.

**Plainer words**
- Trim: **Lossless** is now called **Fast**. It still keeps the original quality.
- Subtitles: **Put in**, **Burn in** and **Take out** are now **Optional**, **Always visible** and **As a file**.
- GIFs: **Stills** are now **Pictures**. New files are called "picture sheet", "pictures" and "with fixed subtitles" instead of "contact sheet",
  "stills" and "burned in".
- "Codec" is now "Video type", and the same thing has the same name on every page. The Spanish was gone over as well.
- Buttons in questions have an outline and say what they do, such as **Open without saving**.
- Remove private info says that extra pictures for depth or brightness stay in the copy of a phone photo (HEIC).

**Trim**
- Save the marked parts as **One video**, or **Cut out the marks** and keep the rest as one video.
- **Fit under** makes each part, or the one video, fit a size you type.
- **Split…** marks the whole video in equal pieces, by length or by number.
- A line says how to mark a part, and many short parts no longer write over each other.

**Trim and GIFs**
- Click a time under the strip and type another one, such as 12:30.
- Undo and redo for the marks (Ctrl+Z, Ctrl+Y).
- They say where a half download ends.
- A click beside a mark only goes there. A mark moves when you pull it.
- Stop says that nothing was saved, and so does an unexpected error.
- The choices on GIFs stand in one tidy column.

**Adjust**
- A sideways phone video is turned in seconds and without any loss (MP4 and MOV).
- H.265 and its HDR are kept, and the page says before saving what happens to HDR.
- Undo and Redo for every change.
- **Mirror**, for selfie videos with the writing the wrong way round.
- **Add music** under the video's own sound. It starts well under the voices, repeats, and fades out at the end.
- The choices at the right stand in one tidy column.

**Subtitles**
- Play the video with its subtitles on the page, or just the chosen line, to hear if it fits.
- **Write yourself:** write subtitles or a title by hand, add lines, and type when a line begins and ends.
- Corrected lines that were not saved are offered again after a crash or a power cut.
- Moving thousands of lines, and undoing it, no longer freezes the window.
- Subtitle files beside a video are on the list by themselves.
- With several sound tracks you choose which one is written down.
- More room for the picture while a video has no subtitles.
- It says where a half download ends, and at once when files cannot be added because it is working.

**Join and Song to video**
- Join keeps the date and title of the first clip and adds a chapter for each clip, so you can jump between them.
- Join finds a clip that was cut off before it starts, and says where it stops.
- Song to video takes HEIC and AVIF photos and keeps the song's title, artist and album.
- Song to video: click the start or end time to type it, such as 1:30.
- After a crash or a power cut both offer to put everything back on the list. Nothing starts by itself.

**Extras**
- **Remove private info** says dates and places in plain words, and names every file it could not clean.
- Phone photos with a second picture inside (depth, brightness for HDR screens) can be cleaned; in JPG photos the second picture goes too.
- **Remove private info** finds more: details in unusual places of HEIC, AVIF, BMP, moving WebP and other pictures, and in some films. An unusual
  colour profile stays, because the colours would change without it, and the page now says what it is called.
- The image converter keeps the wide colours of HEIC and AVIF photos that came out duller before, and says so when a picture was made for HDR screens.
- The image converter works on up to three pictures at once.
- The size calculator has 4K and 1440p.

**Cutting and converting**
- A part of a slideshow or a screen recording begins with the picture that was on the screen at that moment, not with the next one.
- What was cut off the beginning of an MP4 no longer comes back when the video is put into an MKV without a new encode.
- MPG files can be put into an MKV or MP4 as they are.
- **Only the sound** no longer calls a healthy video damaged when its sound ends before its picture.
- The check that a copy's picture is exactly the original's looked only at the turn mark of videos filmed upright, with the newest video engine.
  It compares the picture itself again.
- After damage in a file, **Save up to** that place works every time: the place named could be almost half a second too late.

**Convert**
- It says which files it left out, and its list says first when a sound or subtitle track is missing in the result.

**Every page**
- What is new also moves softly: messages, the bar at the bottom, time fields, rows in Activity. Changing pages is a little quicker.
- Nothing jumps under **Stop** any more: it is as high as the button it replaces.
- Opening Activity in a small window no longer gives the page a scroll bar it does not need.
- A file that was moved or deleted is said in plain words.
- A typed time counts as soon as you click somewhere else, such as Save. Enter is no longer needed.
- "holiday" comes before "holiday2" in every list.
- Music dropped on a video page opens in Song to video. A folder goes to the page that is open.
- Settings refuses an output folder with a name that Windows does not allow.
- After choosing Spanish on the first start, the window stays in one language until the restart.
- A full drive no longer takes away the notes that bring your work back after a crash.
- Subtitles leaves no folder with its words behind when it is closed while it reads.

## v.0.7.0 — 2026-12-28

**What works differently now**
- **Library:** a double-click plays the video. Its details open with **F2** or the button **Edit details…**.
- **Player:** the volume slider changes the loudness evenly, so the same loudness has a higher number: what was 50 % is about 91 % now. Your
  own setting is carried over and sounds as before.
- **Player, Windows:** the keyboard's media keys (Play, Next, Previous) belong to the Player while it plays or is in sight. To leave them to other
  apps, switch off **Use the media keys** in the "…" menu above the queue.

**Every page**
- After saving, one line offers the next step: show the file, play it, copy it to paste into a chat, or send it to another page.
- Copy files in Explorer or Finder and paste them into the app with **Ctrl+V** (Mac: ⌘V).
- While you drag files over the window, it says which page will open them before you let go.
- Files are added in the order you count in: Episode 2 comes before Episode 10.
- If a page cannot use a file, it says which one and why. An empty page tells you what it is for.
- When something goes wrong, the app says what happened and what to do. The technical part is in **Details** or in **Activity, Log**.
- The computer no longer goes to sleep while a video is being made. The screen may still go dark.
- When long work is done and you are in another app, the button in the taskbar (Mac: the Dock) shows a silent sign. You can switch it off in Settings.
- Convert, Join and Song to video make one video at a time between them. The next one says what it waits for, and Stop works meanwhile.
- New files no longer say where a video was taken.

**Convert**
- A video is no longer made bigger or worse for nothing: what already fits or already plays is copied without loss, in a second or two.
- New in Custom: the quality **As it is (no loss)** changes only the kind of file, for example MKV to MP4. You can also save only the sound, as MP3 or M4A.
- Each video says how big it will be before you start. Finished ones say in words what is different.
- A video damaged half-way is found out at once, and Convert offers to save the good part, for example **Save up to 1:11**.
- After a crash or a power cut, Convert offers the videos that were not finished, with the choices of that time. Nothing starts by itself.
- **Keep folders** makes the folders of an added folder again in the output folder.
- The size field has a small arrow with a size for e-mail (14 MB).
- Keys: Ctrl+O adds files, Ctrl+S converts, Delete takes a video off the list, Ctrl+I shows its details.
- Hundreds of videos can be added without the window standing still. The same goes for Join.
- Videos and saved pictures from HDR recordings have the right colours.

**Player**
- Subtitle files beside a video (SRT, VTT, ASS) are shown by themselves, or drop one on the film.
- Long films go on where you left them, also after a power cut. **From the start** takes you back.
- Ctrl+Z brings back a queue you cleared or changed. Search it with Ctrl+F, or sort it by name.
- Next at the end of the queue goes on with the folder; a switch makes it do so by itself.
- Chapters on the strip, song covers, a sleep timer and your own equalizer settings.
- In full screen a short sign says what a key did, and you can drop files there.
- Ctrl+C copies the picture; Home, End and 0 to 9 jump through the film.
- The speed you chose is kept.
- Playlists (.m3u) with files of this computer can be opened.
- **Repaired:** 10-bit videos that stayed black show their picture.

**Library**
- Double-click, Enter or **Play** plays the chosen videos in the Player, one or several.
- Change show, season and year of many videos at once, with progress, Stop and a clear result.
- New columns for the picture size and the date added, and a filter for unreadable, without a cover and missing.
- A deleted or moved file is said to be gone, and the list updates when you come back to the app.
- Damaged files are no longer read again at every start, and adding a thousand videos no longer freezes the window.
- A wrong year or number is explained right under its field.

**The window, setup and Settings**
- **Activity:** finished jobs have **Show file**, and the bar at the bottom shows progress as a line.
- Setup keeps one size, says "Step 1 of 3" and moves softly from step to step. A failed download says what to do.
- Changing the look, or light and dark, goes over softly. So do the folds in Settings, Jobs and Log, and the messages at the bottom.
- Opening a page while Activity slides is one movement now, and movements stay short on a slow computer.
- **Settings, Files:** new files can get the date of the original, so a video from June stays in June. It is off until you switch it on.
- **Settings, Advanced, Check the app** (downloaded app) tells you in a few seconds whether everything works.
- **Mac:** a menu at the top with Open, Settings, Close Window (⌘W) and Minimize (⌘M).
- **Repaired:** the bar at the top shifted when a page under Extras opened.
- **Repaired:** what a crash or a power cut left behind is cleared at the next start, not a day later.
- **Repaired:** settings could not be saved when a file name with half an emoji was in them, and a damaged value could break a page.
- **Repaired:** updates failed in folders with curly quotes or square brackets in their name.
- **Repaired:** the log could hold parts of file names.

## v.0.6.4 — 2026-12-28

- **Repaired: changing the page flashed black** (white in the light mode). Each change went through an empty page for a moment. Now the page
  you see goes over straight into the one you open, also when you click quickly from one to the next.
- **Player:** the same between two videos. The last picture stays until the next video has its first one, instead of a black moment.
- The mark under the page's name starts together with the page, so it no longer jumps the first part of its way.
- **Activity:** on the empty pages of Images, Palette and Private info, the words in the middle move along when Activity opens or closes. They were
  seen twice on the way.

## v.0.6.3 — 2026-12-28

- **First start:** the setup window welcomes you and lists everything the app downloads, with its size before you click: the video engine (ffmpeg),
  which is needed, and Whisper, which writes subtitles from speech and is optional. You can still get Whisper later on the Subtitles page.
- **Setup lets you choose the look:** Monochrome or Monitors, each with a small picture, and light, dark or the same as the computer. A click changes
  the whole app at once, and **Back** leads to the step before. You can change it later in **Settings, App**.
- **Settings, App, Look** shows each look as a card with a small preview of the app. Click a card to use that look.
- In Monochrome, the **Extras** and **More** menus have a small icon beside each page.
- New installations start in Monochrome. If you already use the app, it looks as before.
- Setup speaks plainly now, also when something goes wrong: it says what happened and what to do next. The technical details are in **Activity, Log**.
- The bright button in setup is always the next step: **Install** while the video engine is missing, then **Continue**.
- **Repaired:** in the setup window the lower edge of the letters was cut off while something was downloading.
- **Repaired:** a download could stay at "Starting…" for minutes, and ignore **Cancel**, when some addresses of the site did not answer. It now goes
  on to the next address after 4 seconds.

## v.0.6.2 — 2026-12-27

- **Player:** a video you double-click in Explorer or Finder starts playing at once, also when the app was closed or another video was playing.
  To have it open paused, as before, switch off **Settings, App, Auto-Play in Player on Double-Click**.

## v.0.6.1 — 2026-12-27

- **Stop** keeps the size of its letters when you change the look, or light and dark, while something is running.
- **Player:** the speaker shows an x when the sound is off.
- **Library:** the empty place for a cover has all four edges, also when Windows enlarges everything to 125 %.
- **Keyboard shortcuts (F1):** the longest key names are no longer cut off.
- **Keyboard:** changing the page with the mouse no longer leaves a ring round a button. In Monochrome the ring round plain words no longer
  touches the letters.
- The small arrow of a switched-off list is grey, like its words, and a list too long for the screen is no longer see-through at its two ends.
- **Log:** the names and folders of your files no longer get into it after an unexpected error in the background, from network drives, or when a
  name has an apostrophe in it.
- **Mac, run from the source:** making the starter on the desktop no longer replaces a downloaded app that lies there.
- Correction to v.0.6.0: a few rare kinds of video and cropped ones also show one still picture while Activity or the full screen moves.

## v.0.6.0 — 2026-12-27

- **Movements are smooth now**, as often as your screen shows a picture: up to 240 times a second instead of 60. That goes for buttons under the
  mouse, changing pages, and rows and messages that come and go. The mark under the open page's name slides to the next one.
- **Full screen (F11, or a video in Player):** the window or the video grows from its place and goes back there, also while a video plays.
- **Activity** slides over the page in one movement, and a video that plays goes on playing.
- **The mouse wheel** takes pages and lists along instead of jumping. It goes as far as before; touchpads are as they were.
- *Next video* with very large (4K) videos is still a little uneven.
- Phone videos that are stored turned, and HDR videos, show one still picture during such a movement; the sound goes on.
- **Repaired:** closing Activity after leaving Player's full screen could end in an error.
- A copy run from the project folder shows a new logo by itself.
- As before, **Settings, App, Animations** switches all movements off.

## v.0.5.0 — 2026-12-27

- **Settings, App, Look:** the app can look different now. *Monochrome* is black, white and grey, with round keys and the pages as tabs with small
  pictures. It works in light and dark and is put on at once, without a restart. *Monitors*, the look so far, stays as it is, and the app keeps it
  until you choose the other one.
- **A new logo:** the four frames are black, white and grey now, on a square with round corners. Windows may show the old one for a while.

## v.0.4.3 — 2026-12-26

- The notices about other people's work in the app are complete: OpenSSL and Mesa were missing. A part the app does not need was left out.
- The README explains every page under Extras.

## v.0.4.2 — 2026-12-23

- **Player**, **Trim** and other pages with a preview: 4K videos play much more smoothly there. **Adjust** is as before.

## v.0.4.1 — 2026-12-23

- **Player** and **Library:** with Activity open, the page's scroll bar no longer comes and goes without an end at a few widths of the window.
- **Player:** in full screen, Tab brings the controls back while they are hidden.

## v.0.4.0 — 2026-12-23

- **Player:** a new page that plays videos and music, with a queue, full screen, a small window that stays on top of the others, an equalizer, speed,
  sound tracks and the subtitles in the file. F1 lists its keys.
- Files opened with the app ("Open with", a double-click) now go to the Player. "Send to" brings them from there to another page.
- **Subtitles:** *Write from speech* writes down what is said in a video. It works on your computer: no video and no sound leaves it. The first time it
  fetches Whisper (200 MB or more) and asks before.
- **Subtitles:** every line can be corrected: other words, earlier or later, split, deleted, and each step taken back.
- **Subtitles:** an arrow among the words is no longer counted as a line that could not be read, and *Burn in* names one of its own fonts for every
  line of an ASS file, also when the file's styles are missing or broken.
- **Subtitles:** *Burn in* shows curly brackets and backslashes among the words as they are, also next to Arabic and other scripts and before italics.
- **Subtitles:** words that follow a drawing on the same line of an ASS file are no longer missing.
- **Trim:** a part can no longer be moved while it is being saved. The app took the new marks for saved ones and did not ask before it closed.
- **Convert**, **Join** and **Library:** at certain heights of the window the scroll bar of the list came and went without an end, with errors or worse.
  This is over.
- **Library:** *Save a copy* takes long titles in MKV, WebM and AVI too. It failed there from about 250 letters, fewer with accents.
- **Library:** sorting a list of thousands of videos no longer stops the window for many seconds while all of them are chosen.
- **Keyboard:** you can now see where you are on the filled buttons (the main action, the open page, the chosen part of a switch, a dialog's button): a
  ring inside the button. It shows only while you use the keyboard; with the mouse everything looks as before.
- **Keyboard:** Tab goes from the names at the top through the page to the bottom bar, instead of jumping between them.
- **Subtitles** and **Settings:** Tab leaves a list instead of going through every cell in it.
- **MPG and MPEG files:** the preview reaches the very end, and joined clips no longer stand still for a moment between them.
- **M2V files:** the preview and pictures show the moment you ask for; they could be seconds off.
- **Old phone videos (3G2 with H.263):** a lossless cut works now; it is saved as a MOV file.
- **Trim** and every page with a preview: opening a video no longer stops the window for a moment (Windows).
- **TV recordings (TS):** the preview shows moving pictures from the start, not a still one first.

## v.0.3.0 — 2026-12-23

Eight new pages: four for videos, four in Extras.

- **Library:** your folders of videos as a list, with title, year, show, cover, length, codec and size. It shows what is inside a file and why it may
  not play on a phone or TV. Title, year, show, season, episode and cover can be changed; that makes a copy, your original stays as it is.
- **Adjust:** turn, crop, resize, speed (the sound keeps its pitch) and sound (louder, quieter, evened out, none, or another file), with a live
  picture of the result. Everything is done in one go from the original. When only the sound changes, the picture is copied.
- **Join:** clips become one video, in the order you drag them into. Clips that match are copied without losing quality; otherwise each one is
  converted once. The page says which, and why, before it starts.
- **Subtitles:** put a subtitle file into a video so that it can be switched on and off, burn the words into the picture, or take subtitles out as a
  file. SRT, VTT and ASS.
- **Image converter** (Extras): HEIC, WebP, AVIF, JPG and PNG from one into the other, many at a time, also under a size you choose.
- **Remove private info** (Extras): shows what a photo, video or sound file tells about you (place, device, dates, names) and saves a copy without it.
- **Colour palette** (Extras): the main colours of a picture or video frame, to copy or save.
- **Size calculator** (Extras): how long a video can be under a size, or how big a length gets.
- **Convert:** *Save next to the originals* (More options) puts each new video into the folder of its original. Nothing is replaced. The line at the
  bottom of the window says so while it is on.
- **Sound:** the newest ffmpeg can get stuck for good while making AAC sound with one channel (mono) at a high rate. The app never asks for that.
- **GIFs & frames** and **Trim:** the message about a file that could not be opened goes away while the next one opens.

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
