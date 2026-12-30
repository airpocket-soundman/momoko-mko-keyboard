#!/usr/bin/env python3
"""momoko MKO keyboard - under-board case (SolidCraft, sketch-based).

Edit PARAMS below, re-run:  python3 make_case.py [rev5|rev4b]
Then build with SolidCraft CLI (rev4b: the same without "-rev5"):
  solidcraft-cli run case-rev5.json --save mko-case-rev5.sc --out mko-case-rev5.stl
  solidcraft-cli run assembly-rev5.json --save mko-case-assembly-rev5.sc

The two board revisions need different cases: rev 5 moved the K-O
screw hole and has larger capacitors (C2 reaches over the M-K boss).

Coordinate system: origin at the board outline's south-west bounding
corner, X east, Y north (USB end at +Y), Z=0 at the case bottom.
Board underside sits at Z = floor_t + cavity_depth, board top 1.6mm
above that, case rim rim_above above the underside plane.

Board data read from ../momoko-mko.kicad_pcb (KiCad coords, Y down)
and ../README.md; the outline and keys are the same in both revisions:
  outline (KiCad): (13.975,71.025) (36.025,71.025) (36.025,51.975)
    (45.55,51.975) (45.55,32.925) (59.838,32.925) (59.838,10.875)
    (37.788,10.875) (37.788,29.925) (23.5,29.925) (23.5,48.975)
    (13.975,48.975)  -> 45.863 x 60.15mm staircase, 1.6mm thick
  keys (KiCad): M (25,60) K (34.525,40.95) O (48.813,21.9)
  M2 holes phi2.2 NPTH (KiCad): M-K (29.7625,50.475),
    K-O (43.54,34.40) on rev5, (42.65,33.28) on rev4b
  C2 (rev5, 1206): nearest pad edge at case y=22.77, x 14.75..16.55
  XIAO (KiCad centre (48.813,21.375), 17.8 x 21mm, USB end flush
    with board top edge): case coords x 25.938..43.738,
    y 39.15..60.15, USB-C centre x 34.838.
  Underside protrusion (README): castellated ~3.5mm, pin-header
    (required when O LED is populated) ~7mm. cavity_depth 7.6mm
    covers the header build with 0.6mm to spare; LEDs protrude
    ~1.8mm, switch solder tails less.

Case structure (one named sketch + one feature per unit):
  OuterProfile  -> Outer       staircase outline offset wall+clearance,
                               plus strap ear on the +X side near the
                               top (right of the USB, per user)
  CavityProfile -> Cavity      board outline offset clearance, cut
                               from floor top to above the rim
  BossProfile   -> Bosses      2x phi5 M2 bosses in one sketch,
                               floor top -> board underside
  BossTrimProfile -> BossXiaoTrim  flats the K-O boss at y=38.85 so
                               it cannot touch the XIAO south edge
                               (y=39.15; the phi2.2 hole edge itself
                               stops 0.3mm short, a phi5 boss would
                               not)
  BossC2TrimProfile -> BossC2Trim  (rev5) flats the top 2.5mm of the
                               M-K boss at y=22.4, clear of C2's pad
                               and solder
  ScrewHolePts  -> PilotHoles  2x phi1.6 pilot holes for M2
                               self-tapping screws from above
  StrapHoleProfile -> StrapHole  phi4.2 through the ear (vertical)
  UsbNotchProfile  -> UsbNotch   notch in the top (+Y) wall,
                               11.7 wide centred on the USB-C,
                               floor top -> above rim
  EarTrimProfile -> EarTrim      strap ear trimmed to ear_h=11.0
                               (board top +0.2) while the wall
                               rises to board top +10.0, 1.2 below
                               the keycap skirt at rest
  (fillet)      -> OuterCorners  r2.0 on convex vertical corners
"""
import json, os, sys

REV = sys.argv[1] if len(sys.argv) > 1 else "rev5"
if REV not in ("rev5", "rev4b"):
    sys.exit("usage: make_case.py [rev5|rev4b]")
SUFFIX = "-rev5" if REV == "rev5" else ""

PARAMS = dict(
    wall=2.6,          # case wall thickness (thickened per user)
    clearance=0.3,     # board outline -> cavity wall, per side
    floor_t=1.6,       # case floor thickness
    cavity_depth=7.6,  # floor top -> board underside (XIAO header ~7)
    board_t=1.6,
    rim_above=11.6,    # wall top above board underside = board top +10.0,
    # 1.2 below the keycap skirt at rest (~11.2 above board top:
    # plate top 5.0 + cap rim 6.2, MX stack); cap edge is 1.575
    # clear of the cavity wall, so a pressed cap (4mm travel)
    # still cannot touch the wall
    boss_d=5.0,        # M2 boss outer diameter
    pilot_d=1.6,       # M2 self-tapping pilot hole
    strap_d=4.2,       # strap / keyring hole
    corner_r=2.0,
    ear_h=11.0,        # strap ear trimmed to this height (board top +0.2)
)
# make_snap_case.py runs this file with "snap": the same case with the
# wall top level with the board top and no screw holes, for the
# two-part version.
SNAP = sys.argv[2:3] == ["snap"]
if SNAP:
    PARAMS["rim_above"] = PARAMS["board_t"]
    PARAMS["ear_h"] = 10.0
    SUFFIX += "-snap"
P = PARAMS
off = P["wall"] + P["clearance"]     # 1.9 outline -> outer
clr = P["clearance"]
total_h = P["floor_t"] + P["cavity_depth"] + P["rim_above"]   # 20.8
board_under = P["floor_t"] + P["cavity_depth"]                # 9.2

# board outline, case coords (see header)
BOARD = [(0, 0), (22.05, 0), (22.05, 19.05), (31.575, 19.05),
         (31.575, 38.1), (45.863, 38.1), (45.863, 60.15),
         (23.813, 60.15), (23.813, 41.1), (9.525, 41.1),
         (9.525, 22.05), (0, 22.05)]
HOLES = [(15.7875, 20.55),                     # M2, case coords
         (29.565, 36.625) if REV == "rev5" else (28.675, 37.745)]
USB_X = 34.838                                  # USB-C centre
STRAP = (51.2, 54.5)                            # strap hole centre

def offset_outline(d):
    """Orthogonal staircase outline offset outward by d."""
    return [(-d, -d), (22.05 + d, -d), (22.05 + d, 19.05 - d),
            (31.575 + d, 19.05 - d), (31.575 + d, 38.1 - d),
            (45.863 + d, 38.1 - d), (45.863 + d, 60.15 + d),
            (23.813 - d, 60.15 + d), (23.813 - d, 41.1 + d),
            (9.525 - d, 41.1 + d), (9.525 - d, 22.05 + d),
            (-d, 22.05 + d)]

# outer outline = offset outline with the strap ear spliced into the
# +X edge of the O cell (y 50..59, out to x 54.8)
def outer_pts(d):
    o = offset_outline(d)
    return (o[:6]
            + [(45.863 + d, 50.0), (54.8, 50.0), (54.8, 59.0),
               (45.863 + d, 59.0)]
            + o[6:])
OUTER = outer_pts(off)
CAVITY = offset_outline(clr)

cmds = []
def C(command, **params): cmds.append({"command": command, "params": params})
def Cd(command, params): cmds.append({"command": command, "params": params})

for k, v in P.items():
    C("parameters.add", name=k, expression=f"{v} mm")

def sketch(name, plane="XY", offset=None):
    p = {"plane": plane, "name": name}
    if offset is not None:
        p["offset"] = offset
    C("sketch.create", **p)

def polyline(pts, pts_fn=None, d_expr=None):
    """Closed axis-aligned staircase profile, fully dimensioned:
    H/V constraint on every segment, a length dimension on all but
    one horizontal and one vertical segment (closure supplies the
    last two), first point located from the origin. With pts_fn /
    d_expr, segment lengths become expressions in d_expr (e.g.
    "wall + clearance") so the wall parameter drives the profile
    inside SolidCraft, not only in this script."""
    C("sketch.line", points=[list(p) for p in pts], closed=True)
    n = len(pts)
    skipped = {"h": False, "v": False}
    for i in range(n):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % n]
        horiz = (y0 == y1)
        C("sketch.constraint.horizontal" if horiz
          else "sketch.constraint.vertical", line=f"l{i+1}")
        kind = "h" if horiz else "v"
        if not skipped[kind]:
            skipped[kind] = True       # closure determines this one
            continue
        length = abs(x1 - x0) + abs(y1 - y0)
        if pts_fn is not None:
            def seg_len(pp):
                ax, ay = pp[i]; bx, by = pp[(i + 1) % n]
                return abs(bx - ax) + abs(by - ay)
            a = seg_len(pts_fn(0))
            coeff = seg_len(pts_fn(1)) - a
            value = (f"{round(a, 4)} + {round(coeff, 4)}*({d_expr})"
                     if coeff else round(length, 4))
        else:
            value = round(length, 4)
        C("sketch.dimension", entities=[f"l{i+1}"], value=value)
    locate = d_expr if d_expr is not None else None
    C("sketch.dimension", entities=["origin", "l1.start"],
      type="horizontal",
      value=locate if locate else abs(pts[0][0]))
    C("sketch.dimension", entities=["origin", "l1.start"],
      type="vertical",
      value=locate if locate else abs(pts[0][1]))

def rect(p0, p1, width, height):
    Cd("sketch.draw.dimensioned", dict(
      command="sketch.rectangle.two_point",
      params={"p0": list(p0), "p1": list(p1)},
      dimensions={"width": width, "height": height}, locate=True))

def circle(center, diameter, diameter_expr=None):
    Cd("sketch.draw.dimensioned", dict(
      command="sketch.circle.center",
      params={"center": list(center), "diameter": diameter},
      dimensions={"diameter": diameter_expr if diameter_expr is not None
                  else diameter},
      locate=True))

def extrude(sketch_name, name, distance, operation=None, body_name=None):
    C("sketch.finish")
    p = {"sketch": sketch_name, "distance": distance, "name": name}
    if operation:
        p["operation"] = operation
        p["targets"] = ["Case"]
    if body_name:
        p["body_name"] = body_name
    C("solid.extrude", **p)

# --- 1. outer solid ---------------------------------------------------
sketch("OuterProfile")
polyline(OUTER, outer_pts, "wall + clearance")
extrude("OuterProfile", "Outer", "floor_t + cavity_depth + rim_above",
        body_name="Case")

# --- 2. cavity ---------------------------------------------------------
sketch("CavityProfile", offset="floor_t")
polyline(CAVITY, offset_outline, "clearance")
extrude("CavityProfile", "Cavity", "cavity_depth + rim_above + 1",
        operation="cut")

# --- 3. M2 bosses + XIAO trim ------------------------------------------
sketch("BossProfile", offset="floor_t")
for hx, hy in HOLES:
    circle((hx, hy), P["boss_d"], "boss_d")
extrude("BossProfile", "Bosses", "cavity_depth", operation="join")
# flat the K-O boss at y=38.85 (XIAO south edge y=39.15)
sketch("BossTrimProfile", offset="floor_t")
rect((25.0, 38.85), (32.5, 40.5), 7.5, 1.65)
extrude("BossTrimProfile", "BossXiaoTrim", "cavity_depth",
        operation="cut")

if REV == "rev5":
    # C2's pad edge is at y=22.77, inside the phi5 boss (top y=23.05)
    sketch("BossC2TrimProfile", offset="floor_t + cavity_depth - 2.5")
    rect((12.5, 22.4), (19.0, 23.5), 6.5, 1.1)
    extrude("BossC2TrimProfile", "BossC2Trim", 2.5, operation="cut")

# --- 4. M2 pilot holes ---------------------------------------------------
if not SNAP:
    sketch("ScrewHolePts", offset="floor_t + cavity_depth")
    for i, (hx, hy) in enumerate(HOLES):
        C("sketch.point", point=[hx, hy])
        C("sketch.dimension", entities=["origin", f"p{i+1}"],
          type="horizontal", value=hx)
        C("sketch.dimension", entities=["origin", f"p{i+1}"],
          type="vertical", value=hy)
    C("sketch.finish")
    C("solid.hole", sketch="ScrewHolePts", diameter="pilot_d",
      type="simple", depth=5, targets=["Case"], name="PilotHoles")

# --- 5. strap hole through the ear ---------------------------------------
sketch("StrapHoleProfile", offset=-1)
circle(STRAP, P["strap_d"], "strap_d")
extrude("StrapHoleProfile", "StrapHole",
        "floor_t + cavity_depth + rim_above + 2", operation="cut")

# --- 6. USB-C notch in the top wall ---------------------------------------
# XZ plane: sketch x = +X, y = -Z, normal +Y; sketch at y=59,
# cut 5 deep through the top wall (inner y=60.45, outer y=62.05).
# 11.7 wide centred on USB_X=34.838; z from floor top to above rim.
sketch("UsbNotchProfile", plane="XZ", offset=59)
rect((USB_X - 5.85, -(total_h + 1)), (USB_X + 5.85, -P["floor_t"]),
     11.7, total_h + 1 - P["floor_t"])
extrude("UsbNotchProfile", "UsbNotch", 5, operation="cut")

# --- 7. trim strap ear to ear_h (wall rises to the keycap skirt,
#        the ear stays low so a keyring can still thread it) -------------
sketch("EarTrimProfile", offset="ear_h")
rect((45.863 + off, 49.8), (55.5, 59.2), 55.5 - (45.863 + off), 9.4)
extrude("EarTrimProfile", "EarTrim",
        "floor_t + cavity_depth + rim_above - ear_h + 1",
        operation="cut")

# --- 8. rounded convex vertical corners -----------------------------------
zm = total_h / 2
convex = [(-off, -off), (22.05 + off, -off), (31.575 + off, 19.05 - off),
          (45.863 + off, 38.1 - off), (54.8, 50.0), (54.8, 59.0),
          (45.863 + off, 60.15 + off), (23.813 - off, 60.15 + off),
          (9.525 - off, 41.1 + off), (-off, 22.05 + off)]
C("solid.fillet", body="Case", radius="corner_r", name="OuterCorners",
  edges=[[x, y, zm] for x, y in convex])

C("appearance.assign", bodies=["Case"], color="#e8e4da")

here = os.path.dirname(os.path.abspath(__file__))
with open(os.path.join(here, f"case{SUFFIX}.json"), "w") as f:
    json.dump({"commands": cmds}, f, indent=1)

# --- assembly variant: board / XIAO / switches / keycaps as reference
ref = list(cmds)
def R(command, **params): ref.append({"command": command, "params": params})
# board (staircase profile extrude)
R("sketch.create", plane="XY", name="BoardProfile",
  offset="floor_t + cavity_depth")
ref.append({"command": "sketch.line",
            "params": {"points": [list(p) for p in BOARD],
                       "closed": True}})
R("sketch.finish")
R("solid.extrude", sketch="BoardProfile", distance="board_t",
  name="Board", body_name="Board_ref")
R("appearance.assign", bodies=["Board_ref"], color="#14663c")
def rbox(name, l, w, h, corner, color):
    R("solid.box", length=l, width=w, height=h, corner=list(corner),
      operation="new", name=name, body_name=name)
    R("appearance.assign", bodies=[name], color=color)
# XIAO on pin headers: underside protrusion ~7mm total
rbox("Xiao_ref", 17.8, 21.0, 6.4, (25.938, 39.15, board_under - 7.0),
     "#222222")
rbox("UsbC_ref", 8.9, 7.5, 3.26, (USB_X - 4.45, 52.65, board_under - 7.0),
     "#888888")
for name, (kx, ky) in zip("MKO", [(11.025, 11.025), (20.55, 30.075),
                                  (34.838, 49.125)]):
    rbox(f"Switch{name}_ref", 15.6, 15.6, 11.6,
         (kx - 7.8, ky - 7.8, board_under + P["board_t"]), "#3a3a3a")
    rbox(f"Keycap{name}_ref", 18.3, 18.3, 9.5,
         (kx - 9.15, ky - 9.15, board_under + P["board_t"] + 11.2),
         "#f2ede2")
with open(os.path.join(here, f"assembly{SUFFIX}.json"), "w") as f:
    json.dump({"commands": ref}, f, indent=1)
print(f"wrote case{SUFFIX}.json, assembly{SUFFIX}.json")
