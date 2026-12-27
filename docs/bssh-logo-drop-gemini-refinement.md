# BSSH logo: refine concept 02 "Drop" (Gemini follow-up)

Paste `01-bssh-drop-prompt.md` into the same Gemini chat as the 2 x 2 grid you
just produced, so the grid and concept 02 "Drop" stay in context. Then attach
files `02`-`05` from this directory. If you still have the grid image, reattach
it as `06-bssh-logo-grid.png`.

## Context

BSSH is an Android terminal for a Linux PC. The PC daemon (Blood language)
owns the pseudoterminals, so Fish and Bash sessions survive a dropped
connection and the phone reattaches to the same running process. Product
surface: one black tile, one red prompt glyph, no decoration.

In the grid you returned, concept **02 Drop** won. The owner picks it.

Rejected in the same pass, do not revisit:

- 01 Cut: too close to Termux recoloured.
- 03 Slab: outline and notch close up at 48 px.
- 04 Return: ring, arrowhead and glyph collide at 48 px.

## What is fixed for Drop

- Full-bleed black rounded-square tile, in the Termux family: `#000000` or
  `#0d1117`, state which and why.
- A thick `>` prompt caret and a cursor bar, in one blood red. Candidate reds
  `#c8102e`, `#b8262f`, `#a3141c`; another red only with justification. Report
  the chosen hex and the measured WCAG contrast ratio against the tile
  background (at least 3:1 for a graphic; give the number).
- One blood drop falling from the cursor bar or caret, restrained: a single
  drop, not a splatter, not a wound, not a dripping horror prop. It must read
  as deliberate at 48 px or it does not ship.
- Flat vector only: no gradient, no glow, no shadow, no bevel, no texture.
- Two colours total on the tile: tile background plus red glyph.
- No lettering inside the icon. `BSSH` wordmark belongs only to the banner.

## What to explore

Four Drop variants, one 2 x 2 grid, same contact-sheet treatment as last time
(512 x 512 cells, label under each, and a 48 x 48 strip in red on black and
white on black):

1. Drop hangs from the cursor bar, centred, fat and short.
2. Drop hangs off the caret's lower tail.
3. Drop merged into the cursor bar's right end, so the bar itself tapers into
   the drop.
4. Drop replaces the cursor entirely, sitting beside the caret at baseline
   height.

Vary stroke weight and drop size between cells so the comparison answers a real
question: how heavy can the glyph get before the drop turns to a speck, and how
light before the tile looks empty.

## Deliverables

1. Grid image `bssh-drop-grid.png`, 2 x 2 cells at 512 px plus the 48 px strip.
2. One recommendation with a verdict on each of the four in at most two
   sentences each, naming the winning cell.
3. SVG source in fenced blocks for the winner:
   - `logo.svg` (full colour)
   - `logo-mono.svg` (one-colour silhouette)
   - `ic_launcher_foreground.svg` (108 x 108 dp, transparent, key art inside
     the 72 x 72 dp safe zone)
   - `ic_launcher_background.svg` (solid colour)
   Give the exact safe-zone rectangle you used.
4. PNG rasters at exact sizes:
   - legacy square: 48, 72, 96, 144, 192 px
   - adaptive foreground 108 dp: 162, 243, 324, 486, 648 px
   - `ic_launcher-playstore.png`: 512 x 512 px
   - `bssh-banner.png`: 1280 x 640 px, wordmark `BSSH`, mark left, one short
     line max
   - `social-preview.png`: 1280 x 640 px replacement
5. Drop-in file map: every file to
   `android/app/src/main/res/mipmap-{mdpi,hdpi,xhdpi,xxhdpi,xxxhdpi}/` or
   `assets/`, so nothing needs renaming by hand.
6. Manifest lines to add for `android:icon` and `android:roundIcon`.
7. Banner tagline (max 8 words) and banner alt text.
8. The exact generation prompt you used for the grid, plus one prompt line per
   cell that reproduces that cell alone.

## Ask

1. Does the drop survive 48 px in every variant? Give the measured drop height
   in px at 48 px per cell, and disqualify any variant under 3 px.
2. Which cell wins, and what single change would most improve it?
3. Return the full asset set for the winner, at the exact sizes listed.
4. Verify current Android adaptive-icon and Play Store icon specs on the web;
   cite URL and read date; mark anything unconfirmed `unverified`.
5. Do not claim repository facts beyond the attached files and this brief.

## Falsifier

Which one assumption would flip your pick between cells 1-4? Name it, and say
how you would test it at 48 px.

## Attachments

Attachment set: [/tmp/web-handoff-bssh-drop-pQY3HK](/tmp/web-handoff-bssh-drop-pQY3HK)

- `02-themes.xml`: exact app colours.- `03-AndroidManifest.xml`: current manifest, no icon wired yet.
- `04-README.md`: product voice for the banner tagline and alt text.
- `05-social-preview.png`: current social card, 1280 x 640, aim to complement.
- Optional `06-bssh-logo-grid.png`: reattach your own grid image.

No secrets in any of these.
