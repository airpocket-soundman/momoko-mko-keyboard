#!/usr/bin/env python3
"""momoko MKO keyboard - keycaps M/K/O (SolidCraft, sketch-based).

Edit PARAMS below, re-run:  python3 make_keycaps.py
Then build with SolidCraft CLI (see README.md), e.g.
  solidcraft-cli run keycap-M.json --save keycap-M.sc --out keycap-M.stl
  solidcraft-cli run mko-keycaps.json --save mko-keycaps.sc \
      --out mko-keycaps.stl --out mko-keycaps.step

Coordinate system per cap: origin at the switch centre, Z=0 at the
skirt (bottom) plane, letter upright when viewed from above with
+Y away from the typist (USB end of the board).

Size basis (../README.md, ../momoko-mko.kicad_pcb):
  key pitch 19.05mm (1U), centres M (0,0), K (+9.525,+19.05),
  O (+23.813,+38.10) - staggered, so neighbouring caps are one
  pitch apart in Y.  cap_base 18.0mm leaves 1.05mm between skirt
  edges in Y and matches a standard 1U cap (~18mm on a 19.05 grid).
  The revised case wall rises to board top +10.0mm, 1.2mm below the
  cap skirt at rest (board top +11.2mm, ../case/make_case.py), and
  the cap edge is ~1.6mm clear of the case cavity wall, so an
  18.0mm cap does not touch the wall even fully pressed (4mm).

Stem socket basis: Cherry MX keycap specification socket cross
4.1mm span, 1.17mm arm width (Deskthority keycap mount reference);
switch stem cross is 4.0mm across with arms ~1.1 / ~1.3mm.
For FDM printing the socket is opened up by stem_clearance
(default +0.15mm): 4.25mm span x 1.32mm arm.  Reduce
stem_clearance toward 0.05 for resin printing, increase it if
the printed socket is too tight to seat.

Letter: engraved (cut) into the top, letter_h tall (cap height).
Revised 2026-12-25 at the user's request, twice: one size
smaller with a bolder stroke (13.0 -> 11.0mm), then one size
smaller again (11.0 -> 9.0mm) with a dished top (below).  The
built-in SolidCraft font has no bold weight, so the letter uses
Noto Sans ExtraBold, bundled next to this script as
NotoSans-ExtraBold.ttf and referenced by relative path (keep the
.ttf beside the .sc files; sketch.text accepts a .ttf path).
Glyph metrics of Noto Sans ExtraBold at height=10, measured:
  M x 1.18..12.18, K x 1.18..9.45, O x 0.77..10.38, y ~0..10
  (O overshoots to y -0.14..10.15)
used below to centre each letter; the factors scale with letter_h.
At letter_h=9 the widest glyph (M) is 9.9mm wide, leaving
~2.5mm margin each side on the 15mm top face; its corners reach
r=6.7mm from the cap centre, well inside the full-face dish.

Dish: the whole top face is dished like a normal keycap - a
spherical (saucer) hollow across the full 15x15mm top, with no
flat rim ring left (revised 2026-12-25 at the user's request;
before, the dish met the flat top at r=6.8mm).  dish_r is the
radius of the top face's farthest points, the midpoints of the
corner arcs: cap_top/sqrt(2) - corner_r*(sqrt(2)-1) = 9.99mm,
so the sphere passes through those corner points at the full
cap_h=10.0mm and the centre sits dish_depth=1.0mm below them
(edge midpoints are 0.44mm below the corners, z=9.56mm; the
centre is 0.56mm below the edge midpoints, about the same
finger feel as the earlier 0.5mm dish).  Sphere radius
R = (dish_r^2 + dish_depth^2) / (2*dish_depth) = 50.4mm at the
defaults.  Because the dish now reaches the perimeter, the old
r0.6 top-rim fillet is gone; the sphere meets the tapered side
walls at an obtuse angle (~99 degrees), so the rim edge is
defined but not knife-sharp.  The letter groove follows the
dish at uniform letter_depth: the letter prism is intersected
with the shell between the dish surface and the same surface
dropped by letter_depth, and that is cut from the cap.
top_t was raised 1.8 -> 2.4mm for the deeper full-face dish;
material left under the groove at the centre is
top_t - dish_depth - letter_depth = 2.4 - 1.0 - 0.7 = 0.7mm
(over the stem boss); do not raise dish_depth + letter_depth
toward top_t.

Structure per cap (one named sketch + one feature per unit):
  BaseProfile/TopProfile -> CapBody   loft 18.0 -> 15.0 square
  InnerBase/InnerTop     -> Cavity    loft cut, wall 1.4, top 1.8
  BossProfile            -> StemBoss  phi5.6 post, skirt -> ceiling
  CrossProfile           -> StemSocket cross cut, stem_depth deep
  (fillet)               -> Corners
  DishProfile            -> Dish      revolve cut, full-face dish
  LetterProfile          -> LetterPrism  letter tool body
  LetterShellProfile     -> LetterShell  revolve intersect, shell
  (combine cut)          -> Letter    engraved M / K / O
"""
import json, os

PARAMS = dict(
    cap_base=18.0,       # skirt outer size (1U, pitch 19.05)
    cap_top=15.0,        # flat top face size
    cap_h=10.0,          # skirt plane -> top face
    wall=1.4,            # side wall thickness at the skirt
    top_t=2.4,           # top thickness at rim (cavity ceiling)
    corner_r=1.5,        # vertical corner fillet
    boss_d=5.6,          # stem post diameter (moulded caps ~5.5)
    stem_span=4.1,       # MX socket cross span (Cherry spec)
    stem_arm=1.17,       # MX socket arm width (Cherry spec)
    stem_clearance=0.15, # extra opening for FDM printing
    stem_depth=4.2,      # socket depth from the skirt plane
    letter_h=9.0,        # engraved letter cap height
    letter_depth=0.7,    # engraving depth, follows the dish
    # dish reaches the top-face corners (corner-arc midpoints);
    # expression, so it follows cap_top / corner_r (see header)
    dish_r="cap_top / sqrt(2) - corner_r*(sqrt(2)-1)",
    dish_depth=1.0,      # centre depth below the corner points
)
P = PARAMS

# bold letter font, bundled beside this script (see header)
LETTER_FONT = "NotoSans-ExtraBold.ttf"

# glyph centre, as a fraction of letter_h (see header)
GLYPH_CX = {"M": 0.6681, "K": 0.5315, "O": 0.5574}


def cap_commands(letter, cx=0.0, suffix=""):
    """Commands for one cap centred at x=cx. Feature/sketch/body
    names get `suffix` so three caps can share one design."""
    cmds = []
    def C(command, **params):
        cmds.append({"command": command, "params": params})
    body = f"Keycap{letter}{suffix}"

    def sketch(name, offset=None):
        p = {"plane": "XY", "name": name + suffix}
        if offset is not None:
            p["offset"] = offset
        C("sketch.create", **p)

    def square(size_expr, size_val):
        # centred square, dimensioned by expression
        cmds.append({"command": "sketch.draw.dimensioned", "params": {
            "command": "sketch.rectangle.center",
            "params": {"center": [cx, 0],
                       "corner": [cx + size_val / 2, size_val / 2]},
            "dimensions": {"width": size_expr, "height": size_expr},
            "locate": True}})

    # 1. outer body: loft skirt square -> top square
    sketch("BaseProfile")
    square("cap_base", P["cap_base"])
    C("sketch.finish")
    sketch("TopProfile", offset="cap_h")
    square("cap_top", P["cap_top"])
    C("sketch.finish")
    C("solid.loft", sections=[{"sketch": "BaseProfile" + suffix},
                              {"sketch": "TopProfile" + suffix}],
      name="CapBody" + suffix, body_name=body)

    # 2. underside cavity: loft cut, wall at skirt, ceiling top_t
    sketch("InnerBase")
    square("cap_base - 2*wall", P["cap_base"] - 2 * P["wall"])
    C("sketch.finish")
    # inner size at the ceiling keeps ~wall thickness against the
    # tapered outer wall: outer there is cap_base - (cap_base-cap_top)
    # *(cap_h-top_t)/cap_h, minus 2*wall
    inner_top = (P["cap_base"] - (P["cap_base"] - P["cap_top"])
                 * (P["cap_h"] - P["top_t"]) / P["cap_h"]
                 - 2 * P["wall"])
    sketch("InnerTop", offset="cap_h - top_t")
    square("cap_base - (cap_base-cap_top)*(cap_h-top_t)/cap_h - 2*wall",
           inner_top)
    C("sketch.finish")
    C("solid.loft", sections=[{"sketch": "InnerBase" + suffix},
                              {"sketch": "InnerTop" + suffix}],
      operation="cut", targets=[body], name="Cavity" + suffix)

    # 3. stem post (boss), skirt plane -> cavity ceiling
    sketch("BossProfile")
    cmds.append({"command": "sketch.draw.dimensioned", "params": {
        "command": "sketch.circle.center",
        "params": {"center": [cx, 0], "diameter": P["boss_d"]},
        "dimensions": {"diameter": "boss_d"}, "locate": True}})
    C("sketch.finish")
    C("solid.extrude", sketch="BossProfile" + suffix,
      distance="cap_h - top_t", operation="join", targets=[body],
      name="StemBoss" + suffix)

    # 4. MX cross socket, cut up from below the skirt plane
    sketch("CrossProfile", offset=-1)
    span = P["stem_span"] + P["stem_clearance"]
    arm = P["stem_arm"] + P["stem_clearance"]
    for w_expr, h_expr, w, h in [
            ("stem_span + stem_clearance", "stem_arm + stem_clearance",
             span, arm),
            ("stem_arm + stem_clearance", "stem_span + stem_clearance",
             arm, span)]:
        cmds.append({"command": "sketch.draw.dimensioned", "params": {
            "command": "sketch.rectangle.center",
            "params": {"center": [cx, 0], "corner": [cx + w / 2, h / 2]},
            "dimensions": {"width": w_expr, "height": h_expr},
            "locate": True}})
    C("sketch.finish")
    C("solid.extrude", sketch="CrossProfile" + suffix,
      distance="stem_depth + 1", operation="cut", targets=[body],
      name="StemSocket" + suffix)

    # 5. fillet: slanted corners.  No top-rim fillet: the dish
    # (next) spans the whole top face out to the perimeter.
    mid = (P["cap_base"] + P["cap_top"]) / 4   # corner edge midpoint xy
    C("solid.fillet", body=body, radius="corner_r",
      name="Corners" + suffix,
      edges=[[cx + sx * mid, sy * mid, P["cap_h"] / 2]
             for sx in (1, -1) for sy in (1, -1)])

    # 6. dished top: spherical hollow revolved about the cap axis.
    # Profile sketch on YZ (offset cx along +X): sketch x = radius
    # from the cap axis, sketch y = world Z.  Arc through centre
    # point, mid point and rim point of the sphere
    # R = (dish_r^2 + dish_depth^2) / (2*dish_depth); the depth at
    # radius r is sqrt(R^2-r^2) - sqrt(R^2-dish_r^2).
    R = "((dish_r^2 + dish_depth^2) / (2*dish_depth))"
    mid_depth = (f"(sqrt({R}^2 - (dish_r/2)^2)"
                 f" - sqrt({R}^2 - dish_r^2))")
    def dish_sketch(name):
        C("sketch.create", plane="YZ", name=name + suffix, offset=cx)
    dish_sketch("DishProfile")
    C("sketch.arc.three_point",
      start=["0", "cap_h - dish_depth"],
      through=["dish_r/2", f"cap_h - {mid_depth}"],
      end=["dish_r", "cap_h"])
    C("sketch.line", points=["a1.end",
                             ["dish_r", "cap_h + 2 mm"],
                             ["0", "cap_h + 2 mm"],
                             "a1.start"])
    C("sketch.finish")
    C("solid.revolve", sketch="DishProfile" + suffix, axis="y",
      angle=360, operation="cut", targets=[body],
      name="Dish" + suffix)

    # 7. engraved letter following the dish at uniform depth:
    # letter prism intersected with the shell between the dish
    # surface and that surface dropped by letter_depth, then cut.
    sketch("LetterProfile",
           offset="cap_h - dish_depth - letter_depth - 1 mm")
    C("sketch.text", text=letter, font=LETTER_FONT,
      at=[f"{cx} mm - {GLYPH_CX[letter]}*letter_h", "-0.5*letter_h"],
      height="letter_h")
    C("sketch.finish")
    tool = f"LetterTool{letter}{suffix}"
    C("solid.extrude", sketch="LetterProfile" + suffix,
      distance="dish_depth + letter_depth + 2 mm", operation="new",
      body_name=tool, name="LetterPrism" + suffix)
    dish_sketch("LetterShellProfile")
    C("sketch.arc.three_point",
      start=["0", "cap_h - dish_depth"],
      through=["dish_r/2", f"cap_h - {mid_depth}"],
      end=["dish_r", "cap_h"])
    C("sketch.line", points=["a1.end",
                             ["dish_r", "cap_h - letter_depth"]])
    C("sketch.arc.three_point",
      start=["dish_r", "cap_h - letter_depth"],
      through=["dish_r/2", f"cap_h - {mid_depth} - letter_depth"],
      end=["0", "cap_h - dish_depth - letter_depth"])
    C("sketch.line", points=["a2.end", "a1.start"])
    C("sketch.finish")
    C("solid.revolve", sketch="LetterShellProfile" + suffix, axis="y",
      angle=360, operation="intersect", targets=[tool],
      name="LetterShell" + suffix)
    C("solid.combine", target=body, tools=[tool], operation="cut",
      name="Letter" + suffix)

    C("appearance.assign", bodies=[body], color="#f2ede2")
    return cmds


def design(caps):
    cmds = [{"command": "parameters.add",
             "params": {"name": k,
                        "expression": v if isinstance(v, str)
                        else f"{v} mm"}}
            for k, v in P.items()]
    for letter, cx, suffix in caps:
        cmds += cap_commands(letter, cx, suffix)
    return {"commands": cmds}


here = os.path.dirname(os.path.abspath(__file__))
for letter in "MKO":
    with open(os.path.join(here, f"keycap-{letter}.json"), "w") as f:
        json.dump(design([(letter, 0.0, "")]), f, indent=1)
# all three in a row, 21mm apart (print plate layout / STEP)
with open(os.path.join(here, "mko-keycaps.json"), "w") as f:
    json.dump(design([("M", -21.0, "_M"), ("K", 0.0, "_K"),
                      ("O", 21.0, "_O")]), f, indent=1)
print("wrote keycap-M/K/O.json, mko-keycaps.json")
