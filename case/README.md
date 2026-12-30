# MKO keyboard under-board case

3D-printable tray case under the momoko MKO board,
designed in SolidCraft (free CAD) as named, dimensioned sketches
(one sketch + one feature per unit; see `make_case.py` header for
the feature list and the board data sources).

Revision 2026-12-25 (user request): wall raised to just below the
keycap skirt so the keys no longer look like they float, and wall
thickened 1.6 -> 2.6mm.

## Which file for which board

| Board | Case |
|---|---|
| rev 5 (1206 and 0603 versions), two parts, no screws | `mko-snap-lower.*` + `mko-snap-upper.*` |
| rev 5, one part | `mko-case-rev5.*` |
| rev 4b | `mko-case.*` |

The first case was drawn from the rev 4b board. Rev 5 moved the K-O
screw hole and has larger capacitors, so `mko-case` does not fit it.
Hole centres, measured in the exported STL and compared with the drill
file `../gerbers/momoko-mko.drl` (case coordinates, mm):

| Hole | rev 5 board | `mko-case` | `mko-case-rev5` |
|---|---|---|---|
| M-K | (15.787, 20.550) | (15.784, 20.547) | (15.784, 20.547) |
| K-O | (29.565, 36.625) | (28.672, 37.742), 1.43 off | (29.562, 36.623) |

In `mko-case-rev5` the top 2.5mm of the M-K boss is also flatted at
y=22.4: on rev 5 the pad of C2 (1206) reached 0.28mm over the boss and
would have lifted the board. It now clears the pad by 0.37mm. Nothing
else changed (outline, wall, USB notch, strap ear).

## Two-part snap-fit case (rev 5, no screws)

![parts](render-snap-parts.png)

The lower case ends level with the top of the board. The upper case
overlaps the board edge by 1.2mm, presses it down and snaps into the
lower case; that also fills the space between wall and keys (2.3mm
before, 0.8mm now). Overall size is as before, 20.8mm high.

| File | Print |
|---|---|
| `mko-snap-coupon.stl` / `.3mf` | **first**: small test of the snap (two arms) with a dummy board |
| `mko-snap-lower.stl` / `.3mf` | floor down, no support |
| `mko-snap-upper.stl` / `.3mf` | already turned over, top face on the bed, no support |

`.sc` / `.step` are the editable designs (upper in its fitted position),
`mko-snap-assembly.sc` shows everything together. Generator:
`make_snap_case.py`.

![section](render-snap-section.png)

**Main dimensions (mm)**

| | |
|---|---|
| Upper case over the board edge | 1.2, pads right above the ledges of the lower case |
| Key gap | 0.8 per side |
| Snap arms | 6 (left and right of M, K, O), 10 wide, 1.2 thick, 12.4 long, inside the ring |
| Catch | 0.45, 45 degree faces |
| Preload | arms still bent 0.17 when closed; about 3N on the board |
| Seam | 0.2 open, so the ring rests on the board, not on the wall |
| Board location | two 1.95 pins in the 2.2 screw holes, wall 0.3 away |

**Key gap.** Allowance for a cap that must never rub: switch wobble at
the skirt about 0.3 (estimate), board in case up to 0.2, ring in case
0.15, print error 0.1, together about 0.75. No bar between neighbouring
keys: their skirts are only 1.05mm apart.

**Snap.** Calculated for PLA: strain 0.5%, about 16N to close, about 28N
to pull open. To open, put a nail or coin in one of the slots at the seam
(on the top edge of K and on the bottom edge of O). Hold the ring down when pulling off a keycap, a tight cap can pull
harder than the nearest arms hold. Too tight or loose: change `bead_h`
or `preload`.

**Checked in CAD** (`mko-snap-assembly.sc`, plus the keys pressed 4mm)

| Check | Result |
|---|---|
| Overlap, both parts against board, XIAO, USB plug, header tails, wires, switches, keycaps up and down | 0 |
| Overlap between the parts, closed | only at the six catches (the preload) |
| Smallest gap ring to keycap, pressed / at rest | 0.80 / 1.44mm |
| Ledges, bosses and post against solder pads under the board (1206 / 0603 version) | clear, smallest gap 0.37 / 0.76mm |
| Ledges to XIAO | 0.3mm |
| Pins against the drill file | within 0.01mm |
| Board 1.45 to 1.75mm thick | arms still pull down, catch not lost |
| Closing: contact other than the catches, 0 to 12mm open | none |
| Overhangs steeper than about 45 degrees, both parts as printed | none |

The reference parts are simple shapes: soldered tails and wires on the
board's top side were taken as 1.5mm high.

## Files

- `mko-case-rev5.sc` / `.stl` / `.3mf` / `.step`,
  `mko-case-assembly-rev5.sc`, `render-case-*-rev5.png` — rev 5 case
- `mko-case.sc` — SolidCraft design (editable history)
- `mko-case.stl` / `mko-case.step` — print / exchange exports
- `mko-case-assembly.sc` — case + board/XIAO/switch/keycap
  reference bodies (check fit visually; references are boxes,
  switch 15.6mm sq x 11.6 high, keycap 18.3mm sq with skirt
  11.2mm above board top)
- `make_case.py` — generator; edit PARAMS, re-run, then
  `solidcraft-cli run case-rev5.json --save mko-case-rev5.sc --out mko-case-rev5.stl`
  (`make_case.py rev4b` writes the rev 4b `case.json`)
- `render-case-iso-v2.png`, `render-assembly-iso-v2.png`,
  `render-assembly-front-v2.png`

## Dimensions

- Board outline 45.863 × 60.15mm staircase (from
  `../momoko-mko.kicad_pcb`), case outer = outline + 2.9mm
  (0.3 clearance + 2.6 wall): 51.66 × 65.95mm, plus the strap ear
  on the right of the O cell (overall 57.7 × 65.95mm).
- Height 20.8mm: floor 1.6 + cavity 7.6 + wall 11.6 above the
  board underside, i.e. wall top is 10.0mm above board top.
  Keycap skirt at rest sits ~11.2mm above board top (MX stack:
  plate top 5.0 above PCB + cap rim 6.2 above plate), so the
  wall stops 1.2mm below the skirt. The cap edge is 1.575mm
  clear of the cavity wall horizontally (cap edge 1.875mm inside
  the board outline, cavity wall 0.3mm outside it), so even at
  full 4mm travel the descending cap cannot touch the wall.
- Cavity depth 7.6mm covers the pin-header XIAO build
  (~7mm protrusion, required when the O LED is populated) with
  0.6mm spare; castellated build (~3.5mm) and LEDs (~1.8mm) fit
  with more room. For a slimmer castellated-only case, set
  `cavity_depth` to ~4.2 in PARAMS and rebuild.
- M2 bosses: phi5, floor to board underside, phi1.6 pilot holes
  5mm deep for M2 self-tapping screws driven from above through
  the board's phi2.2 holes (remove keycaps first). The K-O boss
  is flatted at y=38.85 so it cannot touch the XIAO south edge
  (y=39.15).
- USB-C notch in the top wall: 11.7mm wide centred on the
  connector (x=34.838), floor top to above the wall top, so a
  plug body clears even with the taller wall.
- Strap ear: right side of the O cell (y 50..59, clear of the
  USB notch), phi4.2 vertical hole for a keyring/strap. The ear
  is trimmed to 11.0mm high (board top +0.2) so a ring can still
  thread it while the wall rises to the keycaps.
- Parameters: `rim_above` (wall height) and `wall` (thickness)
  drive the design inside SolidCraft too — the outer/cavity
  sketch dimensions are expressions in `wall + clearance` /
  `clearance` (verified: wall 2.6 -> 3.2 grows the case).
  Ear trim and USB notch positions are script-generated, so for
  large wall changes re-run `make_case.py` instead.

## Unverified

- Neither rev 5 case has been printed or tried on a board. The snap
  force, the hold against USB plugging and the switch wobble are
  calculated or estimated.
- One-part case: screw heads have to pass between the switch housings (nominal gap
  3.45mm at the M-K hole), so use heads of about 3.3mm or less.
- There is no opening for the optional slide switch SW4, and no
  space has been checked for the optional LiPo cell.

- Keycap skirt height ~11.2mm above board top is the standard MX
  stack value, not measured on the actual caps (profile/row
  dependent, ±~0.8mm); if the real skirt sits lower, lower
  `rim_above`. Horizontal clearance means contact is unlikely
  either way.
- XIAO header protrusion ~7mm is from the board README, not
  measured on the assembled board; if the real stack is taller,
  raise `cavity_depth`.
- USB-C shell position/width assumed centred on the XIAO with the
  mouth flush to the board top edge (README); notch width has
  ~1.4mm spare per side over an 8.9mm shell.
- Print fit (0.3mm/side board clearance) not yet test-printed.
  The 1.575mm cap-to-wall gap may make keycap pullers awkward.
