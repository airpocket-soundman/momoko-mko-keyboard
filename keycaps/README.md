# MKO keycaps (SolidCraft)

M / K / O keycaps for the momoko MKO keyboard, MX-compatible stem
(Gateron Red assumed), letter engraved on the top face.
Created 2026-12-25; letter revised the same day (one size
smaller, bolder stroke), then again (one size smaller again,
dished top), then again (dish spread over the full top face).

## Dimensions and basis

- Key pitch 19.05mm (1U), centres M (0,0), K (+9.525,+19.05),
  O (+23.813,+38.10) from `../README.md` / `../momoko-mko.kicad_pcb`.
  Neighbouring caps are one pitch apart in Y.
- Cap: skirt 18.0×18.0mm (standard 1U, 1.05mm gap between skirt
  edges), top face 15.0×15.0mm, height 10.0mm, wall 1.4mm,
  top thickness 2.4mm at the rim, corner fillet r1.5.
- Revised case wall rises to board top +10.0mm, 1.2mm below the
  skirt at rest (board top +11.2mm); cap edge is ~1.6mm clear of
  the case cavity wall, so the cap cannot touch the wall even
  fully pressed (4mm travel). See `../case/make_case.py`.
- Top: dished like a normal keycap — a spherical (saucer) hollow
  across the whole 15×15mm top face, no flat rim ring left.
  `dish_r` is an expression, `cap_top/sqrt(2) -
  corner_r*(sqrt(2)-1)` = 9.99mm, the radius of the corner-arc
  midpoints, so the sphere passes through the corners at the
  full 10.0mm height and the centre sits `dish_depth` = 1.0mm
  below them (sphere radius 50.4mm). Edge midpoints are 0.44mm
  below the corners (z=9.56mm), so the centre is 0.56mm below
  the edge midpoints — about the same finger feel as the
  earlier r6.8mm / 0.5mm dish. The old r0.6 top-rim fillet is
  gone because the dish reaches the perimeter; the sphere meets
  the tapered side walls at an obtuse angle (~99°), so the rim
  edge is defined but not knife-sharp.
- Letter: engraved 0.7mm deep following the dish at uniform
  depth (letter prism intersected with the shell between the
  dish surface and that surface dropped by `letter_depth`),
  cap height 9.0mm on the 15mm top face, Noto Sans ExtraBold
  (the SolidCraft built-in font has no bold weight;
  `NotoSans-ExtraBold.ttf` is bundled in this folder and
  referenced by relative path — keep it beside the `.sc`
  files). Centred per measured glyph metrics; widest glyph (M)
  is 9.9mm wide, ~2.5mm margin each side, corners at r=6.7mm
  well inside the full-face dish. Top thickness was raised
  1.8 → 2.4mm for the deeper dish; material left under the
  groove at the centre is 2.4 - 1.0 - 0.7 = 0.7mm; do not raise
  `dish_depth` + `letter_depth` toward the 2.4mm top thickness.
  Note: the user's wording for the letter style was garbled in
  speech recognition, so engraving was chosen as the default;
  change `Letter` from cut to join in `make_keycaps.py` for
  raised letters.
- Stem socket: Cherry MX keycap specification cross 4.1mm span /
  1.17mm arm width (Deskthority keycap mount reference); switch
  stem cross 4.0mm across, arms ~1.1 / ~1.3mm. Printed socket is
  opened by `stem_clearance` (default +0.15mm for FDM):
  4.25mm span × 1.32mm arm, depth 4.2mm from the skirt plane,
  in a phi5.6mm post. For resin reduce `stem_clearance` to
  ~0.05mm; if the socket will not seat, increase it.

## Files

- `keycap-M.sc` / `keycap-K.sc` / `keycap-O.sc` — single caps,
  sketch-based history, parameters adjustable
- `keycap-M.stl` / `keycap-K.stl` / `keycap-O.stl` — print files
- `mko-keycaps.sc` / `mko-keycaps.stl` / `mko-keycaps.step` —
  all three in a row (21mm spacing)
- `make_keycaps.py` — generator; edit PARAMS and re-run, then
  rebuild with solidcraft-cli (commands in the script header)
- `NotoSans-ExtraBold.ttf` — letter font (bundled, see above)
- `render-keycaps-iso-v5.png`, `render-keycaps-top-v5.png`,
  `render-keycap-M-section-v5.png` (half-section),
  `render-keycap-M-bottom.png`

## Print notes / unverified

- Not yet printed or test-fitted on a real Gateron switch;
  socket fit depends on printer calibration (`stem_clearance`).
- Suggested orientation: top face down (letter groove bridges
  over), or upright with supports inside the cavity.
- LED shine-through is not provided; the engraved letter will
  not light up. The board LEDs still glow around the switch.
