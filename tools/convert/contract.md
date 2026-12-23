# Convert (`tools/convert/`)

**Offers** `accept_files(paths)`: videos and folders join the list, also while it works (they are then converted after the others,
with the same choices). Never refuses.

**Needs** `core.media.read`, `core.encode` (`presets`, `limits`, `make`, `engine`), `core.strip`, `core.parallel.file_workers`,
`core.words`.

**Announces** its line in the bottom bar while it works; "Send to" of a finished row hands on the new file, else the original.

**Owns** the settings section `convert` (`logic.DEFAULTS`) and the folder `Converted` in the output folder. Originals are only read.

**Rules**

- One failed video never stops the others; its row says what happened and offers what helps.
- A result that fails a check is never published (`core.encode.make`).
- The limits of other companies stand in `core/encode/limits.py` only.
- There is no "save to original" here.
