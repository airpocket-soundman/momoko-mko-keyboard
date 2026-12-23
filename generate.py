#!/usr/bin/env python3
"""Generator for the momoko MKO 3-key keyboard KiCad project (rev 5).

Emits .kicad_pcb / .kicad_sch / .kicad_pro and momoko.pretty/ as
S-expression text.  Copper routes come from routes.json, which
route.py computes from the placement below.  Full rebuild:
  python route.py && python generate.py
  kicad-cli pcb drc --refill-zones --save-board --severity-all \
      --schematic-parity -o drc-report.txt momoko-mko.kicad_pcb
  python verify.py

Coordinates: "keyboard coords" (kb) are x right, y up, seen from the
top, with the M switch at the origin.  KiCad y points down.

- Outline: union of three 19.05 mm key cells grown by 1.5 mm.
- Switches: MX, 5-pin, soldered.  Contact pins are on the NORTH side,
  so the switch's LED window is on the SOUTH side, 5.08 mm from centre.
- XIAO RP2040 on the back under O, on 1x7 pin headers ONLY.  The
  module's header holes are 15.24 mm apart (the 17.8 mm figure is the
  module width / castellated edge; rev 3/4 wrongly put the holes there).
  Seen from the top, D0..D6 are on the right.
- Header pads are ovals shifted outward so that the front pad and its
  solder stay (nearly) clear of the 14 mm O switch body.
- LEDs: SK6812MINI-E on the back, shining up through a cutout under
  the switch window.  Seen from the top (= the light side) the leads
  run clockwise VDD, DIN, GND, DOUT, as in the OPSCO datasheet.
- D4 (1N4148W) drops the LED supply from 5 V to about 4.2 V, because
  the LED needs VIH >= 0.7 * VDD and the XIAO only drives 3.3 V.
- LEDs, C1-C3 and D4 are optional; the keys work without them.
- XIAO nRF52840 and ESP32S3 fit the same headers.  No copper under the
  nRF52840's on-board antenna (ANTENNA_KEEPOUT_KB).
- LiPo: J1 (battery wires) -> SW4 (slide switch, battery +) -> J2 (wires
  to the BAT pads under the module, which are not on the headers).
  J1.T only parks the pack's third wire; it is connected to nothing.
  Not for the XIAO RP2040, which has no charger.
"""

import json
import math
import os
import re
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

OUTLINE_MARGIN = 1.5

# Union polygon of the three key cells only (pure staircase),
# keyboard coords.  Key cells are U x U centred on each switch.
_half = U / 2.0
_mx, _my = KEYS_KB["M"]
_kx, _ky = KEYS_KB["K"]
_ox, _oy = KEYS_KB["O"]
UNION_KB = [
    (_ox - _half, _oy + _half),       # O top-left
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
    (_ox - _half, _oy - _half),       # O bottom-left (notch corner)
]


def offset_orthogonal_polygon(poly, d):
    """Offset an orthogonal simple polygon outward by d (mitre joins)."""
    n = len(poly)
    area = 0.0
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        area += x1 * y2 - x2 * y1
    sign = 1.0 if area > 0 else -1.0
    lines = []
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
        denom = d1[0] * d2[1] - d1[1] * d2[0]
        t = ((p2[0] - p1[0]) * d2[1] - (p2[1] - p1[1]) * d2[0]) / denom
        out.append((p1[0] + t * d1[0], p1[1] + t * d1[1]))
    return out


OUTLINE_KB = offset_orthogonal_polygon(UNION_KB, OUTLINE_MARGIN)
OUTLINE = [pcb(x, y) for x, y in OUTLINE_KB]
BOARD_TOP_KB = _oy + _half + OUTLINE_MARGIN        # 49.125

# ---------------------------------------------------------------- XIAO
# Body 21 (length, USB direction) x 17.8 mm, on the back under the
# O key, USB-C mouth flush with the top board edge.
XIAO_LEN = 21.0
XIAO_WID = 17.8
XIAO_CENTRE_KB = (_ox, BOARD_TOP_KB - XIAO_LEN / 2.0)   # (23.813, 38.625)
XIAO_CENTRE = pcb(*XIAO_CENTRE_KB)

PAD_PITCH = 2.54
ROW_SPACING = 15.24        # between the module's header hole rows
FIRST_PAD_FROM_USB = 2.91  # Fab Academy library cross-check
HEADER_DRILL = 1.0         # Seeed through-hole land pattern
HEADER_PAD_SIZE = (2.0, 1.6)
HEADER_PAD_SHIFT = 0.3     # pad copper shifted away from the switch

# Viewed from the top of the main board (module flipped to back,
# USB up): D column on the right, power column on the left.
# Both lists are USB end first (top to bottom in keyboard coords).
RIGHT_PINS = ["D0", "D1", "D2", "D3", "D4", "D5", "D6"]
LEFT_PINS = ["5V", "GND", "3V3", "D10", "D9", "D8", "D7"]

GPIO_OF_PIN = {
    "D0": 26, "D1": 27, "D2": 28, "D3": 29, "D4": 6, "D5": 7,
    "D6": 0, "D7": 1, "D8": 2, "D9": 4, "D10": 3,
}

KEY_TO_PIN = {"M": "D0", "K": "D1", "O": "D2"}


def xiao_pad_kb(pin):
    """Pad centre in keyboard coords."""
    if pin in RIGHT_PINS:
        idx = RIGHT_PINS.index(pin)
        x_kb = _ox + ROW_SPACING / 2.0
    else:
        idx = LEFT_PINS.index(pin)
        x_kb = _ox - ROW_SPACING / 2.0
    y_kb = BOARD_TOP_KB - FIRST_PAD_FROM_USB - idx * PAD_PITCH
    return (x_kb, y_kb)


def xiao_pad_pos(pin):
    return pcb(*xiao_pad_kb(pin))


# ---------------------------------------------------------------- nets
# Unused pins get the net names KiCad derives from the schematic's
# no-connect flags, so that the schematic parity check is clean.
UNUSED = [("U1", p) for p in ("3V3", "D4", "D5", "D6", "D7", "D8",
                              "D9", "D10")] + [("D3", "DOUT"), ("J1", "T"),
                              ("SW4", "3")]


def nc_net(ref, pin):
    return f"unconnected-({ref}-Pad{pin})"


NETS = {i: n for i, n in enumerate(
    ["", "GND", "KEY_M", "KEY_K", "KEY_O", "LED_PWR", "LED_VDD",
     "LED_DATA", "LED_MK", "LED_KO", "BAT_P", "BAT_N", "BAT_SW"] + [nc_net(*u) for u in UNUSED])}
NET_ID = {v: k for k, v in NETS.items() if v}
XIAO_NET = {"D0": "KEY_M", "D1": "KEY_K", "D2": "KEY_O",
            "D3": "LED_DATA", "5V": "LED_PWR", "GND": "GND"}

# Through-hole switch geometry (KiCad local coords, y down), all keys.
# MX pins: pin 1 at (+2.54, -5.08), pin 2 at (-3.81, -2.54).
TH_PIN1 = (2.54, -5.08)
TH_PIN2 = (-3.81, -2.54)
TH_PAD_DIA, TH_DRILL = 2.2, 1.5
NPTH = [  # (x, y, drill), KiCad local coords
    (0.0, 0.0, 3.9878),
    (-5.08, 0.0, 1.7018),
    (5.08, 0.0, 1.7018),
]


def switch_signal_kb(key):
    """Keyboard coords of the switch pin 1 (signal)."""
    cx, cy = KEYS_KB[key]
    return (cx + TH_PIN1[0], cy - TH_PIN1[1])


VIA_SIZE, VIA_DRILL = 0.6, 0.3

def load_routes():
    """routes.json: net -> {"tracks": [[layer, width, [[x, y]..]]..],
    "vias": [[x, y]..]}, keyboard coords (written by route.py)."""
    with open(os.path.join(OUT_DIR, "routes.json")) as f:
        return json.load(f)


# M2 mounting holes, keyboard coords.  MK: exact key midpoint.
# KO: south-east of the midpoint, where a 4 mm screw head clears both
# the K switch body (top) and the XIAO (back) by 2.0 mm from centre.
MOUNT_HOLES_KB = {"MK": (4.7625, 9.525), "KO": (18.54, 25.6)}
SCREW_HEAD_R = 2.0
MOUNT_HOLE_DRILL = 2.2

# ---------------------------------------------------------------- LEDs
# LED centre relative to switch centre, keyboard coords: under the
# switch's LED window, opposite the contact pins.
LED_REL_KB = (0.0, -5.08)
# Pads relative to LED centre, keyboard coords, seen from the top.
LED_PADS_KB = {
    "VDD": (-2.9, 0.75),
    "DIN": (2.9, 0.75),
    "GND": (2.9, -0.75),
    "DOUT": (-2.9, -0.75),
}
# Leads reach 2.94 mm from centre; pad inner edge keeps 0.5 mm to the
# cutout.
LED_PAD_SIZE = (1.3, 0.82)
LED_CUTOUT_HALF = (1.74, 1.54)  # 3.48 x 3.08 mm light hole
# 100 nF 1206 on B.Cu beside LED VDD; pad 1 (VDD) north, pad 2 south.
# KiCad HandSolder land pattern (1.33 x 1.80 mm pads).
CAP_REL_KB = (-4.9, -5.08)
CAP_PAD_SIZE = (1.8, 1.33)
CAP_PAD_DY = 1.5625
# LED supply diode, SOD-123 on B.Cu, north of the K switch centre.
DIODE_KB = (8.2, 25.0)
DIODE_PADS_KB = {"K": (-1.65, 0.0), "A": (1.65, 0.0)}
DIODE_PAD_SIZE = (0.9, 1.2)
DIODE_NET = {"K": "LED_VDD", "A": "LED_PWR"}

# ---------------------------------------------------------------- battery
# Wire / slide-switch holes on 2.54 mm pitch along the top of the K cell.
# ref -> (footprint name, value, drill, [(pin, silk label, net, x, y)])
WIRE_PAD_DIA = 1.8
WIRE_PARTS = {
    "J1": ("Wire_Battery_1x3", "LiPo wires", 0.9, [
        ("-", "B-", "BAT_N", 0.1, 28.0),
        ("+", "B+", "BAT_P", 0.1, 25.46),
        ("T", "NC", None, 0.1, 22.92)]),
    "SW4": ("SlideSwitch_1x3_P2.54", "Battery switch", 1.0, [
        ("1", "ON", "BAT_P", 3.9, 28.0),
        ("2", "", "BAT_SW", 6.44, 28.0),
        ("3", "OFF", None, 8.98, 28.0)]),
    "J2": ("Wire_XIAO_BAT_1x2", "to XIAO BAT pads", 0.9, [
        ("+", "X+", "BAT_SW", 11.4, 28.0),
        ("-", "X-", "BAT_N", 13.94, 28.0)]),
}
# Under the XIAO nRF52840's chip antenna (module end away from USB):
# x min, y min, x max, y max; no pours, tracks or vias on either layer.
ANTENNA_KEEPOUT_KB = (20.7, 26.9, 30.5, 30.9)


def led_centre_kb(key):
    cx, cy = KEYS_KB[key]
    return (cx + LED_REL_KB[0], cy + LED_REL_KB[1])


def led_pad_kb(key, pin):
    cx, cy = led_centre_kb(key)
    dx, dy = LED_PADS_KB[pin]
    return (cx + dx, cy + dy)


def cap_centre_kb(key):
    cx, cy = KEYS_KB[key]
    return (cx + CAP_REL_KB[0], cy + CAP_REL_KB[1])


LED_CHAIN_NET = {"M": ("LED_DATA", "LED_MK"),
                 "K": ("LED_MK", "LED_KO"),
                 "O": ("LED_KO", None)}


# Key letter position relative to the switch centre.
LETTER_REL_KB = (-0.9, 4.6)


def uid():
    return str(uuid.uuid4())


def fmt(v):
    return f"{v:.4f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


# ---------------------------------------------------------------- PCB
def switch_footprint(key, ref):
    cx, cy = KEYS[key]
    net = NET_ID[f"KEY_{key}"]
    fp_name = "MX_throughhole"
    descr = "MX switch, through-hole soldered"
    lines = []
    lines.append(f'  (footprint "momoko:{fp_name}" (layer "F.Cu") '
                 f'(uuid "{uid()}") (at {fmt(cx)} {fmt(cy)})')
    lines.append(f'    (descr "{descr}")')
    lines.append(f'    (tags "keyboard switch")')
    lines.append(f'    (property "Reference" "{ref}" (at 0 8.5 0) '
                 f'(layer "F.SilkS") (uuid "{uid()}") '
                 f'(effects (font (size 1 1) (thickness 0.15))))')
    lines.append(f'    (property "Value" "MX_{key}" (at 0 8.5 0) '
                 f'(layer "F.Fab") (uuid "{uid()}") '
                 f'(effects (font (size 1 1) (thickness 0.15))))')
    # Silk/courtyard trimmed to +-6.5 mm for all keys (identical
    # footprints, matching the library copy): for O the XIAO
    # header pad rows pass either side by design, and the M2
    # mounting holes near key midpoints stay outside the
    # courtyard/silk box.
    silk_half = 6.5
    crtyd_half = 6.5
    # South border split around the LED cutout.
    for (x1, y1), (x2, y2) in (
            ((-silk_half, silk_half), (-2.2, silk_half)),
            ((2.2, silk_half), (silk_half, silk_half)),
            ((silk_half, silk_half), (silk_half, -silk_half)),
            ((silk_half, -silk_half), (-silk_half, -silk_half)),
            ((-silk_half, -silk_half), (-silk_half, silk_half))):
        lines.append(f'    (fp_line (start {fmt(x1)} {fmt(y1)}) '
                     f'(end {fmt(x2)} {fmt(y2)}) '
                     f'(stroke (width 0.12) (type default)) '
                     f'(layer "F.SilkS") (uuid "{uid()}"))')
    lines.append(f'    (fp_rect (start {fmt(-crtyd_half)} {fmt(-crtyd_half)}) '
                 f'(end {fmt(crtyd_half)} {fmt(crtyd_half)}) '
                 f'(stroke (width 0.05) (type default)) (fill none) '
                 f'(layer "F.CrtYd") (uuid "{uid()}"))')
    # Key letter is board-level gr_text (see build_pcb) so all
    # three switch footprints stay identical to the library copy.
    for num, (px, py), nid in (("1", TH_PIN1, net),
                               ("2", TH_PIN2, NET_ID["GND"])):
        lines.append(
            f'    (pad "{num}" thru_hole circle '
            f'(at {fmt(px)} {fmt(py)}) '
            f'(size {TH_PAD_DIA} {TH_PAD_DIA}) (drill {TH_DRILL}) '
            f'(layers "*.Cu" "*.Mask") '
            f'(net {nid} "{NETS[nid]}") (uuid "{uid()}"))')
    holes = NPTH
    for px, py, drill in holes:
        lines.append(
            f'    (pad "" np_thru_hole circle (at {fmt(px)} {fmt(py)}) '
            f'(size {drill} {drill}) (drill {drill}) '
            f'(layers "*.Cu" "*.Mask") (uuid "{uid()}"))')
    lines.append('  )')
    return "\n".join(lines)


def xiao_footprint():
    cx, cy = XIAO_CENTRE
    lines = []
    lines.append(f'  (footprint "momoko:XIAO_RP2040_header_back" (layer "B.Cu") '
                 f'(uuid "{uid()}") (at {fmt(cx)} {fmt(cy)})')
    lines.append(f'    (descr "Seeed XIAO RP2040 on 1x7 pin headers, back '
                 f'side, USB-C at the board top edge, rows 15.24mm apart")')
    lines.append(f'    (tags "xiao rp2040 controller")')
    lines.append(f'    (property "Reference" "U1" (at 0 12.5 0) '
                 f'(layer "B.SilkS") (uuid "{uid()}") '
                 f'(effects (font (size 1 1) (thickness 0.15)) '
                 f'(justify mirror)))')
    lines.append(f'    (property "Value" "XIAO_RP2040" (at 0 -12.5 0) '
                 f'(layer "B.Fab") (uuid "{uid()}") '
                 f'(effects (font (size 1 1) (thickness 0.15)) '
                 f'(justify mirror)))')
    lines.append(f'    (attr through_hole)')
    hw, hh = XIAO_WID / 2.0, XIAO_LEN / 2.0
    lines.append(f'    (fp_rect (start {fmt(-hw)} {fmt(-hh)}) '
                 f'(end {fmt(hw)} {fmt(hh)}) '
                 f'(stroke (width 0.1) (type default)) (fill none) '
                 f'(layer "B.Fab") (uuid "{uid()}"))')
    # Silk: bottom end of the module, between the header rows.
    lines.append(f'    (fp_line (start -6.3 {fmt(hh)}) '
                 f'(end 6.3 {fmt(hh)}) '
                 f'(stroke (width 0.12) (type default)) '
                 f'(layer "B.SilkS") (uuid "{uid()}"))')
    # Courtyard: the two header strips only; the O switch shares the
    # space between them by design.
    for x1, x2 in ((-9.1, -6.3), (6.3, 9.1)):
        lines.append(f'    (fp_rect (start {fmt(x1)} -9) '
                     f'(end {fmt(x2)} 9) '
                     f'(stroke (width 0.05) (type default)) (fill none) '
                     f'(layer "B.CrtYd") (uuid "{uid()}"))')
    lines.append(f'    (fp_text user "USB" (at 0 {fmt(-hh + 1.525)} 0) '
                 f'(layer "B.SilkS") (uuid "{uid()}") '
                 f'(effects (font (size 1.2 1.2) (thickness 0.2)) '
                 f'(justify mirror)))')
    for pin in RIGHT_PINS + LEFT_PINS:
        px, py = xiao_pad_pos(pin)
        lx, ly = px - cx, py - cy
        side = 1 if pin in RIGHT_PINS else -1
        net = XIAO_NET.get(pin) or nc_net("U1", pin)
        lines.append(
            f'    (pad "{pin}" thru_hole oval '
            f'(at {fmt(lx)} {fmt(ly)}) '
            f'(size {HEADER_PAD_SIZE[0]} {HEADER_PAD_SIZE[1]}) '
            f'(drill {HEADER_DRILL} '
            f'(offset {fmt(side * HEADER_PAD_SHIFT)} 0)) '
            f'(layers "*.Cu" "*.Mask") '
            f'(net {NET_ID[net]} "{net}") (uuid "{uid()}"))')
        # Pin name outside the module edge: readable once mounted.
        lines.append(
            f'    (fp_text user "{pin}" (at {fmt(side * 9.85)} {fmt(ly)} 90) '
            f'(layer "B.SilkS") (uuid "{uid()}") '
            f'(effects (font (size 0.8 0.8) (thickness 0.12)) '
            f'(justify mirror)))')
    lines.append('  )')
    return "\n".join(lines)


def mount_hole_footprint(key):
    cx, cy = pcb(*MOUNT_HOLES_KB[key])
    lines = []
    lines.append(f'  (footprint "momoko:MountingHole_M2" (layer "F.Cu") '
                 f'(uuid "{uid()}") (at {fmt(cx)} {fmt(cy)})')
    lines.append(f'    (descr "M2 mounting hole, NPTH, no copper")')
    lines.append(f'    (attr board_only exclude_from_pos_files '
                 f'exclude_from_bom)')
    lines.append(f'    (property "Reference" "MH_{key}" (at -3.2 0 0) '
                 f'(layer "B.SilkS") (uuid "{uid()}") '
                 f'(effects (font (size 0.8 0.8) (thickness 0.12)) '
                 f'(justify mirror)))')
    lines.append(f'    (property "Value" "M2" (at 0 -2.2 0) '
                 f'(layer "F.Fab") (uuid "{uid()}") '
                 f'(effects (font (size 0.8 0.8) (thickness 0.12))))')
    lines.append(f'    (pad "" np_thru_hole circle (at 0 0) '
                 f'(size {MOUNT_HOLE_DRILL} {MOUNT_HOLE_DRILL}) '
                 f'(drill {MOUNT_HOLE_DRILL}) '
                 f'(layers "*.Cu" "*.Mask") (uuid "{uid()}"))')
    lines.append('  )')
    return "\n".join(lines)


def led_footprint(key, ref):
    """SK6812MINI-E reverse-mount LED (optional population).

    Footprint origin at the LED centre; pads on B.Cu, body on
    the back over the Edge.Cuts light hole, soldered from the
    back.  Local KiCad coords: x = kb dx, y = -kb dy.
    """
    cx, cy = pcb(*led_centre_kb(key))
    din_net, dout_net = LED_CHAIN_NET[key]
    pad_net = {"DIN": din_net, "DOUT": dout_net or nc_net(ref, "DOUT"),
               "VDD": "LED_VDD", "GND": "GND"}
    lines = []
    lines.append(f'  (footprint "momoko:SK6812MINI-E_reverse" '
                 f'(layer "B.Cu") (uuid "{uid()}") '
                 f'(at {fmt(cx)} {fmt(cy)})')
    lines.append(f'    (descr "SK6812MINI-E reverse-mount RGB LED '
                 f'(LCSC C5149201), optional/DNP ok, back-side '
                 f'mount over light cutout, pads B.Cu: '
                 f'seen from the top clockwise VDD, DIN, GND, DOUT")')
    lines.append(f'    (attr smd)')
    lines.append(f'    (tags "led neopixel sk6812mini-e reverse")')
    # Reference on the back (visible; top is under the switch).
    lines.append(f'    (property "Reference" "{ref}" (at 0 -2.6 0) '
                 f'(layer "B.Fab") (uuid "{uid()}") '
                 f'(effects (font (size 0.8 0.8) (thickness 0.12)) '
                 f'(justify mirror)))')
    lines.append(f'    (property "Value" "SK6812MINI-E" (at 0 2.6 0) '
                 f'(layer "B.Fab") (uuid "{uid()}") '
                 f'(effects (font (size 0.8 0.8) (thickness 0.12)) '
                 f'(justify mirror)))')
    # Light-hole cutout (Edge.Cuts rectangle).
    hx, hy = LED_CUTOUT_HALF
    for (x1, y1), (x2, y2) in (((-hx, -hy), (hx, -hy)),
                               ((hx, -hy), (hx, hy)),
                               ((hx, hy), (-hx, hy)),
                               ((-hx, hy), (-hx, -hy))):
        lines.append(f'    (fp_line (start {fmt(x1)} {fmt(y1)}) '
                     f'(end {fmt(x2)} {fmt(y2)}) '
                     f'(stroke (width 0.1) (type solid)) '
                     f'(layer "Edge.Cuts") (uuid "{uid()}"))')
    # Silk dot beside the GND pad: the LED's chamfered lead goes here.
    lines.append(f'    (fp_circle (center 3.95 0.75) (end 4.1 0.75) '
                 f'(stroke (width 0.12) (type solid)) (fill yes) '
                 f'(layer "B.SilkS") (uuid "{uid()}"))')
    # No courtyard: the LED stacks under the switch by design
    # (same rationale as the XIAO footprint).
    for pin in ("DIN", "GND", "VDD", "DOUT"):
        dx, dy = LED_PADS_KB[pin]
        net_name = pad_net[pin]
        net_part = f' (net {NET_ID[net_name]} "{net_name}")'
        lines.append(
            f'    (pad "{pin}" smd roundrect '
            f'(at {fmt(dx)} {fmt(-dy)}) '
            f'(size {LED_PAD_SIZE[0]} {LED_PAD_SIZE[1]}) '
            f'(layers "B.Cu" "B.Paste" "B.Mask") '
            f'(roundrect_rratio 0.25){net_part} (uuid "{uid()}"))')
    lines.append('  )')
    return "\n".join(lines)


def cap_footprint(key, ref):
    """100 nF 1206 LED decoupling cap on B.Cu (optional/DNP ok).

    Pad 1 (north, kb +y) = LED_VDD, pad 2 (south) = GND.
    """
    cx, cy = pcb(*cap_centre_kb(key))
    lines = []
    lines.append(f'  (footprint "momoko:C_1206_back" (layer "B.Cu") '
                 f'(uuid "{uid()}") (at {fmt(cx)} {fmt(cy)})')
    lines.append(f'    (descr "100nF 1206 LED decoupling, back side, '
                 f'optional/DNP ok, pad1 north = LED_VDD")')
    lines.append(f'    (attr smd)')
    lines.append(f'    (property "Reference" "{ref}" (at -2.2 0 0) '
                 f'(layer "B.Fab") (uuid "{uid()}") '
                 f'(effects (font (size 0.8 0.8) (thickness 0.12)) '
                 f'(justify mirror)))')
    lines.append(f'    (property "Value" "100nF" (at 2.2 0 0) '
                 f'(layer "B.Fab") (uuid "{uid()}") '
                 f'(effects (font (size 0.8 0.8) (thickness 0.12)) '
                 f'(justify mirror)))')
    lines.append(f'    (fp_rect (start -1.1 -2.45) (end 1.1 2.45) '
                 f'(stroke (width 0.05) (type solid)) (fill none) '
                 f'(layer "B.CrtYd") (uuid "{uid()}"))')
    for num, dy_kb, net_name in (("1", CAP_PAD_DY, "LED_VDD"),
                                 ("2", -CAP_PAD_DY, "GND")):
        nid = NET_ID[net_name]
        lines.append(
            f'    (pad "{num}" smd roundrect '
            f'(at 0 {fmt(-dy_kb)}) '
            f'(size {CAP_PAD_SIZE[0]} {CAP_PAD_SIZE[1]}) '
            f'(layers "B.Cu" "B.Paste" "B.Mask") '
            f'(roundrect_rratio 0.25) '
            f'(net {nid} "{net_name}") (uuid "{uid()}"))')
    lines.append('  )')
    return "\n".join(lines)


def diode_footprint(ref):
    """LED supply diode D4, SOD-123 on B.Cu (optional)."""
    cx, cy = pcb(*DIODE_KB)
    lines = []
    lines.append(f'  (footprint "momoko:D_SOD-123_back" (layer "B.Cu") '
                 f'(uuid "{uid()}") (at {fmt(cx)} {fmt(cy)})')
    lines.append(f'    (descr "1N4148W SOD-123, back side, LED supply drop")')
    lines.append(f'    (attr smd)')
    for prop, val, y, layer in (("Reference", ref, 1.6, "B.SilkS"),
                                ("Value", "1N4148W", -1.6, "B.Fab")):
        lines.append(f'    (property "{prop}" "{val}" (at 0 {y} 0) '
                     f'(layer "{layer}") (uuid "{uid()}") '
                     f'(effects (font (size 0.8 0.8) (thickness 0.12)) '
                     f'(justify mirror)))')
    lines.append(f'    (fp_rect (start -2.35 -0.95) (end 2.35 0.95) '
                 f'(stroke (width 0.05) (type solid)) (fill none) '
                 f'(layer "B.CrtYd") (uuid "{uid()}"))')
    # Silk: body sides plus the cathode bar beside pad K.
    for x1, y1, x2, y2, w in ((-0.9, -0.85, 0.9, -0.85, 0.12),
                              (-0.9, 0.85, 0.9, 0.85, 0.12),
                              (-0.75, -0.85, -0.75, 0.85, 0.25)):
        lines.append(f'    (fp_line (start {x1} {y1}) (end {x2} {y2}) '
                     f'(stroke (width {w}) (type solid)) '
                     f'(layer "B.SilkS") (uuid "{uid()}"))')
    for pin, (dx, dy) in DIODE_PADS_KB.items():
        net = DIODE_NET[pin]
        lines.append(f'    (pad "{pin}" smd roundrect '
                     f'(at {fmt(dx)} {fmt(-dy)}) '
                     f'(size {DIODE_PAD_SIZE[0]} {DIODE_PAD_SIZE[1]}) '
                     f'(layers "B.Cu" "B.Paste" "B.Mask") '
                     f'(roundrect_rratio 0.25) '
                     f'(net {NET_ID[net]} "{net}") (uuid "{uid()}"))')
    lines.append('  )')
    return "\n".join(lines)


def wire_footprint(ref):
    """Row of plated holes for wires or the slide switch (see WIRE_PARTS)."""
    name, value, drill, pins = WIRE_PARTS[ref]
    ox, oy = pins[0][3:]
    cx, cy = pcb(ox, oy)
    lines = []
    lines.append(f'  (footprint "momoko:{name}" (layer "B.Cu") '
                 f'(uuid "{uid()}") (at {fmt(cx)} {fmt(cy)})')
    lines.append(f'    (descr "{value}, 2.54mm pitch, back side")')
    lines.append(f'    (attr through_hole)')
    for prop, val in (("Reference", ref), ("Value", value)):
        lines.append(f'    (property "{prop}" "{val}" (at 0 0 0) '
                     f'(layer "B.Fab") (uuid "{uid()}") '
                     f'(effects (font (size 0.8 0.8) (thickness 0.12)) '
                     f'(justify mirror)))')
    vertical = pins[0][3] == pins[1][3]
    for pin, label, net, x, y in pins:
        net = net or nc_net(ref, pin)
        lx, ly = x - ox, oy - y
        lines.append(f'    (pad "{pin}" thru_hole circle '
                     f'(at {fmt(lx)} {fmt(ly)}) '
                     f'(size {WIRE_PAD_DIA} {WIRE_PAD_DIA}) (drill {drill}) '
                     f'(layers "*.Cu" "*.Mask") '
                     f'(net {NET_ID[net]} "{net}") (uuid "{uid()}"))')
        if label:
            tx, ty = (lx + 1.75, ly) if vertical else (lx, ly + 1.5)
            lines.append(f'    (fp_text user "{label}" '
                         f'(at {fmt(tx)} {fmt(ty)} 0) '
                         f'(layer "B.SilkS") (uuid "{uid()}") '
                         f'(effects (font (size 0.8 0.8) (thickness 0.12)) '
                         f'(justify mirror)))')
    x1, x2 = pins[0][3] - ox - 1.1, pins[-1][3] - ox + 1.1
    y1, y2 = -1.1, oy - pins[-1][4] + 1.1
    lines.append(f'    (fp_rect (start {fmt(x1)} {fmt(y1)}) '
                 f'(end {fmt(x2)} {fmt(y2)}) '
                 f'(stroke (width 0.05) (type solid)) (fill none) '
                 f'(layer "B.CrtYd") (uuid "{uid()}"))')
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
    out.append('  (generator_version "2.0")')
    out.append('  (general (thickness 1.6) (legacy_teardrops no))')
    out.append('  (paper "A4")')
    out.append('  (title_block (title "momoko MKO keyboard") (rev "5"))')
    out.append('  (layers')
    for num, name, kind in LAYERS:
        out.append(f'    ({num} "{name}" {kind})')
    out.append('  )')
    out.append('  (setup (pad_to_mask_clearance 0))')
    for nid in sorted(NETS):
        out.append(f'  (net {nid} "{NETS[nid]}")')
    n = len(OUTLINE)
    for i in range(n):
        x1, y1 = OUTLINE[i]
        x2, y2 = OUTLINE[(i + 1) % n]
        out.append(f'  (gr_line (start {fmt(x1)} {fmt(y1)}) '
                   f'(end {fmt(x2)} {fmt(y2)}) '
                   f'(stroke (width 0.1) (type solid)) '
                   f'(layer "Edge.Cuts") (uuid "{uid()}"))')
    out.append(xiao_footprint())
    for i, key in enumerate("MKO", start=1):
        out.append(switch_footprint(key, f"SW{i}"))
    for key in MOUNT_HOLES_KB:
        out.append(mount_hole_footprint(key))
    for i, key in enumerate("MKO", start=1):
        out.append(led_footprint(key, f"D{i}"))
        out.append(cap_footprint(key, f"C{i}"))
    out.append(diode_footprint("D4"))
    for ref in WIRE_PARTS:
        out.append(wire_footprint(ref))
    # Copper from routes.json (GND entry = stitching vias).
    for net_name, route in load_routes().items():
        nid = NET_ID[net_name]
        for layer, width, pts_kb in route["tracks"]:
            pts = [pcb(x, y) for x, y in pts_kb]
            for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                out.append(f'  (segment (start {fmt(x1)} {fmt(y1)}) '
                           f'(end {fmt(x2)} {fmt(y2)}) (width {width}) '
                           f'(layer "{layer}") (net {nid}) '
                           f'(uuid "{uid()}"))')
        for x_kb, y_kb in route["vias"]:
            vx, vy = pcb(x_kb, y_kb)
            out.append(f'  (via (at {fmt(vx)} {fmt(vy)}) '
                       f'(size {VIA_SIZE}) (drill {VIA_DRILL}) '
                       f'(layers "F.Cu" "B.Cu") (net {nid}) '
                       f'(uuid "{uid()}"))')
    # GND pours (unfilled; refill in KiCad).
    pts_str = " ".join(f"(xy {fmt(x)} {fmt(y)})" for x, y in OUTLINE)
    for layer in ("F.Cu", "B.Cu"):
        out.append(f'  (zone (net {NET_ID["GND"]}) (net_name "GND") '
                   f'(layer "{layer}") (uuid "{uid()}") (hatch edge 0.5)')
        out.append('    (connect_pads (clearance 0.2))')
        out.append('    (min_thickness 0.25) (filled_areas_thickness no)')
        out.append('    (fill yes (thermal_gap 0.25) (thermal_bridge_width 0.25))')
        out.append(f'    (polygon (pts {pts_str}))')
        out.append('  )')
    # No copper under the nRF52840 antenna.
    x1, y1, x2, y2 = ANTENNA_KEEPOUT_KB
    corners = " ".join(
        "(xy {} {})".format(*map(fmt, pcb(x, y)))
        for x, y in ((x1, y1), (x2, y1), (x2, y2), (x1, y2)))
    out.append(f'  (zone (net 0) (net_name "") (layers "F.Cu" "B.Cu") '
               f'(uuid "{uid()}") (name "antenna") (hatch edge 0.5) '
               f'(connect_pads (clearance 0)) (min_thickness 0.25) '
               f'(keepout (tracks not_allowed) (vias not_allowed) '
               f'(pads allowed) (copperpour not_allowed) '
               f'(footprints allowed)) '
               f'(fill (thermal_gap 0.5) (thermal_bridge_width 0.5)) '
               f'(polygon (pts {corners})))')
    # Key letters north-west of each centre hole, between the contact
    # pads (the south side holds the LED cutout).
    for key in "MKO":
        cx, cy = KEYS[key]
        lx, ly = cx + LETTER_REL_KB[0], cy - LETTER_REL_KB[1]
        out.append(f'  (gr_text "{key}" (at {fmt(lx)} {fmt(ly)} 0) '
                   f'(layer "F.SilkS") (uuid "{uid()}") '
                   f'(effects (font (size 2 2) (thickness 0.35))))')
    # Silkscreen title below the M keycap (top).
    tx, ty = pcb(0.0, -10.0)
    out.append(f'  (gr_text "momoko" (at {fmt(tx)} {fmt(ty)} 0) '
               f'(layer "F.SilkS") (uuid "{uid()}") '
               f'(effects (font (size 1.6 1.6) (thickness 0.3))))')
    out.append(')')
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------- schematic
SHEET_UUID = uid()


def sch_symbol_def(name, pins_left, pins_right, width=10.16):
    rows = max(len(pins_left), len(pins_right))
    height = (rows + 1) * 2.54
    top = height / 2.0
    lines = []
    lines.append(f'    (symbol "momoko:{name}" (pin_names (offset 0.508)) '
                 f'(pin_numbers hide)')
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
    x2 = x + direction * 5.08
    justify = "left" if direction > 0 else "right"
    return "\n".join([
        f'  (wire (pts (xy {fmt(x)} {fmt(y)}) (xy {fmt(x2)} {fmt(y)})) '
        f'(stroke (width 0) (type default)) (uuid "{uid()}"))',
        f'  (global_label "{label}" (shape passive) '
        f'(at {fmt(x2)} {fmt(y)} {0 if direction > 0 else 180}) '
        f'(fields_autoplaced yes) '
        f'(effects (font (size 1.27 1.27)) (justify {justify})) '
        f'(uuid "{uid()}"))',
    ])


def build_sch():
    xiao_left = RIGHT_PINS    # schematic left column: D0..D6
    xiao_right = LEFT_PINS    # schematic right column: 5V..D7
    xiao_def, xiao_top = sch_symbol_def("XIAO_RP2040", xiao_left, xiao_right,
                                        width=15.24)
    sw_def, sw_top = sch_symbol_def("MX_SWITCH", ["1"], ["2"], width=7.62)
    led_def, led_top = sch_symbol_def("SK6812MINI-E", ["DIN", "VDD"],
                                      ["DOUT", "GND"], width=10.16)
    cap_def, cap_top = sch_symbol_def("C_100NF", ["1"], ["2"], width=7.62)

    wire_defs = {ref: sch_symbol_def(part[0].split("_1x")[0].upper(),
                                     [p[0] for p in part[3]], [],
                                     width=7.62)
                 for ref, part in WIRE_PARTS.items()}
    diode_def, _ = sch_symbol_def("D_1N4148W", ["A"], ["K"], width=7.62)

    out = []
    out.append('(kicad_sch (version 20231120) (generator "momoko-mko-generator")')
    out.append('  (generator_version "2.0")')
    out.append(f'  (uuid "{SHEET_UUID}")')
    out.append('  (paper "A4")')
    out.append('  (title_block (title "momoko MKO keyboard") (rev "5"))')
    out.append('  (lib_symbols')
    out.append(xiao_def)
    out.append(sw_def)
    out.append(led_def)
    out.append(cap_def)
    out.append(diode_def)
    for symbol, _ in wire_defs.values():
        out.append(symbol)
    out.append('  )')

    ux, uy = 80.0, 60.0
    out.append(sch_instance("momoko:XIAO_RP2040", "U1", "XIAO_RP2040",
                            "momoko:XIAO_RP2040_header_back", ux, uy,
                            xiao_left + xiao_right))
    pin_label = XIAO_NET
    for side, pins, dx, direction in (
            ("left", xiao_left, -15.24 / 2 - 2.54, -1),
            ("right", xiao_right, 15.24 / 2 + 2.54, 1)):
        for i, pin in enumerate(pins):
            py = uy - (xiao_top - (i + 1) * 2.54)
            px = ux + dx
            if pin in pin_label:
                out.append(sch_wire_label(px, py, pin_label[pin], direction))
            else:
                out.append(f'  (no_connect (at {fmt(px)} {fmt(py)}) '
                           f'(uuid "{uid()}"))')

    for i, key in enumerate("MKO"):
        sx, sy = 140.0, 40.0 + i * 30.0
        fp = "momoko:MX_throughhole"
        out.append(sch_instance("momoko:MX_SWITCH", f"SW{i+1}", f"MX_{key}",
                                fp, sx, sy, ["1", "2"]))
        out.append(sch_wire_label(sx - 7.62 / 2 - 2.54, sy,
                                  f"KEY_{key}", -1))
        out.append(sch_wire_label(sx + 7.62 / 2 + 2.54, sy, "GND", 1))

    # Optional NeoPixel LEDs D1..D3 (M/K/O) + decoupling C1..C3.
    for i, key in enumerate("MKO"):
        lx, ly = 185.0, 40.0 + i * 30.0
        out.append(sch_instance("momoko:SK6812MINI-E", f"D{i+1}",
                                "SK6812MINI-E",
                                "momoko:SK6812MINI-E_reverse",
                                lx, ly, ["DIN", "VDD", "DOUT", "GND"]))
        din_net, dout_net = LED_CHAIN_NET[key]
        # Left pins: DIN (row 0), VDD (row 1).
        for row, label in ((0, din_net), (1, "LED_VDD")):
            py = ly - (led_top - (row + 1) * 2.54)
            out.append(sch_wire_label(lx - 10.16 / 2 - 2.54, py,
                                      label, -1))
        # Right pins: DOUT (row 0), GND (row 1).
        for row, label in ((0, dout_net), (1, "GND")):
            py = ly - (led_top - (row + 1) * 2.54)
            if label is None:
                out.append(f'  (no_connect '
                           f'(at {fmt(lx + 10.16 / 2 + 2.54)} '
                           f'{fmt(py)}) (uuid "{uid()}"))')
            else:
                out.append(sch_wire_label(lx + 10.16 / 2 + 2.54, py,
                                          label, 1))
        cx_, cy_ = 225.0, 40.0 + i * 30.0
        out.append(sch_instance("momoko:C_100NF", f"C{i+1}", "100nF",
                                "momoko:C_1206_back", cx_, cy_,
                                ["1", "2"]))
        out.append(sch_wire_label(cx_ - 7.62 / 2 - 2.54, cy_,
                                  "LED_VDD", -1))
        out.append(sch_wire_label(cx_ + 7.62 / 2 + 2.54, cy_,
                                  "GND", 1))

    # LED supply diode: XIAO 5V -> D4 -> LED_VDD.
    dx_, dy_ = 80.0, 110.0
    out.append(sch_instance("momoko:D_1N4148W", "D4", "1N4148W",
                            "momoko:D_SOD-123_back", dx_, dy_, ["A", "K"]))
    out.append(sch_wire_label(dx_ - 7.62 / 2 - 2.54, dy_, "LED_PWR", -1))
    out.append(sch_wire_label(dx_ + 7.62 / 2 + 2.54, dy_, "LED_VDD", 1))

    # Battery wires, slide switch and wires to the XIAO BAT pads.
    for i, (ref, (name, value, _, pins)) in enumerate(WIRE_PARTS.items()):
        x, y = 80.0 + 55.0 * i, 150.0
        top = wire_defs[ref][1]
        out.append(sch_instance("momoko:" + name.split("_1x")[0].upper(),
                                ref, value, f"momoko:{name}", x, y,
                                [p[0] for p in pins]))
        for row, pin in enumerate(pins):
            px, py = x - 7.62 / 2 - 2.54, y - (top - (row + 1) * 2.54)
            if pin[2]:
                out.append(sch_wire_label(px, py, pin[2], -1))
            else:
                out.append(f'  (no_connect (at {fmt(px)} {fmt(py)}) '
                           f'(uuid "{uid()}"))')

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


def library_footprint(fp_text, name):
    """Turn an embedded board footprint into a .kicad_mod library
    footprint: strip placement, uuid on the header, and net
    assignments; genericise Reference/Value."""
    lines = fp_text.split("\n")
    layer = re.search(r'\(layer "([^"]+)"\)', lines[0]).group(1)
    lines[0] = (f'(footprint "{name}" (version 20240108) '
                f'(generator "momoko-mko-generator") (layer "{layer}")')
    out = []
    for line in lines:
        line = re.sub(r' \(net \d+ "[^"]*"\)', '', line)
        line = re.sub(r'\(property "Reference" "[^"]*"',
                      '(property "Reference" "REF**"', line)
        line = re.sub(r'\(property "Value" "[^"]*"',
                      f'(property "Value" "{name}"', line)
        out.append(line)
    return "\n".join(out) + "\n"


def build_library():
    """Write momoko.pretty/ + fp-lib-table so KiCad resolves the
    'momoko' footprint library used by the board/schematic."""
    lib_dir = os.path.join(OUT_DIR, "momoko.pretty")
    os.makedirs(lib_dir, exist_ok=True)
    fps = {
        "MX_throughhole": switch_footprint("O", "SW3"),
        "XIAO_RP2040_header_back": xiao_footprint(),
        "MountingHole_M2": mount_hole_footprint("MK"),
        "SK6812MINI-E_reverse": led_footprint("M", "D1"),
        "C_1206_back": cap_footprint("M", "C1"),
        "D_SOD-123_back": diode_footprint("D4"),
        **{part[0]: wire_footprint(ref)
           for ref, part in WIRE_PARTS.items()},
    }
    # Remove stale footprints from earlier revisions.
    for stale in os.listdir(lib_dir):
        if stale.endswith(".kicad_mod") and stale[:-10] not in fps:
            os.remove(os.path.join(lib_dir, stale))
    for name, text in fps.items():
        with open(os.path.join(lib_dir, name + ".kicad_mod"), "w", newline="\n") as f:
            f.write(library_footprint(text, name))
    with open(os.path.join(OUT_DIR, "fp-lib-table"), "w", newline="\n") as f:
        f.write('(fp_lib_table (version 7)\n'
                '  (lib (name "momoko") (type "KiCad") '
                '(uri "${KIPRJMOD}/momoko.pretty") (options "") '
                '(descr "momoko MKO keyboard footprints"))\n'
                ')\n')


def main():
    with open(os.path.join(OUT_DIR, f"{PROJECT}.kicad_pcb"), "w", newline="\n") as f:
        f.write(build_pcb())
    with open(os.path.join(OUT_DIR, f"{PROJECT}.kicad_sch"), "w", newline="\n") as f:
        f.write(build_sch())
    with open(os.path.join(OUT_DIR, f"{PROJECT}.kicad_pro"), "w", newline="\n") as f:
        f.write(build_pro())
    build_library()
    xs = [p[0] for p in OUTLINE_KB]
    ys = [p[1] for p in OUTLINE_KB]
    print("wrote", PROJECT + ".kicad_pcb/.kicad_sch/.kicad_pro")
    print("switch centres (PCB mm):", {k: KEYS[k] for k in "MKO"})
    print(f"outline: {len(OUTLINE)} vertices, "
          f"{max(xs)-min(xs):.3f} x {max(ys)-min(ys):.3f} mm")


if __name__ == "__main__":
    main()
