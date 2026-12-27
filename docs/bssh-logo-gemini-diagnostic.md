# BSSH logo and app icon: concept selection and export brief (Gemini)

Paste `01-bssh-logo-prompt.md` into Gemini image chat, then attach files
`02`–`07` from the same directory. Files are listed at the end of this prompt.

## Question

Which single logo concept should become BSSH's Android launcher icon and its
README/social banner, and what exact SVG and PNG assets must you return so the
concept still works at 48 px, under the Android adaptive-icon mask, and inside a
1280 x 640 dark banner?

This is a decisions-and-assets request, not a mood board. One concept wins,
with the full export set behind it.

## Direction anchor

The owner has one family in mind and wants four takes inside it, not four
unrelated ideas, presented as one 2 x 2 grid.

- A terminal is the thing: the mark reads as a shell prompt (`>` plus cursor
  bar, or a prompt line inside a rounded terminal slab) before it reads as
  anything else.
- Colour is blood red on near-black, in the spirit of a red-skinned Termux.
  BSSH is built on the Blood language, so red is the product lineage, not a
  decoration.
- Familiar, not copied: a Termux user should recognise the family at arm's
  length, and no one should say it is Termux's icon recoloured. The real
  Termux icon on the owner's phone is a full-bleed black rounded square with a
  thick white `>_` prompt glyph, no border, no extra colour. BSSH needs its own
  silhouette, weight and cut on that same dark tile.
- Red may drip: at least one concept should let a blood drop fall from the
  caret or the cursor bar, as a deliberate, restrained mark - one drop, not a
  splatter. Judge honestly whether it survives 48 px, and say if it does not.

Suggested four, all on the black rounded tile, glyph in blood red:

1. Clean `>_` prompt glyph in red, no extra mark. The safe, unmistakable one.
2. `>_` with one blood drop hanging from the cursor bar or the caret tail.
3. Prompt caret fused into a phone or terminal-slab silhouette.
4. Prompt glyph with a session ring or reattach arrow, carrying the
   survives-a-drop story.

Drop or replace any of these if a stronger idea exists inside the family, and
say why.

## Constraints

- BSSH is an Android terminal for a Linux PC: phone becomes a real terminal,
  Fish/Bash sessions survive a dropped connection, phone reattaches to the same
  running process. That is the story the mark may carry, not required to carry.
- Interface is minimal and near-black. The logo must belong to that world: flat,
  sharp, quiet, no 3D, no bevels, no glow, no drop shadows, no faux Arial-rounded
  startup look.
- Palette roles, fixed:
  - canvas / icon background: `#0d1117`, or pure `#000000` for the icon if
    that reads better beside Termux; state which and why.
  - the mark: one blood red. Pick from `#c8102e`, `#b8262f`, `#a3141c`, or a
    different red only if you justify it. Give the chosen hex and the measured
    WCAG contrast ratio against the icon background (graphic needs at least
    3:1; say the number, not an estimate).
  - wordmark and supporting text in the banner: `#f0f6fc`.
  - `#58a6ff` is the app's UI accent, not a logo colour. Keep it out of the
    mark; the README banner may use it only for a hairline rule or URL text.
  - two colours per mark, maximum.
- The mark must survive as a flat one-colour silhouette (monochrome-friendly)
  and at 48 x 48 px. Show the 48 px proof in red on black and in white on
  black. A mark that only reads with fine detail fails.
- Lettering: no text inside the launcher icon itself. The wordmark `BSSH` is
  allowed only in the README/social banner.
- Android icon: adaptive icon spec, 108 x 108 dp artboard, all key art inside
  the 72 x 72 dp safe zone, foreground on transparent, background a solid
  palette colour, plus legacy raster mipmaps. Return both layer SVGs and the
  PNGs below.
- Banner: exactly 1280 x 640 px, dark canvas, wordmark `BSSH` legible at
  thumbnail width (GitHub social card is seen small), mark on the left, one
  short supporting line max.
- Do not draw fake terminal screenshots, fake window chrome, stock photos,
  emojis, or generic "code brackets + padlock" security clichés.
- Before answering, verify current Android adaptive-icon and Play Store icon
  size specs on the web. Cite the URL and the date you read it. Mark anything
  you could not confirm as `unverified` instead of filling it from memory.

## Current setup (measured 2026-12-26 19:42 EST)

| Fact | Value |
| --- | --- |
| Repository | `Kevin-Mok/bssh` (public, MIT) |
| Product name | BSSH, header renders `BSSH` |
| PC daemon | Blood 0.0.22, binary `bsshd`, sessions in a PTY registry |
| Android client | Kotlin, `com.kevinmok.bssh`, `minSdk 26`, Termux terminal view |
| App theme | `Theme.Bss`, `windowBackground #0d1117`, `textColorPrimary #f0f6fc`, `colorAccent #58a6ff` |
| Launcher icon today | none. `AndroidManifest.xml` sets no `android:icon`; only `res/values/` exists, so the app shows the default Android icon |
| Icon slots present | none (`res/mipmap-*` missing) |
| README visuals | screenshots only, no banner or wordmark at the top |
| Social preview | `assets/social-preview.png`, 1280 x 640, RGB |

Creative territory is not open: the family above is fixed. No prior logo, no
vetted conceptual anchor, nothing to match, so the four grid directions are the
first real design decision.

| Existing surface | Size | Why it matters |
| --- | --- | --- |
| `assets/social-preview.png` | 1280 x 640 | Current GitHub social card; your banner must not clash with it |
| `assets/bssh-android-terminal.png` | 1080 x 2400 | Real app UI: dark header, monospace terminal |
| `assets/bssh-list-attach.png` | 1600 x 444 | Real PC terminal output style |

## Required deliverables

1. One contact sheet image: a 2 x 2 grid, each cell 512 x 512 px on the black
   tile, concept number and one-word name under each cell, plus a thin strip
   under the grid showing every concept at 48 x 48 px in red on black and in
   white on black. Label the file `bssh-logo-grid.png`.
2. For each of the four: one sentence on the idea and one sentence on why it
   survives 48 px, in the reply text, matching the grid cell numbers.
3. One recommendation, defended against the other three in at most five
   sentences, with an explicit verdict on the blood-drop idea.
4. For the recommended concept, SVG source code in fenced blocks for:
   - full-colour mark (`logo.svg`)
   - one-colour silhouette version (`logo-mono.svg`)
   - adaptive icon foreground, 108 x 108 dp, transparent (`ic_launcher_foreground.svg`)
   - adaptive icon background, solid colour (`ic_launcher_background.svg`)
5. PNG rasters, exact pixel sizes:
   - `ic_launcher_legacy` square: 48, 72, 96, 144, 192 px
   - `ic_launcher_foreground` 108 dp: 162, 243, 324, 486, 648 px
   - Play Store icon `ic_launcher-playstore.png`: 512 x 512 px
   - README banner `bssh-banner.png`: 1280 x 640 px
   - GitHub social preview replacement `social-preview.png`: 1280 x 640 px
   State the adaptive-icon safe-zone rule you applied, in one line.
6. The exact image-generation prompt you used for the grid, and one
   prompt line per cell that would reproduce that cell alone.
7. A drop-in file map: repository path for every file, matching
   `android/app/src/main/res/mipmap-{mdpi,hdpi,xhdpi,xxhdpi,xxxhdpi}/` and
   `assets/`, so the files can be copied without renaming by hand.
8. README-ready text: one short banner tagline (max 8 words), alt text for the
   banner, and the `AndroidManifest.xml` `android:icon` / `android:roundIcon`
   attribute lines to add.

## Files to attach for context

Attachment set:
[/tmp/web-handoff-bssh-logo-QwU6bZ](/tmp/web-handoff-bssh-logo-QwU6bZ) — each
file below appears there as `02`–`07`

| File | Shows | Why it matters |
| --- | --- | --- |
| `02-README.md` | Product story, tone, ASCII architecture block | Write copy that matches the existing voice; do not invent features |
| `03-themes.xml` | Exact theme colours | Fixed palette source |
| `04-AndroidManifest.xml` | Missing icon attribute, app label | Where the icon wiring goes |
| `05-social-preview.png` | Current social card | Banner must complement, not fight it |
| `06-bssh-android-terminal.png` | Real app screen | UI look the icon must belong to |
| `07-bssh-list-attach.png` | Real terminal output | Monospace character of the product |

The owner's real Android home screen shows the Termux icon as a black
full-bleed rounded square with a thick white `>_` glyph, beside mostly
white-circle icons; the pasted screenshot could not be copied into this
attachment set, so the brief describes it instead. Ask the owner for that
screenshot if you need the pixel reference; do not invent Termux details.

These files contain no secrets and no credentials.

## Ask

1. Give the four concepts as the one 2 x 2 grid contact sheet with the 48 px
   strip, then name the winner and rule on the blood drop.
2. For the winner, return the four SVG sources and the full PNG set at the
   exact sizes listed.
3. Give the drop-in file map, the tagline, the alt text, and the manifest lines.
4. Keep the palette to the listed roles and your one chosen red everywhere;
   say where you used a neutral tint and why.
5. Cite the URLs and read dates you used for Android and Play icon specs.
   Anything unconfirmed: mark `unverified`.
6. Do not write any file outside the deliverables; do not claim anything about
   the repository that this brief and the attached files do not show.

## Falsifier

Which single assumption in this brief would have to be wrong to change your
recommendation? Name it, say what you would redesign if it fails, and how you
would test that at 48 px.

## Reuse boundaries

This brief is a snapshot of 2026-12-26. If the palette, app id, or README voice
changes, append a new snapshot section or save a new file for the new decision
instead of editing measured values in place.
