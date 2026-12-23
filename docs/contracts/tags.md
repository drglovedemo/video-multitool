# Details in files (`core/tags/`, `core/proof/`, no Qt)

Title, year, show, season, episode and cover: read, written, and proven to be the only thing that changed.

**Offers**

- `tags.read(path) -> Details`; `tags.from_clip(clip) -> Details` (ffprobe's view, for files the app cannot read itself).
- `tags.family(path)`: 'mp4', 'mov', 'mkv', 'webm', 'avi', or '' (no place for details). `tags.stores(kind) -> frozenset` of fields.
- `tags.checked(changes)`: typed words into values that can be stored; `BadDetail` (with `.field`) says what is wrong.
  `tags.read_cover(path)`: a JPEG or PNG as `Cover`. In all changes, `None` takes a detail out.
- `tags.write(source, target, changes)`: a new file with other details. `target` must not exist; `source` is only read.
- `proof.prove(old, new, changed) -> Proven` (both SHA-256), or `Unproven` in everyday words.
- `tags.save.to_copy(...)`, `to_original(...)`, `why_not(source)`, `change_of(guard, path)`, `put_back(change, guard)`.

| File | Holds |
|---|---|
| MP4, M4V | title, year, show, season, episode, cover |
| MKV | title, year, show, season, episode, cover |
| WebM | title, year, show, season, episode |
| MOV | title, year |
| AVI | title, year |
| TS, WMV, FLV, MPG and others | nothing |

**The proof** is two looks that share no reading or writing code with `core.tags`, only its lists: kinds of files, names of details
and covers, numbers of MKV's elements. A wrong one would be wrong in both. ffprobe, which looks at picture, sound and times once more, knows none of them. The first takes both files apart and compares every part byte for
byte: stored picture and sound, times, order and number of tracks, languages, flags, chapters, attachments, subtitles, rotation, colour
and HDR data, and every place in the file that something points to. The second asks ffprobe for every packet and every fact. Only
the edited details may differ, and room that is empty. What is not known is refused, never assumed.

**Save to original is switched off** (`tags.save.TO_ORIGINALS`): the page does not show it and `to_original` refuses. It is switched on
when the proof has been reviewed independently.

**Save to original**, in this order: enough room? → new version in a temporary folder → proof → read the details back →
`OutputGuard.replace_original(expected=...)`, which takes only the proven bytes and keeps the old version. A failure, Stop, or a crash at any moment
leaves the original as it was, or the whole new version with the old one kept.

**Refused for the original** (a copy is offered, put together anew by ffmpeg where needed, and proven by its packets): MP4 in fragments,
places in boxes the app does not know when the data has to move, details in two places, live MKV without sizes, a checksum
over a whole MKV, more inside an edited MKV tag than its text, AVI without room for the new details.

**Good to know**

- ffprobe's complaints have to be the same for both files too, in the same order; only where it keeps its things in memory is left
  out. `Unproven.why` says what differs, without file names: a failing test shows it, and Library writes it to the log.
- `prove` does not check that the new details say what was asked: `save` reads them back.
- In MKV only pictures with a cover's name (cover, small_cover, cover_land, …) are the cover; other attached pictures stay. All of a
  file's cover pictures go together when the cover is changed or taken out, in MP4 too: a wide or small one left behind would still
  show the old picture. `cover_pictures(clip)` counts them, and Library's form says so before saving.
- ffprobe tells seasons and episodes above 255 wrongly in MP4 (it reads one byte); the file holds the right number.
- The original's new version is a new file. What belongs to the file and not to its content stays with the old version: creation
  date, hidden and system marks, access rights of its own, on a Mac Finder's tags and comments. A second name of the file (a hard
  link) keeps the old version; Library says so before the original is changed.
- A large file is read several times over, and saving to the original needs free room for about two more copies of it.
