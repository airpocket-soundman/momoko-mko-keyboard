#!/usr/bin/env python3
"""Generator for the momoko MKO 3-key keyboard KiCad project.

No KiCad binary is available on this machine, so the .kicad_pcb /
.kicad_sch files are emitted as S-expression text with all geometry
computed here.

Design decisions (see README.md for sources):
- Key switch centres preserve the standard keyboard stagger exactly.
  Relative to M, in "keyboard coordinates" (x right, y up):
      M (0, 0), K (+9.525, +19.05), O (+23.813, +38.10)
  KiCad PCB coordinates have y pointing down, so the sign flips.
- Staircase outline: union of the three 19.05 x 19.05 mm key cells
  plus a tab to the left of the O row holding the controller,
  expanded outward by OUTLINE_MARGIN.
- Controller: Seeed XIAO RP2040 on the top side of the tab,
  USB-C facing the left board edge.  Castellated pad rows are
  15.24 mm apart, 2.54 mm pitch, 7 pads per side.
  Pad order (USB at top in Seeed's drawing): left column D0..D6
  top-to-bottom, right column 5V, GND, 3V3, D10, D9, D8, D7
  top-to-bottom.  Rotated so USB faces left, the D0..D6 column
  becomes the bottom row (D0 at the USB end) and the
  5V..D7 column becomes the top row.
  ASSUMPTION (flagged in README): the pad row is centred along the
  21 mm board length, i.e. first pad centre 2.88 mm from the USB
  end.  Row spacing / pitch / order are documented; the end offset
  is not, so verify against a real module before fabrication.
- Switches: Kailh MX hot-swap sockets on the back side
  (daprice/keyswitches.pretty Kailh_socket_MX geometry):
  SMD pads 2.55 x 2.5 mm at (6.29, -5.08) and (-7.56, -2.54),
  NPTH holes: centre dia 3.9878, pegs dia 1.7018 at (+-5.08, 0),
  socket holes dia 3.0 at (2.54, -5.08) and (-3.81, -2.54).
  (KiCad coordinates, y down; switch pins point "north".)
- Each switch: pad 1 -> GPIO net, pad 2 -> GND.  Internal
  pull-ups in firmware, no diodes.
  M -> D0 (GPIO26), K -> D1 (GPIO27), O -> D2 (GPIO28).
- Signal traces on B.Cu (0.4 mm), GND pours on both layers
  (zones are emitted unfilled; refill in KiCad with 'B').
"""

import json
import math
import os
import uuid

OUT_DIR = os.path.dirname(os.path.abspath(__file__))
PROJECT = "momoko-mko"

# ---------------------------------------------------------------- geometry
U = 19.05  # 1u in mm

# Switch centres, keyboard coords (x right, y up), M at origin.
KEYS_KB = {
    "M": (0.0, 0.0),
    "K": (9.525, 19.05),
    "O": (23.813, 38.10),
}
# Board origin shift so all KiCad coordinates are positive.
ORIGIN = (25.0, 60.0)


def pcb(x_kb, y_kb):
    """Keyboard coords (y up) -> KiCad PCB coords (y down)."""
    return (ORIGIN[0] + x_kb, ORIGIN[1] - y_kb)


KEYS = {name: pcb(*xy) for name, xy in KEYS_KB.items()}

OUTLINE_MARGIN = 2.5

# Union polygon of key cells + controller tab, keyboard coords.
# Key cells are U x U centred on each switch.  Tab: same height as
# the O cell, extending left to x = -14 (before margin expansion).
_half = U / 2.0
_mx, _my = KEYS_KB["M"]
_kx, _ky = KEYS_KB["K"]
_ox, _oy = KEYS_KB["O"]
TAB_LEFT = -14.0
UNION_KB = [
    (TAB_LEFT, _oy + _half),          # tab/O top-left
    (_ox + _half, _oy + _half),       # O top-right
    (_ox + _half, _oy - _half),       # O bottom-right
    (_kx + _half, _ky + _half),       # step in to K right edge
    (_kx + _half, _ky - _half),       # K bottom-right
    (_mx + _half, _my + _half),       # step in to M right edge
    (_mx + _half, _my - _half),       # M bottom-right
    (_mx - _half, _my - _half),       # M bottom-left
    (_mx - _half, _my + _half),       # M top-left
    (_kx - _half, _ky - _half),       # step out to K left edge
    (_kx - _half, _ky + _half),       # K top-left
    (TAB_LEFT, _oy - _half),          # tab bottom-left
]


def offset_orthogonal_polygon(poly, d):
    """Offset an orthogonal simple polygon outward by d (mitre joins)."""
    n = len(poly)
    # Signed area to determine winding / outward normal direction.
    area = 0.0
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    # For CCW polygon (area > 0 in y-up coords) outward normal of an
    # edge (dx, dy) is (dy, -dx) normalised.  Flip for CW.
    sign = 1.0 if area > 0 else -1.0
    lines = []  # offset line per edge: (point, direction)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        dx, dy = x2 - x1, y2 - y1
        length = math.hypot(dx, dy)
        nx, ny = sign * dy / length, -sign * dx / length
        lines.append(((x1 + nx * d, y1 + ny * d), (dx / length, dy / length)))
    out = []
    for i in range(n):
        (p1, d1) = lines[i - 1]
        (p2, d2) = lines[i]
        # Intersect line p1 + t*d1 with p2 + s*d2.
        denom = d1[0] * d2[1] - d1[1] * d2[0]
        t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / denom
        out.append((p1[0] + t * d1[0], p1[1] + t * d1[1]))
    return out


OUTLINE_KB = offset_orthogonal_polygon(UNION_KB, OUTLINE_MARGIN)
OUTLINE = [pcb(x, y) for x, y in OUTLINE_KB]

# ---------------------------------------------------------------- XIAO
# Body 21 (length, USB direction) x 17.8 mm.  Placed on the tab with
# USB-C mouth flush with the left board edge.
XIAO_LEN = 21.0
XIAO_WID = 17.8
_board_left_kb = TAB_LEFT - OUTLINE_MARGIN          # -16.5
XIAO_CENTRE_KB = (_board_left_kb + XIAO_LEN / 2.0, _oy)   # (-6.0, 38.1)
XIAO_CENTRE = pcb(*XIAO_CENTRE_KB)

PAD_PITCH = 2.54
ROW_SPACING = 15.24
# Assumption: pad row centred along the 21 mm length.
FIRST_PAD_FROM_USB = (XIAO_LEN - 6 * PAD_PITCH) / 2.0     # 2.88

# Bottom row (was left column D0..D6), USB end first.
BOTTOM_PINS = ["D0", "D1", "D2", "D3", "D4", "D5", "D6"]
# Top row (was right column), USB end first.
TOP_PINS = ["5V", "GND", "3V3", "D10", "D9", "D8", "D7"]

GPIO_OF_PIN = {
    "D0": 26, "D1": 27, "D2": 28, "D3": 29, "D4": 6, "D5": 7,
    "D6": 0, "D7": 1, "D8": 2, "D9": 4, "D10": 3,
}

KEY_TO_PIN = {"M": "D0", "K": "D1", "O": "D2"}


def xiao_pad_pos(pin):
    """Absolute PCB coords of a XIAO pad centre."""
    if pin in BOTTOM_PINS:
        idx = BOTTOM_PINS.index(pin)
        row_dy_kb = -ROW_SPACING / 2.0     # bottom row in kb coords
    else:
        idx = TOP_PINS.index(pin)
        row_dy_kb = +ROW_SPACING / 2.0
    x_kb = _board_left_kb + FIRST_PAD_FROM_USB + idx * PAD_PITCH
    y_kb = _oy + row_dy_kb
    return pcb(x_kb, y_kb)


# ---------------------------------------------------------------- nets
NETS = {0: "", 1: "GND", 2: "KEY_M", 3: "KEY_K", 4: "KEY_O"}
NET_ID = {v: k for k, v in NETS.items() if v}

# Hot-swap socket geometry (KiCad local coords, y down).
SOCKET_PAD1 = (6.29, -5.08)    # signal
SOCKET_PAD2 = (-7.56, -2.54)   # GND
SOCKET_PAD_SIZE = (2.55, 2.5)
NPTH = [  # (x, y, drill)
    (0.0, 0.0, 3.9878),
    (-5.08, 0.0, 1.7018),
    (5.08, 0.0, 1.7018),
    (2.54, -5.08, 3.0),
    (-3.81, -2.54, 3.0),
]

# Signal routes on B.Cu, keyboard coords, from socket pad 1 to a via
# next to the XIAO pad.  Hand-routed Manhattan paths (see README).
def socket_pad1_kb(key):
    cx, cy = KEYS_KB[key]
    # Local pad offset is in KiCad coords (y down); convert: kb dy = -pcb dy.
    return (cx + SOCKET_PAD1[0], cy - SOCKET_PAD1[1])


ROUTES_KB = {
    # M pad1 (6.29, 5.08) -> up -> left -> up to D0 via
    "M": [(6.29, 5.08), (6.29, 12.0), (-13.62, 12.0), (-13.62, 30.48)],
    # K pad1 (15.815, 24.13) -> right -> up -> left -> up to D1 via
    "K": [(15.815, 24.13), (20.0, 24.13), (20.0, 16.0),
          (-11.08, 16.0), (-11.08, 30.48)],
    # O pad1 (30.103, 43.18) -> left -> down -> left -> up to D2 via
    "O": [(30.103, 43.18), (26.0, 43.18), (26.0, 26.0),
          (-8.54, 26.0), (-8.54, 30.48)],
}
# Route endpoints must land on the XIAO pad x positions, row y = 38.1-7.62.
for _key, _pin in KEY_TO_PIN.items():
    _px, _py = xiao_pad_pos(_pin)
    _ex, _ey = ROUTES_KB[_key][-1]
    assert abs((ORIGIN[0] + _ex) - _px) < 1e-6, (_key, _ex, _px)
    assert abs((ORIGIN[1] - _ey) - _py) < 1e-6, (_key, _ey, _py)
    _sx, _sy = socket_pad1_kb(_key)
    _rx, _ry = ROUTES_KB[_key][0]
    assert abs(_sx - _rx) < 1e-6 and abs(_sy - _ry) < 1e-6, _key

TRACE_W = 0.4
VIA_SIZE, VIA_DRILL = 0.6, 0.3

# GND vias: beside each socket GND pad and beside the XIAO GND pad.
GND_VIAS_KB = []
for _key in "MKO":
    _cx, _cy = KEYS_KB[_key]
    GND_VIAS_KB.append((_cx + SOCKET_PAD2[0] - 2.2, _cy - SOCKET_PAD2[1]))
_gx, _gy = xiao_pad_pos("GND")
GND_VIAS_KB.append((_gx - ORIGIN[0], (ORIGIN[1] - _gy) + 2.2))


def uid():
    return str(uuid.uuid4())


def fmt(v):
    return f"{v:.4f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


# ---------------------------------------------------------------- PCB
def switch_footprint(key, ref):
    cx, cy = KEYS[key]
    net = NET_ID[f"KEY_{key}"]
    lines = []
    lines.append(f'  (footprint "momoko:Kailh_socket_MX" (layer "F.Cu") '
                 f'(uuid "{uid()}") (at {fmt(cx)} {fmt(cy)})')
    lines.append(f'    (descr "Kailh MX hot-swap socket, switch on top, '
                 f'socket on back")')
    lines.append(f'    (tags "keyboard switch hotswap")')
    lines.append(f'    (property "Reference" "{ref}" (at 0 -8.5 0) '
                 f'(layer "F.SilkS") (uuid "{uid()}") '
                 f'(effects (font (size 1 1) (thickness 0.15))))')
    lines.append(f'    (property "Value" "MX_{key}" (at 0 8.5 0) '
                 f'(layer "F.Fab") (uuid "{uid()}") '
                 f'(effects (font (size 1 1) (thickness 0.15))))')
    lines.append(f'    (attr smd)')
    # Keycap / switch body outline on silkscreen (14 x 14 switch body).
    lines.append(f'    (fp_rect (start -7 -7) (end 7 7) '
                 f'(stroke (width 0.12) (type default)) (fill none) '
                 f'(layer "F.SilkS") (uuid "{uid()}"))')
    lines.append(f'    (fp_rect (start -7.5 -7.5) (end 7.5 7.5) '
                 f'(stroke (width 0.05) (type default)) (fill none) '
                 f'(layer "F.CrtYd") (uuid "{uid()}"))')
    # Key letter on silkscreen, south of the switch.
    lines.append(f'    (fp_text user "{key}" (at 0 8.5 0) '
                 f'(layer "F.SilkS") (uuid "{uid()}") '
                 f'(effects (font (size 2.5 2.5) (thickness 0.4))))')
    # SMD socket pads on the back.
    for num, (px, py), nid in (("1", SOCKET_PAD1, net),
                               ("2", SOCKET_PAD2, NET_ID["GND"])):
        lines.append(
            f'    (pad "{num}" smd roundrect (at {fmt(px)} {fmt(py)}) '
            f'(size {SOCKET_PAD_SIZE[0]} {SOCKET_PAD_SIZE[1]}) '
            f'(layers "B.Cu" "B.Paste" "B.Mask") '
            f'(roundrect_rratio 0.25) (net {nid} "{NETS[nid]}") '
            f'(uuid "{uid()}"))')
    for px, py, drill in NPTH:
        lines.append(
            f'    (pad "" np_thru_hole circle (at {fmt(px)} {fmt(py)}) '
            f'(size {drill} {drill}) (drill {drill}) '
            f'(layers "*.Cu" "*.Mask") (uuid "{uid()}"))')
    lines.append('  )')
    return "\n".join(lines)


def xiao_footprint():
    cx, cy = XIAO_CENTRE
    lines = []
    lines.append(f'  (footprint "momoko:XIAO_RP2040" (layer "F.Cu") '
                 f'(uuid "{uid()}") (at {fmt(cx)} {fmt(cy)})')
    lines.append(f'    (descr "Seeed XIAO RP2040, castellated, USB-C to '
                 f'the left; pad row centred along length (assumption)")')
    lines.append(f'    (tags "xiao rp2040 controller")')
    lines.append(f'    (property "Reference" "U1" (at 0 -11 0) '
                 f'(layer "F.SilkS") (uuid "{uid()}") '
                 f'(effects (font (size 1 1) (thickness 0.15))))')
    lines.append(f'    (property "Value" "XIAO_RP2040" (at 0 11 0) '
                 f'(layer "F.Fab") (uuid "{uid()}") '
                 f'(effects (font (size 1 1) (thickness 0.15))))')
    lines.append(f'    (attr smd)')
    hw, hh = XIAO_LEN / 2.0, XIAO_WID / 2.0
    lines.append(f'    (fp_rect (start {fmt(-hw)} {fmt(-hh)}) '
                 f'(end {fmt(hw)} {fmt(hh)}) '
                 f'(stroke (width 0.12) (type default)) (fill none) '
                 f'(layer "F.SilkS") (uuid "{uid()}"))')
    lines.append(f'    (fp_rect (start {fmt(-hw - 0.5)} {fmt(-hh - 0.5)}) '
                 f'(end {fmt(hw + 0.5)} {fmt(hh + 0.5)}) '
                 f'(stroke (width 0.05) (type default)) (fill none) '
                 f'(layer "F.CrtYd") (uuid "{uid()}"))')
    lines.append(f'    (fp_text user "USB" (at {fmt(-hw + 2.5)} 0 90) '
                 f'(layer "F.SilkS") (uuid "{uid()}") '
                 f'(effects (font (size 1.2 1.2) (thickness 0.2))))')
    # Pads: 1.6 wide (along row) x 2.6 long (toward board edge).
    pin_net = {"D0": "KEY_M", "D1": "KEY_K", "D2": "KEY_O", "GND": "GND"}
    for pin in BOTTOM_PINS + TOP_PINS:
        px, py = xiao_pad_pos(pin)
        lx, ly = px - cx, py - cy
        net_part = ""
        if pin in pin_net:
            nid = NET_ID[pin_net[pin]]
            net_part = f' (net {nid} "{pin_net[pin]}")'
        lines.append(
            f'    (pad "{pin}" smd rect (at {fmt(lx)} {fmt(ly)}) '
            f'(size 1.6 2.6) (layers "F.Cu" "F.Paste" "F.Mask")'
            f'{net_part} (uuid "{uid()}"))')
        # Pin name silkscreen just inside the pad row.
        inward = -2.6 if pin in BOTTOM_PINS else 2.6
        lines.append(
            f'    (fp_text user "{pin}" (at {fmt(lx)} {fmt(ly + inward)} 0) '
            f'(layer "F.SilkS") (uuid "{uid()}") '
            f'(effects (font (size 0.8 0.8) (thickness 0.12))))')
    lines.append('  )')
    return "\n".join(lines)


LAYERS = [
    (0, "F.Cu", "signal"), (2, "B.Cu", "signal"),
    (9, "F.Adhes", "user"), (11, "B.Adhes", "user"),
    (13, "F.Paste", "user"), (15, "B.Paste", "user"),
    (5, "F.SilkS", "user"), (7, "B.SilkS", "user"),
    (1, "F.Mask", "user"), (3, "B.Mask", "user"),
    (17, "Dwgs.User", "user"), (19, "Cmts.User", "user"),
    (21, "Eco1.User", "user"), (23, "Eco2.User", "user"),
    (25, "Edge.Cuts", "user"), (27, "Margin", "user"),
    (31, "F.CrtYd", "user"), (29, "B.CrtYd", "user"),
    (35, "F.Fab", "user"), (33, "B.Fab", "user"),
]


def build_pcb():
    out = []
    out.append('(kicad_pcb (version 20240108) (generator "momoko-mko-generator")')
    out.append('  (generator_version "1.0")')
    out.append('  (general (thickness 1.6) (legacy_teardrops no))')
    out.append('  (paper "A4")')
    out.append('  (title_block (title "momoko MKO keyboard") (rev "1"))')
    out.append('  (layers')
    for num, name, kind in LAYERS:
        out.append(f'    ({num} "{name}" {kind})')
    out.append('  )')
    out.append('  (setup (pad_to_mask_clearance 0))')
    for nid in sorted(NETS):
        out.append(f'  (net {nid} "{NETS[nid]}")')
    # Board outline.
    n = len(OUTLINE)
    for i in range(n):
        x1, y1 = OUTLINE[i]
        x2, y2 = OUTLINE[(i + 1) % n]
        out.append(f'  (gr_line (start {fmt(x1)} {fmt(y1)}) '
                   f'(end {fmt(x2)} {fmt(y2)}) '
                   f'(stroke (width 0.1) (type solid)) '
                   f'(layer "Edge.Cuts") (uuid "{uid()}"))')
    # Footprints.
    out.append(xiao_footprint())
    for i, key in enumerate("MKO", start=1):
        out.append(switch_footprint(key, f"SW{i}"))
    # Signal traces on B.Cu + via up to each XIAO pad.
    for key in "MKO":
        nid = NET_ID[f"KEY_{key}"]
        pts = [pcb(x, y) for x, y in ROUTES_KB[key]]
        for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
            out.append(f'  (segment (start {fmt(x1)} {fmt(y1)}) '
                       f'(end {fmt(x2)} {fmt(y2)}) (width {TRACE_W}) '
                       f'(layer "B.Cu") (net {nid}) (uuid "{uid()}"))')
        vx, vy = pts[-1]
        out.append(f'  (via (at {fmt(vx)} {fmt(vy)}) (size {VIA_SIZE}) '
                   f'(drill {VIA_DRILL}) (layers "F.Cu" "B.Cu") '
                   f'(net {nid}) (uuid "{uid()}"))')
    # GND stitching vias.
    for x_kb, y_kb in GND_VIAS_KB:
        vx, vy = pcb(x_kb, y_kb)
        out.append(f'  (via (at {fmt(vx)} {fmt(vy)}) (size {VIA_SIZE}) '
                   f'(drill {VIA_DRILL}) (layers "F.Cu" "B.Cu") '
                   f'(net {NET_ID["GND"]}) (uuid "{uid()}"))')
    # GND pours (unfilled; refill in KiCad).
    pts_str = " ".join(f"(xy {fmt(x)} {fmt(y)})" for x, y in OUTLINE)
    for layer in ("F.Cu", "B.Cu"):
        out.append(f'  (zone (net {NET_ID["GND"]}) (net_name "GND") '
                   f'(layer "{layer}") (uuid "{uid()}") (hatch edge 0.5)')
        out.append('    (connect_pads (clearance 0.3))')
        out.append('    (min_thickness 0.25) (filled_areas_thickness no)')
        out.append('    (fill yes (thermal_gap 0.5) (thermal_bridge_width 0.5))')
        out.append(f'    (polygon (pts {pts_str}))')
        out.append('  )')
    # Silkscreen title on the tab, under the XIAO footprint area edge.
    tx, ty = pcb(-6.0, _oy - _half - 1.2)
    out.append(f'  (gr_text "momoko" (at {fmt(tx)} {fmt(ty)} 0) '
               f'(layer "F.SilkS") (uuid "{uid()}") '
               f'(effects (font (size 2 2) (thickness 0.3))))')
    out.append(')')
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- schematic
SHEET_UUID = uid()


def sch_symbol_def(name, pins_left, pins_right, width=10.16):
    """Generic box symbol; pins listed top-to-bottom per side."""
    rows = max(len(pins_left), len(pins_right))
    height = (rows + 1) * 2.54
    top = height / 2.0
    lines = []
    lines.append(f'    (symbol "momoko:{name}" (pin_names (offset 0.508))')
    lines.append('      (exclude_from_sim no) (in_bom yes) (on_board yes)')
    for prop, val, y in (("Reference", "U", top + 1.27),
                         ("Value", name, -top - 1.27),
                         ("Footprint", "", -top - 2.54),
                         ("Datasheet", "~", -top - 3.81)):
        hide = ' hide' if prop in ("Footprint", "Datasheet") else ''
        lines.append(f'      (property "{prop}" "{val}" (at 0 {fmt(y)} 0) '
                     f'(effects (font (size 1.27 1.27)){hide}))')
    lines.append(f'      (symbol "{name}_0_1"')
    lines.append(f'        (rectangle (start {fmt(-width/2)} {fmt(top)}) '
                 f'(end {fmt(width/2)} {fmt(-top)}) '
                 f'(stroke (width 0.254) (type default)) (fill (type background)))')
    lines.append('      )')
    lines.append(f'      (symbol "{name}_1_1"')
    for side, pins in (("left", pins_left), ("right", pins_right)):
        for i, pin in enumerate(pins):
            y = top - (i + 1) * 2.54
            if side == "left":
                x, angle = -width / 2 - 2.54, 0
            else:
                x, angle = width / 2 + 2.54, 180
            lines.append(
                f'        (pin passive line (at {fmt(x)} {fmt(y)} {angle}) '
                f'(length 2.54) (name "{pin}" (effects (font (size 1.27 1.27)))) '
                f'(number "{pin}" (effects (font (size 1.27 1.27)))))')
    lines.append('      )')
    lines.append('    )')
    return "\n".join(lines), top


def sch_instance(lib_id, ref, value, footprint, x, y, pin_numbers):
    lines = []
    lines.append(f'  (symbol (lib_id "{lib_id}") (at {fmt(x)} {fmt(y)} 0) '
                 f'(unit 1) (exclude_from_sim no) (in_bom yes) '
                 f'(on_board yes) (dnp no) (uuid "{uid()}")')
    for prop, val, dy in (("Reference", ref, -12.7), ("Value", value, 12.7),
                          ("Footprint", footprint, 15.24),
                          ("Datasheet", "~", 17.78)):
        hide = ' hide' if prop in ("Footprint", "Datasheet") else ''
        lines.append(f'    (property "{prop}" "{val}" '
                     f'(at {fmt(x)} {fmt(y + dy)} 0) '
                     f'(effects (font (size 1.27 1.27)){hide}))')
    for pin in pin_numbers:
        lines.append(f'    (pin "{pin}" (uuid "{uid()}"))')
    lines.append(f'    (instances (project "{PROJECT}" '
                 f'(path "/{SHEET_UUID}" (reference "{ref}") (unit 1))))')
    lines.append('  )')
    return "\n".join(lines)


def sch_wire_label(x, y, label, direction=1):
    """Short stub wire from (x, y) with a net label at its end."""
    x2 = x + direction * 5.08
    justify = "left" if direction > 0 else "right"
    return "\n".join([
        f'  (wire (pts (xy {fmt(x)} {fmt(y)}) (xy {fmt(x2)} {fmt(y)})) '
        f'(stroke (width 0) (type default)) (uuid "{uid()}"))',
        f'  (label "{label}" (at {fmt(x2)} {fmt(y)} 0) '
        f'(fields_autoplaced yes) '
        f'(effects (font (size 1.27 1.27)) (justify {justify} bottom)) '
        f'(uuid "{uid()}"))',
    ])


def build_sch():
    # XIAO symbol: left column D0..D6, right column as on the module.
    xiao_left = BOTTOM_PINS
    xiao_right = TOP_PINS
    xiao_def, xiao_top = sch_symbol_def("XIAO_RP2040", xiao_left, xiao_right,
                                        width=15.24)
    sw_def, sw_top = sch_symbol_def("MX_SWITCH", ["1"], ["2"], width=7.62)

    out = []
    out.append('(kicad_sch (version 20231120) (generator "momoko-mko-generator")')
    out.append('  (generator_version "1.0")')
    out.append(f'  (uuid "{SHEET_UUID}")')
    out.append('  (paper "A4")')
    out.append('  (title_block (title "momoko MKO keyboard") (rev "1"))')
    out.append('  (lib_symbols')
    out.append(xiao_def)
    out.append(sw_def)
    out.append('  )')

    # XIAO instance at (80, 60).  Pin endpoint offsets mirror the def.
    ux, uy = 80.0, 60.0
    out.append(sch_instance("momoko:XIAO_RP2040", "U1", "XIAO_RP2040",
                            "momoko:XIAO_RP2040", ux, uy,
                            xiao_left + xiao_right))
    pin_label = {"D0": "KEY_M", "D1": "KEY_K", "D2": "KEY_O", "GND": "GND"}
    for side, pins, dx, direction in (
            ("left", xiao_left, -15.24 / 2 - 2.54, -1),
            ("right", xiao_right, 15.24 / 2 + 2.54, 1)):
        for i, pin in enumerate(pins):
            py = uy - (xiao_top - (i + 1) * 2.54)  # sch y down
            px = ux + dx
            if pin in pin_label:
                out.append(sch_wire_label(px, py, pin_label[pin], direction))
            else:
                out.append(f'  (no_connect (at {fmt(px)} {fmt(py)} 0) '
                           f'(uuid "{uid()}"))')

    # Switch instances.
    for i, key in enumerate("MKO"):
        sx, sy = 140.0, 40.0 + i * 30.0
        out.append(sch_instance("momoko:MX_SWITCH", f"SW{i+1}", f"MX_{key}",
                                "momoko:Kailh_socket_MX", sx, sy, ["1", "2"]))
        # Pin 1 on the left, pin 2 on the right (single row, y = sy).
        out.append(sch_wire_label(sx - 7.62 / 2 - 2.54, sy,
                                  f"KEY_{key}", -1))
        out.append(sch_wire_label(sx + 7.62 / 2 + 2.54, sy, "GND", 1))

    out.append(f'  (sheet_instances (path "/" (page "1")))')
    out.append(')')
    return "\n".join(out) + "\n"


def build_pro():
    pro = {
        "board": {"design_settings": {"defaults": {}, "diff_pair_dimensions": [],
                                      "drc_exclusions": [], "meta": {"version": 2},
                                      "rule_severities": {}, "rules": {},
                                      "track_widths": [0, 0.4],
                                      "via_dimensions": [{"diameter": 0, "drill": 0},
                                                         {"diameter": VIA_SIZE,
                                                          "drill": VIA_DRILL}]},
                  "layer_presets": [], "viewports": []},
        "boards": [],
        "cvpcb": {"equivalence_files": []},
        "erc": {"erc_exclusions": [], "meta": {"version": 0},
                "pin_map": [], "rule_severities": {}},
        "libraries": {"pinned_footprint_libs": [], "pinned_symbol_libs": []},
        "meta": {"filename": f"{PROJECT}.kicad_pro", "version": 1},
        "net_settings": {"classes": [{"bus_width": 12, "clearance": 0.2,
                                      "diff_pair_gap": 0.25,
                                      "diff_pair_via_gap": 0.25,
                                      "diff_pair_width": 0.2, "line_style": 0,
                                      "microvia_diameter": 0.3,
                                      "microvia_drill": 0.1, "name": "Default",
                                      "pcb_color": "rgba(0, 0, 0, 0.000)",
                                      "priority": 2147483647,
                                      "schematic_color": "rgba(0, 0, 0, 0.000)",
                                      "track_width": 0.4, "via_diameter": VIA_SIZE,
                                      "via_drill": VIA_DRILL, "wire_width": 6}],
                         "meta": {"version": 3}, "net_colors": None,
                         "netclass_assignments": None,
                         "netclass_patterns": []},
        "pcbnew": {"last_paths": {}, "page_layout_descr_file": ""},
        "schematic": {"annotate_start_num": 0, "drawing": {}, "legacy_lib_dir": "",
                      "legacy_lib_list": [], "meta": {"version": 1},
                      "net_format_name": "", "page_layout_descr_file": "",
                      "plot_directory": "", "spice_current_sheet_as_root": True,
                      "spice_external_command": "spice \"%I\"",
                      "subpart_first_id": 65, "subpart_id_separator": 0},
        "sheets": [[SHEET_UUID, "Root"]],
        "text_variables": {},
    }
    return json.dumps(pro, indent=2) + "\n"


# ---------------------------------------------------------------- preview
def build_preview(path):
    from PIL import Image, ImageDraw, ImageFont

    scale = 14  # px per mm
    xs = [p[0] for p in OUTLINE]
    ys = [p[1] for p in OUTLINE]
    pad = 30
    w = int((max(xs) - min(xs)) * scale) + 2 * pad
    h = int((max(ys) - min(ys)) * scale) + 2 * pad + 40

    def T(p):
        return (pad + (p[0] - min(xs)) * scale,
                pad + (p[1] - min(ys)) * scale)

    img = Image.new("RGB", (w, h), (24, 60, 44))
    d = ImageDraw.Draw(img)
    try:
        font_big = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 44)
        font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 22)
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 17)
    except OSError:
        font_big = font = font_small = ImageFont.load_default()

    d.polygon([T(p) for p in OUTLINE], fill=(30, 110, 70),
              outline=(240, 240, 240), width=3)
    # GND pour hint / traces (back side, drawn dashed-ish in copper colour)
    for key in "MKO":
        pts = [T(pcb(x, y)) for x, y in ROUTES_KB[key]]
        d.line(pts, fill=(230, 170, 60), width=4)
    # Keycaps
    for key in "MKO":
        cx, cy = KEYS[key]
        half = 18.1 / 2
        d.rounded_rectangle(
            [T((cx - half, cy - half)), T((cx + half, cy + half))],
            radius=10, fill=(245, 242, 235), outline=(60, 60, 60), width=2)
        tx, ty = T((cx, cy))
        d.text((tx, ty), key, fill=(30, 30, 30), font=font_big, anchor="mm")
    # XIAO module
    cx, cy = XIAO_CENTRE
    d.rounded_rectangle(
        [T((cx - XIAO_LEN / 2, cy - XIAO_WID / 2)),
         T((cx + XIAO_LEN / 2, cy + XIAO_WID / 2))],
        radius=8, fill=(35, 35, 40), outline=(200, 200, 200), width=2)
    # USB-C mouth
    d.rectangle([T((cx - XIAO_LEN / 2 - 0.6, cy - 4.5)),
                 T((cx - XIAO_LEN / 2 + 3.5, cy + 4.5))],
                fill=(170, 170, 180), outline=(90, 90, 90))
    for pin in BOTTOM_PINS + TOP_PINS:
        px, py = T(xiao_pad_pos(pin))
        d.rectangle([px - 8, py - 12, px + 8, py + 12],
                    fill=(220, 180, 80), outline=(120, 90, 30))
        d.text((px, py + (20 if pin in BOTTOM_PINS else -20)), pin,
               fill=(255, 255, 255), font=font_small, anchor="mm")
    tx, ty = T(pcb(-6.0, _oy - _half - 1.2))
    d.text((tx, ty), "momoko", fill=(255, 255, 255), font=font, anchor="mm")
    d.text((pad, h - 32),
           "momoko MKO keyboard - staircase outline, XIAO RP2040 on tab (USB left)",
           fill=(220, 220, 220), font=font_small)
    img.save(path)


def main():
    with open(os.path.join(OUT_DIR, f"{PROJECT}.kicad_pcb"), "w") as f:
        f.write(build_pcb())
    with open(os.path.join(OUT_DIR, f"{PROJECT}.kicad_sch"), "w") as f:
        f.write(build_sch())
    with open(os.path.join(OUT_DIR, f"{PROJECT}.kicad_pro"), "w") as f:
        f.write(build_pro())
    build_preview(os.path.join(OUT_DIR, "preview.png"))
    print("wrote", PROJECT + ".kicad_pcb/.kicad_sch/.kicad_pro, preview.png")
    print("switch centres (PCB mm):", {k: KEYS[k] for k in "MKO"})
    print("outline vertices:", len(OUTLINE))


if __name__ == "__main__":
    main()
