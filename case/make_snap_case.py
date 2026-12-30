#!/usr/bin/env python3
"""momoko MKO keyboard - two-part, screwless snap-fit case for rev 5.

  python3 make_snap_case.py        (writes snap-*.json next to this file)
  solidcraft-cli run snap-lower.json       --save mko-snap-lower.sc --out ...
  solidcraft-cli run snap-upper.json       --save mko-snap-upper.sc --out ...
  solidcraft-cli run snap-upper-print.json --out mko-snap-upper.stl ...
  solidcraft-cli run snap-coupon.json      --save mko-snap-coupon.sc --out ...
  solidcraft-cli run snap-assembly.json    --save mko-snap-assembly.sc

Coordinates as in make_case.py (Z=0 case bottom, board Z 9.2..10.8).

Lower: make_case.py's rev 5 case, wall top level with the board top.  The
board lies on ledges along its edge, the two old screw bosses and one
post; pins on the bosses go into the board's screw holes.
Upper: a ring from the seam to Z 20.8 that reaches in to `key_gap` from
the keycap skirts, so it covers 1.2mm of the board edge.  Pads under it
press on the board right above the ledges.  Six arms hang inside the
ring, 12mm long, and hook outwards into grooves in the lower wall.  The
catch faces are 45 degrees and stay `preload` short of home, so the arms
keep pulling the ring down on boards from 1.45 to 1.75mm.

Positions across a wall are given as e, the distance outwards from the
board edge: wall inside 0.3, outer face 2.9, key opening -1.225.
"""
import json, os, runpy, sys

here = os.path.dirname(os.path.abspath(__file__))
sys.argv = ["make_case.py", "rev5", "snap"]
base = runpy.run_path(os.path.join(here, "make_case.py"))
for kind in ("case", "assembly"):
    os.remove(os.path.join(here, f"{kind}-rev5-snap.json"))

KEYS = {"M": (11.025, 11.025), "K": (20.55, 30.075), "O": (34.838, 49.125)}
OUT, WALL_IN = base["off"], base["clr"]    # 2.9, 0.3
FLOOR, UNDER, BOARD_TOP = 1.6, 9.2, 10.8
SEAM = 11.0       # ring underside; 0.2 above the lower wall (= board top)
TOP = 20.8        # ring top, same as the one-part case
KEY_HALF, CAP_HALF = 11.025, 9.0   # key cell / printed skirt, from key centre

key_gap = 0.8                      # skirt edge -> ring, per side (see README)
IN = CAP_HALF + key_gap - KEY_HALF # -1.225

arm = (0.425, 1.625)               # 1.2 thick
arm_w, arm_tip, arm_root = 10.0, 5.6, 19.4
slot_in, slot_out, slot_side = -0.375, 2.075, 0.5
pocket, pocket_z = 1.775, 4.6      # lower wall face behind the arm (0.15 gap)
pocket_side = 0.2
bead_h, bead_z, bead_w = 0.6, 7.0, 8.0     # 0.45 past the wall face
preload = 0.17                     # arm still bent this much when closed
pin_d = 1.95                       # in the board's 2.2 holes
ledge_in, pad_in = -1.2, (-1.225, -0.1)

# straight wall pieces: (axis across the wall, board edge, outward sign)
ML, MR = ("x", 0.0, -1), ("x", 22.05, 1)
KL, KR = ("x", 9.525, -1), ("x", 31.575, 1)
OL, OR = ("x", 23.813, -1), ("x", 45.863, 1)
MB, MT = ("y", 0.0, -1), ("y", 22.05, 1)
KB, KT = ("y", 19.05, -1), ("y", 41.1, 1)
OB, OT = ("y", 38.1, -1), ("y", 60.15, 1)

ARMS = [(ML, 8.5), (MR, 8.5), (KL, 27.5), (KR, 28.3), (OL, 50.9), (OR, 50.9)]
# rigid tabs that centre the ring: (wall, centre along it)
TABS = [(ML, 18.5), (OR, 41.0), (MB, 11.0), (OT, 26.2), (OT, 43.4)]
tab_w, tab_z = 3.0, 8.0
# ledges under the board edge: (wall, from, to, inner e)
LEDGES = [(MB, 0.0, 22.05, ledge_in), (ML, 15.0, 22.05, ledge_in),
          (MT, 0.0, 8.0, ledge_in), (KB, 22.05, 31.575, ledge_in),
          (OL, 41.1, 44.6, ledge_in), (OL, 57.2, 60.15, ledge_in),
          (OR, 38.1, 44.6, ledge_in), (OR, 57.2, 60.15, ledge_in),
          (OB, 33.5, 45.863, -0.75)]       # XIAO's edge is at e=-1.05
POST = (12.3, 29.0, 3.5)                   # x, y, diameter
PRY = [(KT, 15.0), (OB, 39.5)]
pry_w, pry_h, pry_d = 6.0, 1.2, 1.5        # finger-nail slots at the seam


class Part:
    """Collects commands for one body."""
    def __init__(self, body, cmds=None, prefix=""):
        self.body, self.cmds, self.prefix = body, cmds if cmds is not None else [], prefix

    def c(self, command, **params):
        self.cmds.append({"command": command, "params": params})

    def prism(self, name, pts, z0, height, op):
        """Closed polygon in XY, extruded up from z0."""
        self._extrude(name, dict(plane="XY", offset=z0), pts, height, op)

    def _extrude(self, name, plane, pts, dist, op):
        name = self.prefix + name
        self.c("sketch.create", name=name + "Profile", **plane)
        self.c("sketch.line", points=[list(p) for p in pts], closed=True)
        self.c("sketch.constraint.fix",
               entities=[f"l{i + 1}" for i in range(len(pts))])
        self.c("sketch.finish")
        p = dict(sketch=name + "Profile", distance=dist, name=name)
        if op == "new":
            p.update(operation="new", body_name=self.body)
        else:
            p.update(operation=op, targets=[self.body])
        self.c("solid.extrude", **p)

    def box(self, name, x0, x1, y0, y1, z0, z1, op):
        x0, x1 = sorted((x0, x1))
        self.prism(name, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)],
                   z0, z1 - z0, op)

    def along_y(self, name, xz, y0, length, op):
        """Closed XZ polygon extruded along +Y (sketch y is -Z)."""
        self._extrude(name, dict(plane="XZ", offset=y0),
                      [(x, -z) for x, z in xz], length, op)

    def block(self, name, wall, e0, e1, a0, a1, z0, z1, op):
        """Box between offsets e0..e1 across `wall`, a0..a1 along it."""
        axis, edge, s = wall
        p, q = edge + s * e0, edge + s * e1
        if axis == "x":
            self.box(name, p, q, a0, a1, z0, z1, op)
        else:
            self.box(name, a0, a1, min(p, q), max(p, q), z0, z1, op)

    def round(self, name, corners, z, r):
        self.c("solid.fillet", body=self.body, radius=r,
               name=self.prefix + name, edges=[[x, y, z] for x, y in corners])


def lower_joint(part, arms, tabs, ledges):
    for i, (wall, a) in enumerate(arms, 1):
        w = arm_w / 2 + pocket_side
        part.block(f"ArmPocket{i}", wall, WALL_IN - 0.2, pocket, a - w, a + w,
                   pocket_z, BOARD_TOP + 1, "cut")
        _, edge, s = wall
        # The groove's catch face is parallel to the bead's, but the bead
        # would have to go `preload` further out to lie on it.
        reach = bead_h - (pocket - arm[1])
        face = edge + s * pocket
        zt = bead_z + reach - preload
        depth = reach + 0.05
        part.along_y(f"Groove{i}", [
            (face - s * 0.2, zt + 0.2), (face + s * depth, zt - depth),
            (face + s * depth, zt - depth - 0.25),
            (face - s * 0.2, zt - depth - 0.25 - (depth + 0.2) * 1.7321)],
            a - bead_w / 2 - 0.3, bead_w + 0.6, "cut")
    for i, (wall, a) in enumerate(tabs, 1):
        part.block(f"TabPocket{i}", wall, WALL_IN - 0.2, pocket,
                   a - tab_w / 2 - 0.5, a + tab_w / 2 + 0.5,
                   tab_z - 0.5, BOARD_TOP + 1, "cut")
    for i, (wall, a0, a1, e) in enumerate(ledges, 1):
        part.block(f"Ledge{i}", wall, e, WALL_IN + 0.1, a0, a1,
                   FLOOR - 0.1, UNDER, "join")


def make_upper(part, outline, convex, arms, tabs, ledges, pry, relief=()):
    """outline(d): board outline grown by d; convex(d): its corners."""
    part.prism("Ring", outline(OUT), SEAM, TOP - SEAM, "new")
    part.prism("KeyOpening", outline(IN), SEAM - 1, TOP - SEAM + 2, "cut")
    part.round("OuterCorners", convex(OUT), (SEAM + TOP) / 2, 2.0)
    part.round("OpeningCorners", convex(IN), (SEAM + TOP) / 2, 2.0)
    for i, (wall, a) in enumerate(arms, 1):
        w = arm_w / 2
        part.block(f"ArmGap{i}", wall, slot_in, slot_out, a - w - slot_side,
                   a + w + slot_side, SEAM - 1, arm_root, "cut")
        part.block(f"Arm{i}", wall, *arm, a - w, a + w, arm_tip,
                   arm_root + 0.2, "join")
        _, edge, s = wall
        f = edge + s * arm[1]
        part.along_y(f"Bead{i}", [
            (f - s * 0.3, bead_z + bead_h), (f, bead_z + bead_h),
            (f + s * bead_h, bead_z),
            (f, bead_z - bead_h * 1.7321), (f - s * 0.3, bead_z - bead_h * 1.7321)],
            a - bead_w / 2, bead_w, "join")
    for i, (wall, a) in enumerate(tabs, 1):
        part.block(f"Tab{i}", wall, arm[0] + 0.1, arm[1], a - tab_w / 2,
                   a + tab_w / 2, tab_z, SEAM + 0.5, "join")
    for i, (wall, a0, a1, _) in enumerate(ledges, 1):
        part.block(f"Pad{i}", wall, *pad_in, a0 + 1.4, a1 - 1.4, BOARD_TOP,
                   SEAM + 0.5, "join")
    for i, r in enumerate(relief, 1):
        part.box(f"Relief{i}", *r, "cut")
    for i, (wall, a) in enumerate(pry, 1):
        part.block(f"PrySlot{i}", wall, OUT - pry_d, OUT + 1, a - pry_w / 2,
                   a + pry_w / 2, SEAM - 0.5, SEAM + pry_h, "cut")


def staircase_convex(d):
    o = base["offset_outline"](d)
    return [o[i] for i in (0, 1, 3, 5, 6, 7, 9, 11)]


def color(part, value):
    part.c("appearance.assign", bodies=[part.body], color=value)


def write(name, cmds):
    with open(os.path.join(here, f"snap-{name}.json"), "w") as f:
        json.dump({"commands": cmds}, f, indent=1)


def turn_over(part, top, dx=0):
    """Top face down on the bed, the way it is printed."""
    part.c("solid.move", bodies=[part.body], origin=[0, 0, 0], axis=[0, 1, 0],
           angle="180 deg", name=part.prefix + "TurnOver")
    part.c("solid.move", bodies=[part.body], translate=[dx, 0, top],
           name=part.prefix + "ToBed")


# --- lower and upper ---------------------------------------------------
lower = Part("Case", list(base["cmds"]))
lower_joint(lower, ARMS, TABS, LEDGES)
lower.c("solid.cylinder", diameter=POST[2], height=UNDER - FLOOR + 0.1,
        base=[POST[0], POST[1], FLOOR - 0.1], axis="Z", operation="join",
        targets=["Case"], name="Post")
for n, (hx, hy) in zip(("MK", "KO"), base["HOLES"]):
    lower.c("solid.cylinder", diameter=pin_d, height=1.4,
            base=[hx, hy, UNDER - 0.1], axis="Z", operation="join",
            targets=["Case"], name="Pin" + n)
    lower.c("solid.chamfer", body="Case", distance=0.3, name="PinTip" + n,
            edges=[[hx + pin_d / 2, hy, UNDER + 1.3]])
write("lower", lower.cmds)

upper = Part("Upper", prefix="Up")
# room over the battery / slide-switch solder joints at the K cell's
# top left corner
make_upper(upper, base["offset_outline"], staircase_convex, ARMS, TABS,
           LEDGES, PRY, [(9.4, 26.3, 32.2, 41.2, SEAM - 1, 13.2)])
color(upper, "#f3b6c6")
write("upper", upper.cmds)
flipped = Part("Upper", list(upper.cmds), prefix="Up")
turn_over(flipped, TOP)
write("upper-print", flipped.cmds)

# --- test coupon: two arms, ledges, pads and a dummy 12 x 16mm board ----
CW, CL = 12.0, 16.0
def coupon(d):
    return [(-d, -d), (CW + d, -d), (CW + d, CL + d), (-d, CL + d)]
carms = [(("x", 0.0, -1), CL / 2), (("x", CW, 1), CL / 2)]
cledges = [(("y", 0.0, -1), 0.0, CW, ledge_in), (("y", CL, 1), 0.0, CW, ledge_in)]
cl = Part("CouponLower", prefix="CL")
cl.prism("Outer", coupon(OUT), 0, BOARD_TOP, "new")
cl.prism("Cavity", coupon(WALL_IN), FLOOR, BOARD_TOP, "cut")
cl.round("OuterCorners", coupon(OUT), BOARD_TOP / 2, 2.0)
lower_joint(cl, carms, [], cledges)
cu = Part("CouponUpper", cl.cmds, prefix="CU")
make_upper(cu, coupon, coupon, carms, [], cledges, [(("y", 0.0, -1), CW / 2)])
cb = Part("CouponBoard", cl.cmds, prefix="CB")
cb.prism("Dummy", coupon(0), UNDER, 1.6, "new")
color(cl, "#e8e4da"); color(cu, "#f3b6c6"); color(cb, "#14663c")
write("coupon-check", cl.cmds)            # as assembled
turn_over(cu, TOP, -12)
cb.c("solid.move", bodies=["CouponBoard"], translate=[20, 0, -UNDER],
     name="CBToBed")
write("coupon", cl.cmds)

# --- assembly with reference parts ---------------------------------------
asm = Part("ref", lower.cmds + upper.cmds)
def ref(name, pts, z0, h, col):
    p = Part(name, asm.cmds, prefix="Ref"); p.prism(name, pts, z0, h, "new"); color(p, col)
def rbox(name, x0, x1, y0, y1, z0, z1, col):
    ref(name, [(x0, y0), (x1, y0), (x1, y1), (x0, y1)], z0, z1 - z0, col)
ref("Board", base["BOARD"], UNDER, 1.6, "#14663c")
for n, (hx, hy) in zip(("MK", "KO"), base["HOLES"]):
    asm.c("solid.cylinder", diameter=2.2, height=3, base=[hx, hy, 8.5],
          axis="Z", operation="cut", targets=["Board"], name="BoardHole" + n)
rbox("Xiao", 25.938, 43.738, 39.15, 60.15, 2.2, 8.6, "#222222")
rbox("UsbPlug", 28.988 + .25, 40.688 - .25, 60.2, 75, 1.7, 7.4, "#555555")
for side, x in (("L", 27.218), ("R", 42.458)):   # clipped header tails
    rbox("Header" + side, x - .9, x + .9, 41.1, 58.2, 10.8, 12.3, "#c0a040")
rbox("WiresTop", 10.23, 25.9, 38.13, 39.93, 10.8, 12.3, "#c0a040")
rbox("WiresLeft", 10.23, 12.03, 33.0, 39.0, 10.8, 12.3, "#c0a040")
for n, (kx, ky) in KEYS.items():
    rbox("Switch" + n, kx - 7.0, kx + 7.0, ky - 7.0, ky + 7.0, 10.8, 15.8, "#3a3a3a")
    rbox("SwitchTop" + n, kx - 7.8, kx + 7.8, ky - 7.8, ky + 7.8, 15.8, 17.9, "#3a3a3a")


def caps(state, z):
    """Printed keycaps (18 -> 15mm, r1.5 corners), skirt at z."""
    for n, (kx, ky) in KEYS.items():
        body, names = f"Cap{n}{state}", []
        for sec, half, dz in (("A", 9.0, 0), ("B", 7.5, 10.0)):
            names.append(body + sec)
            asm.c("sketch.create", plane="XY", offset=z + dz, name=names[-1])
            asm.c("sketch.line", closed=True, points=[
                [kx - half, ky - half], [kx + half, ky - half],
                [kx + half, ky + half], [kx - half, ky + half]])
            asm.c("sketch.finish")
        asm.c("solid.loft", sections=[{"sketch": q} for q in names],
              operation="new", name=body, body_name=body)
        asm.c("solid.fillet", body=body, radius=1.5, name=body + "Corners",
              edges=[[kx + i * 8.25, ky + j * 8.25, z + 5]
                     for i in (-1, 1) for j in (-1, 1)])
        asm.c("appearance.assign", bodies=[body], color="#f2ede2")


caps("Up", 22.0)                         # at rest, 11.2 above the board
write("assembly", asm.cmds)
caps("Down", 18.0)                       # pressed the full 4mm
write("assembly-check", asm.cmds)
print("wrote snap-*.json")
