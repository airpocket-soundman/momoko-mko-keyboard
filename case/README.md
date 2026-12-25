# MKO keyboard under-board case

3D-printable tray case under the momoko MKO board (rev4b),
designed in SolidCraft (free CAD) as named, dimensioned sketches
(one sketch + one feature per unit; see `make_case.py` header for
the feature list and the board data sources).

Revision 2026-12-25 (user request): wall raised to just below the
keycap skirt so the keys no longer look like they float, and wall
thickened 1.6 -> 2.6mm.

## Files

- `mko-case.sc` — SolidCraft design (editable history)
- `mko-case.stl` / `mko-case.step` — print / exchange exports
- `mko-case-assembly.sc` — case + board/XIAO/switch/keycap
  reference bodies (check fit visually; references are boxes,
  switch 15.6mm sq x 11.6 high, keycap 18.3mm sq with skirt
  11.2mm above board top)
- `make_case.py` — generator; edit PARAMS, re-run, then
  `solidcraft-cli run case.json --save mko-case.sc --out mko-case.stl`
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
