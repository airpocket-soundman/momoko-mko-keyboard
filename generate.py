#!/usr/bin/env python3
"""Generator for the momoko MKO 3-key keyboard KiCad project (rev 4).

The .kicad_pcb / .kicad_sch files are emitted as S-expression text
with all geometry computed here.  After regenerating, refill zones
and run DRC with KiCad (10.0.9 verified 2026-12-14, 0 violations):
  kicad-cli pcb drc --refill-zones --save-board --severity-all \
      -o drc-report.txt momoko-mko.kicad_pcb
KiCad CLI on this VM:
  ~/workspace/tools/kicad/squashfs-root/usr/bin/kicad-cli

Rev 3 design (user direction: simplify assembly):
- Outline: union of the three 19.05 x 19.05 mm key cells expanded
  by OUTLINE_MARGIN.  Pure staircase, no controller tab.
- Key switch centres preserve the standard keyboard stagger exactly.
  Keyboard coordinates (x right, y up), M at origin:
      M (0, 0), K (+9.525, +19.05), O (+23.813, +38.10)
  KiCad PCB coordinates have y pointing down, so the sign flips.
- All three switches are through-hole soldered (no hot-swap
  sockets).  Each switch: pin 1 -> GPIO net, pin 2 -> GND,
  internal pull-ups, no diodes.
  M -> D0 (GPIO26), K -> D1 (GPIO27), O -> D2 (GPIO28).
- Controller: Seeed XIAO RP2040 on the BACK under the O key,
  length vertical, USB-C mouth flush with the top edge of the
  O cell.  Dual-purpose mounting: each pin has BOTH a B.Cu SMD
  carrier pad (3.2 x 1.27 mm, centred on the module edge line
  so it extends 1.6 mm under the module and 1.6 mm outside it
  for the castellated solder fillet) AND a phi0.9 plated
  through-hole with phi1.7 pads at the same centre, so the
  module can be castellated-soldered flat (~3.5 mm back
  protrusion) or mounted on 1x7 pin headers (~7 mm) instead.
  Pad pitch 2.54 mm, row spacing 15.24 mm, first pad centre
  2.91 mm from the USB end (cross-checked against the Fab
  Academy XIAO RP2040 library footprint: outline
  -10.531..+10.551 mm, pad column -7.62..+7.62 mm; the rev 2
  centred assumption was 2.88 mm, diff 0.03 mm).
  Because the module is flipped to the back with USB still up,
  its D0..D6 column lands on the RIGHT (viewed from the top) and
  the 5V/GND/3V3/D10..D7 column on the LEFT; D0/5V nearest USB.
- O switch pins protrude where the XIAO body sits: solder the O
  switch first, trim pins flush, then castellated-solder the
  XIAO over them (module back has no components).  Pin holes
  (kb (26.353, 43.18) and (20.003, 40.64)) sit well inside the
  carrier pad rows (inner edges kb x=16.513 / 31.113), so trimmed
  pin ends cannot reach the castellated pads.  Kapton tape over
  the trimmed joints is an optional extra insulator.
- M2 mounting holes (phi2.2 NPTH, no copper) near the
  midpoints between keys (below-centre positions would clash
  with switch body/keycap skirt): M-K midpoint exactly
  (4.7625, 9.525); K-O midpoint (16.669, 28.575) is under the
  XIAO body (kb x 14.913..32.713, y 28.125..49.125), so that
  hole sits at (17.65, 26.72), 2.10 mm from the midpoint --
  the closest spot that keeps the hole edge >= 0.3 mm south
  of the XIAO body, >= 0.2 mm clear of the K switch body
  corner, and clear of carrier pads, traces and board edge
  (KEY_K rerouted east around it).
- Signal traces 0.4 mm (one KEY_K run 0.25 mm, see ROUTES_KB),
  GND pours both layers (zones emitted unfilled; checked-in
  board has them filled by KiCad).  Courtyards trimmed to the
  intended stacked overlap (switches +-6.5 mm, XIAO carrier-pad
  row strips).

Rev 4 adds optional NeoPixel RGB LEDs, one per key:
- Part: OPSCO SK6812MINI-E reverse-mount addressable RGB,
  LCSC C5149201 (the part KiCad's standard
  LED_SK6812MINI-E_3.2x2.8mm_P1.5mm_ReverseMount footprint
  references).  Body 3.2 x 2.8 x 1.78 mm sits on the BACK
  over a PCB light cutout, leads solder to B.Cu pads on the
  back (reverse mount: the body-sized cutout means the leads
  physically cannot reach front pads), light shines through
  the cutout up into the MX switch LED window.
- Uniform placement relative to each switch: LED centre at
  (-0.8, +5.6) mm keyboard coords (north LED window, offset
  west so the 3.08 x 3.48 mm cutout clears the switch pin-1
  pad by 0.70 mm).  The footprint is rotated 90 degrees from
  the KiCad standard orientation (pads in two columns at
  x = centre +-0.75, y = centre +-2.725) because the standard
  orientation's east pads would overlap the pin-1 pad.
  Pin map (keyboard coords, i.e. seen from the top; the
  footprint is flipped to the back, which mirrors east-west
  vs the front-side rotation): DIN south-east, GND
  south-west, VDD north-east, DOUT north-west.  Derived from
  the KiCad standard footprint pad numbers (1=VSS, 2=DIN,
  3=VDD, 4=DOUT per the KiCad SK6812 symbol) rotated 90 deg
  and mirrored for back-side mounting.  Polarity stripe
  (beside GND/DIN) faces south; silk dot beside DIN on the
  back.  Pad size 0.82 x 0.9 mm (shortened from the KiCad
  1.35 mm length so pad inner edges keep >= 0.5 mm from the
  cutout).  North pads end at switch-relative y = +8.775 on
  the back, clear of everything on top; assembly order vs
  switches is unconstrained by the LED (solder LEDs from
  the back, before the XIAO).
- Chain: XIAO D3 (GPIO29) -> LED_M -> LED_K -> LED_O,
  powered from the XIAO 5V pin, GND common.  100 nF 0603
  decoupling per LED on the back at switch-relative
  (-4.2, +5.6) (under the switch footprint on B.Cu, clear
  of the XIAO pad rows for O).
- LEDs/caps are OPTIONAL population (DNP ok): the board
  works with them unmounted; unpopulated pads/cutouts do
  not interfere with switch or keycap.  BUT if the O LED
  is populated, the XIAO must be pin-header mounted
  (floated ~2.5 mm) to clear the LED body on the back;
  castellated flat mounting is only for O-LED-unpopulated
  builds.  (LED body protrudes ~1.8 mm max below the back
  surface in the worst case; header float clears it.)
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
ROW_SPACING = 15.24
# Assumption: pad row centred along the 21 mm length.
FIRST_PAD_FROM_USB = 2.91  # Fab Academy library cross-check (see docstring)
# Castellated carrier pads: centred on the module edge line
# (x = O centre +- XIAO_WID/2), extending in/out for the fillet.
CARRIER_PAD_SIZE = (3.2, 1.27)  # length (x) x width (y)
CARRIER_PAD_DX = XIAO_WID / 2.0  # 8.9 from O centre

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
NETS = {0: "", 1: "GND", 2: "KEY_M", 3: "KEY_K", 4: "KEY_O",
        5: "LED_5V", 6: "LED_DATA", 7: "LED_MK", 8: "LED_KO"}
NET_ID = {v: k for k, v in NETS.items() if v}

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


def carrier_pad_kb(pin):
    """Keyboard coords of the B.Cu castellated carrier pad centre."""
    x_kb = _ox + (CARRIER_PAD_DX if pin in RIGHT_PINS else -CARRIER_PAD_DX)
    return (x_kb, xiao_pad_kb(pin)[1])


# Signal routes, keyboard coords.  Each entry: list of
# (layer, [points]) plus via points where the layer changes.
# Hand-routed; clearances are checked by verify.py.
ROUTES_KB = {
    # M pin1 -> F.Cu up the staircase -> via at (14.8, 29.5) ->
    # B.Cu east then north in the corridor between the XIAO left
    # carrier row and the O switch peg hole -> across the top
    # into the D0 carrier pad.  (The old F.Cu run at x=14.8 all
    # the way up would cross the dual-purpose through-hole pads
    # of the XIAO left column.)  The y=12.2 horizontal clears
    # the M-K mounting hole at (4.7625, 9.525); the y=21.9 jog
    # clears the K centre/peg holes.
    "M": ([("F.Cu", [(2.54, 5.08), (2.54, 12.2), (12.2, 12.2),
                     (12.2, 21.9), (14.8, 21.9), (14.8, 29.5)]),
           # B.Cu north in the corridor and east into the D0
           # carrier pad, with an F.Cu hop over the O LED north
           # B.Cu pads (x 21.85..24.17 at y=46.215).
           ("B.Cu", [(14.8, 29.5), (17.42, 29.5),
                     (17.42, 46.215), (21.2, 46.215)]),
           ("F.Cu", [(21.2, 46.215), (26.0, 46.215),
                     (28.8, 45.9)]),
           ("B.Cu", [(28.8, 45.9), (30.4, 45.9)], 0.2),
           ("F.Cu", [(30.4, 45.9), (31.2, 46.215)]),
           ("B.Cu", [(31.2, 46.215), (32.2, 46.215)])],
          [(14.8, 29.5), (21.2, 46.215), (28.8, 45.9),
           (30.4, 45.9), (31.2, 46.215)]),
    # K pin1 -> B.Cu east of the K-O mounting hole (17.65, 26.72)
    # and north under the XIAO body -> via -> F.Cu west into the
    # corridor beside the XIAO left carrier row, up and across
    # -> via -> B.Cu into the D1 carrier pad.
    # The vertical F.Cu run threads between the XIAO left carrier
    # pads and the O switch peg hole (18.733, 38.1, phi1.7018);
    # at 0.4 mm wide it cannot satisfy hole clearance, so that
    # run (and its entry jog) is 0.25 mm wide.
    "K": ([("B.Cu", [(12.065, 24.13), (19.2, 24.13), (19.2, 35.0)]),
           ("F.Cu", [(19.2, 35.0), (17.45, 35.0), (17.45, 44.5),
                     (18.35, 44.5), (18.35, 47.3)], 0.25),
           ("B.Cu", [(18.35, 47.3), (29.5, 47.3)]),
           ("F.Cu", [(29.5, 47.3), (29.5, 43.675)]),
           ("B.Cu", [(29.5, 43.675), (32.2, 43.675)])],
          [(19.2, 35.0), (18.35, 47.3), (29.5, 47.3),
           (29.5, 43.675)]),
    # O pin1 -> B.Cu east then south to D2 carrier pad (rev 4:
    # rerouted east so the LED_KO chain can pass at x=26.35).
    "O": ([("B.Cu", [(26.353, 43.18), (29.5, 42.9), (29.5, 41.135),
                     (32.2, 41.135)])],
          []),
}
for _key, _pin in KEY_TO_PIN.items():
    _layers, _vias = ROUTES_KB[_key]
    _start = _layers[0][1][0]
    _end = _layers[-1][1][-1]
    _sx, _sy = switch_signal_kb(_key)
    _ex, _ey = carrier_pad_kb(_pin)
    assert abs(_start[0] - _sx) < 1e-6 and abs(_start[1] - _sy) < 1e-6, _key
    # Route ends inside the carrier pad (x within pad span, y centred).
    assert abs(_end[1] - _ey) < 1e-6, _key
    assert abs(_end[0] - _ex) <= CARRIER_PAD_SIZE[0] / 2.0, _key

TRACE_W = 0.4
VIA_SIZE, VIA_DRILL = 0.6, 0.3

# GND stitching vias (rev 4: LED traces/cutouts fragment the
# pours, so stitch F.Cu/B.Cu islands in open areas).
GND_VIAS_KB = [(2.0, 16.0), (-8.0, 8.0), (8.0, 16.0),
               (28.0, 32.0), (27.5, 44.5),
               (22.0, 32.0), (18.0, 20.0), (19.7, 23.0),
               (29.6, 35.5), (30.55, 44.8),
               (5.0, 16.0)]

# M2 mounting holes, keyboard coords, near key midpoints.
# M-K: exact midpoint.  K-O: 2.10 mm from the midpoint
# (midpoint itself is under the XIAO body; see docstring).
MOUNT_HOLES_KB = {"MK": (4.7625, 9.525), "KO": (17.65, 26.72)}
MOUNT_HOLE_DRILL = 2.2

# ---------------------------------------------------------------- LEDs
# SK6812MINI-E reverse-mount, uniform per key (see docstring).
# LED centre relative to switch centre, keyboard coords.
LED_REL_KB = (-0.8, 5.6)
# Pads relative to LED centre, keyboard coords (seen from the
# top).  KiCad standard footprint pads (local, y down):
# 1=VSS (-2.725, +0.75), 2=DIN (-2.725, -0.75),
# 3=VDD (+2.725, -0.75), 4=DOUT (+2.725, +0.75).  Rotated
# 90 deg and flipped to the back side (east-west mirror):
# DIN SE, GND SW, VDD NE, DOUT NW.  Pads are on B.Cu.
# Pad size (x, y); cutout half extents.
LED_PADS_KB = {
    "DIN": (0.75, -2.725),
    "GND": (-0.75, -2.725),
    "VDD": (0.75, 2.725),
    "DOUT": (-0.75, 2.725),
}
LED_PAD_SIZE = (0.82, 0.9)
LED_CUTOUT_HALF = (1.54, 1.74)  # 3.08 x 3.48 mm light hole
# 100 nF 0603 decoupling cap on B.Cu, centre relative to switch;
# pad 1 (VDD) north, pad 2 (GND) south, centres +-0.8 in y.
CAP_REL_KB = (-4.2, 5.6)
CAP_PAD_SIZE = (0.85, 0.9)
CAP_PAD_DY = 0.8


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

# LED routes, keyboard coords, same format as ROUTES_KB.
# LED pads are on B.Cu (back-side reverse mount; DIN SE,
# GND SW, VDD NE, DOUT NW in kb coords).  Hand-routed around
# the existing KEY_* routes, mounting holes and switch pads;
# DRC + verify.py clearance checks apply.
LED_ROUTES_KB = {
    # 5V: XIAO 5V carrier pad (left column, B.Cu) -> via -> F.Cu
    # trunk at x=13.6 (west of the XIAO left TH pads, east of
    # the board step edge).  O VDD (NE pad) from the north via
    # a B.Cu stub; C3 from an F.Cu branch west/south.  K VDD
    # from the east on B.Cu (via at (10.6, 27.5), south of the
    # LED_DATA B.Cu run); C2 from an F.Cu branch at y=29.45.
    # M VDD from the east/north on B.Cu (via at (-0.05, 10.6));
    # C1 from an F.Cu branch west at y=10.6 then B.Cu south.
    "LED_5V": ([
        ("B.Cu", [(14.913, 46.215), (13.6, 46.215)]),
        ("F.Cu", [(13.6, 46.215), (13.6, 48.4), (29.0, 48.4),
                  (30.6, 47.9)], 0.25),
        ("B.Cu", [(30.6, 47.9), (30.6, 46.7),
                  (23.763, 46.7)], 0.2),
        ("F.Cu", [(19.613, 48.4), (19.613, 44.75)]),
        ("B.Cu", [(19.613, 44.75), (19.613, 44.5)]),
        ("F.Cu", [(13.6, 46.215), (13.6, 27.5)]),
        ("F.Cu", [(13.6, 29.45), (5.325, 29.45),
                  (5.325, 25.9)], 0.25),
        ("B.Cu", [(5.325, 25.9), (5.325, 25.45)]),
        ("F.Cu", [(13.6, 27.5), (10.6, 27.5)]),
        ("B.Cu", [(10.6, 27.5), (9.475, 27.5),
                  (9.475, 27.375)]),
        ("B.Cu", [(13.6, 27.5), (16.0, 27.5), (16.0, 25.8),
                  (15.5, 25.8)]),
        ("F.Cu", [(15.5, 25.8), (15.5, 21.3), (16.2, 21.3),
                  (16.2, 8.8), (7.0, 8.8)]),
        ("B.Cu", [(7.0, 8.8), (7.0, 7.9), (1.9, 7.9),
                  (1.9, 9.85), (0.4, 9.85)]),
        ("B.Cu", [(0.4, 9.85), (0.4, 8.325), (-0.05, 8.325)]),
        ("F.Cu", [(0.4, 9.85), (-4.2, 9.85),
                  (-4.2, 7.2)], 0.2),
        ("B.Cu", [(-4.2, 7.2), (-4.2, 6.4)]),
    ], [(13.6, 46.215), (30.6, 47.9), (19.613, 44.75),
        (5.325, 25.9), (10.6, 27.5), (13.6, 27.5),
        (15.5, 25.8), (7.0, 8.8), (0.4, 9.85),
        (-4.2, 7.2)]),
    # Data: XIAO D3 carrier pad -> B.Cu west/south under the
    # module, F.Cu hop over the KEY_K B.Cu vertical, B.Cu west
    # (0.2 mm run threading north of the K-O mounting hole and
    # the K LED north pads) and south at x=1.1, F.Cu hop over
    # the 5V B.Cu trunk, west at y=9.2, F.Cu south
    # around the M cell, east into a via east of LED_M
    # DIN (SE pad), B.Cu stub west into the pad.
    "LED_DATA": ([
        ("B.Cu", [(32.713, 38.595), (30.5, 38.595),
                  (30.5, 33.5), (20.5, 33.5), (20.5, 28.25)]),
        ("F.Cu", [(20.5, 28.25), (18.5, 28.25)], 0.25),
        ("B.Cu", [(18.5, 28.25), (15.0, 28.15), (1.1, 28.15)],
         0.2),
        ("B.Cu", [(1.1, 28.15), (1.1, 10.6)], 0.25),
        ("F.Cu", [(1.1, 10.6), (1.1, 9.2), (-2.4, 9.2)], 0.2),
        ("B.Cu", [(-2.4, 9.2), (-6.5, 9.2)], 0.2),
        ("F.Cu", [(-6.5, 9.2), (-6.5, -1.4),
                  (-4.0, -1.4), (-2.35, 1.0)], 0.25),
        ("F.Cu", [(-2.35, 1.0), (-2.35, 2.875),
                  (0.9, 2.875)], 0.2),
        ("B.Cu", [(0.9, 2.875), (-0.05, 2.875)]),
    ], [(20.5, 28.25), (18.5, 28.25), (1.1, 10.6),
        (-2.4, 9.2), (-6.5, 9.2), (0.9, 2.875)]),
    # LED_M DOUT (NW pad) -> LED_K DIN (SE pad): B.Cu north
    # (staying south of the staircase notch corner at
    # (-1.5, 11.025) for edge clearance), F.Cu diagonal/east
    # at y=11.4 with a B.Cu hop over the KEY_M F.Cu vertical
    # at x=2.54, B.Cu north east of the K centre hole, west
    # into DIN from the east.
    "LED_MK": ([
        ("B.Cu", [(-1.55, 8.325), (-1.7, 8.325),
                  (-1.7, 10.15), (-0.7, 10.5)]),
        ("F.Cu", [(-0.7, 10.5), (0.0, 11.4), (1.84, 11.4)],
         0.2),
        ("B.Cu", [(1.84, 11.4), (3.24, 11.4)], 0.2),
        ("F.Cu", [(3.24, 11.4), (12.9, 11.4)], 0.2),
        ("B.Cu", [(12.9, 11.4), (12.9, 21.55),
                  (9.475, 21.55)]),
    ], [(-0.7, 10.5), (1.84, 11.4), (3.24, 11.4),
        (12.9, 11.4)]),
    # LED_K DOUT (NW pad) -> LED_O DIN (SE pad): B.Cu west,
    # F.Cu north/east at y=28.8 with a B.Cu hop over the 5V
    # F.Cu branch, B.Cu east, F.Cu north at x=16.4 (east of
    # the XIAO left TH pads) and east at y=34.2, B.Cu north
    # and west into DIN from the east.
    "LED_KO": ([
        ("B.Cu", [(7.975, 27.375), (6.2, 27.375)]),
        ("F.Cu", [(6.2, 27.375), (6.2, 28.8), (8.8, 28.8)]),
        ("B.Cu", [(8.8, 28.8), (10.2, 28.8)]),
        ("F.Cu", [(10.2, 28.8), (12.9, 28.8)]),
        ("B.Cu", [(12.9, 28.8), (16.4, 28.8)]),
        ("F.Cu", [(16.4, 28.8), (16.4, 34.2), (26.35, 34.2)]),
        ("B.Cu", [(26.35, 34.2), (26.35, 40.975),
                  (23.763, 40.975)]),
    ], [(6.2, 27.375), (8.8, 28.8), (10.2, 28.8),
        (12.9, 28.8), (16.4, 28.8), (26.35, 34.2)]),
    # LED GND pads (SW): B.Cu stubs west into the switch GND
    # pin-2 pads, plus stitches tying the O switch GND pad
    # area to the pour (pours alone might island around the
    # cutouts / under the XIAO).
    "GND": ([
        ("B.Cu", [(-1.55, 2.875), (-3.0, 2.875)]),
        ("B.Cu", [(7.975, 21.925), (6.2, 21.925)]),
        ("B.Cu", [(5.715, 21.59), (3.0, 21.59), (3.0, 18.0)]),
        ("F.Cu", [(-3.81, 2.54), (-5.8, 2.54), (-5.8, 5.0)]),
        ("B.Cu", [(19.613, 42.9), (19.613, 39.4),
                  (20.003, 39.4)]),
        ("F.Cu", [(20.003, 40.64), (20.003, 39.4)]),
        ("B.Cu", [(20.003, 39.4), (19.95, 37.5),
                  (19.85, 36.0), (19.85, 23.3),
                  (19.7, 23.0)], 0.2),
        # Explicit GND tie: O-area GND (C3 track / SW3 pad via)
        # north on F.Cu, west over the KEY_K via, down B.Cu in
        # the corridor east of the XIAO left carrier row into
        # the U1 GND carrier pad (pours alone island here).
        ("F.Cu", [(20.003, 39.4), (18.3, 39.4), (18.3, 43.9),
                  (19.0, 43.9), (19.0, 47.9), (17.6, 47.9),
                  (16.92, 47.55)], 0.2),
        ("B.Cu", [(14.913, 43.675), (16.92, 43.675),
                  (16.92, 47.55)], 0.2),
        ("B.Cu", [(22.263, 40.975), (20.8, 40.975)]),
    ], [(20.003, 39.4), (16.92, 47.55)]),
}

def uid():
    return str(uuid.uuid4())


def fmt(v):
    return f"{v:.4f}".rstrip("0").rstrip(".") if isinstance(v, float) else str(v)


# ---------------------------------------------------------------- PCB
def switch_footprint(key, ref):
    cx, cy = KEYS[key]
    net = NET_ID[f"KEY_{key}"]
    through_hole = True
    fp_name = "MX_throughhole"
    descr = "MX switch, through-hole soldered (rev 3: no sockets)"
    lines = []
    lines.append(f'  (footprint "momoko:{fp_name}" (layer "F.Cu") '
                 f'(uuid "{uid()}") (at {fmt(cx)} {fmt(cy)})')
    lines.append(f'    (descr "{descr}")')
    lines.append(f'    (tags "keyboard switch")')
    # Reference south of the switch (north side is the LED).
    lines.append(f'    (property "Reference" "{ref}" (at 0 8.5 0) '
                 f'(layer "F.SilkS") (uuid "{uid()}") '
                 f'(effects (font (size 1 1) (thickness 0.15))))')
    lines.append(f'    (property "Value" "MX_{key}" (at 0 8.5 0) '
                 f'(layer "F.Fab") (uuid "{uid()}") '
                 f'(effects (font (size 1 1) (thickness 0.15))))')
    # Silk/courtyard trimmed to +-6.5 mm for all keys (identical
    # footprints, matching the library copy): for O the XIAO
    # carrier pad rows pass either side by design, and the M2
    # mounting holes near key midpoints stay outside the
    # courtyard/silk box.
    silk_half = 6.5
    crtyd_half = 6.5
    # Silk box with the north border split around the LED
    # cutout (rev 4: cutout spans x -2.34..0.74 at y=-6.5
    # KiCad, i.e. kb y=+6.5 north of centre).
    for (x1, y1), (x2, y2) in (
            ((-silk_half, silk_half), (silk_half, silk_half)),
            ((silk_half, silk_half), (silk_half, -silk_half)),
            ((silk_half, -silk_half), (1.0, -silk_half)),
            ((-2.6, -silk_half), (-silk_half, -silk_half)),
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
    lines.append(f'  (footprint "momoko:XIAO_RP2040_dual_back" (layer "B.Cu") '
                 f'(uuid "{uid()}") (at {fmt(cx)} {fmt(cy)})')
    lines.append(f'    (descr "Seeed XIAO RP2040 dual-purpose mounting '
                 f'on back under O key, USB-C flush with top edge: '
                 f'castellated SMD carrier pads plus phi0.9 TH holes '
                 f'(phi1.7 pads) at the same centres for pin headers; '
                 f'first pad 2.91mm from USB end (Fab Academy cross-check)")')
    lines.append(f'    (attr smd)')
    lines.append(f'    (tags "xiao rp2040 controller")')
    lines.append(f'    (property "Reference" "U1" (at 0 12.5 0) '
                 f'(layer "B.SilkS") (uuid "{uid()}") '
                 f'(effects (font (size 1 1) (thickness 0.15)) '
                 f'(justify mirror)))')
    lines.append(f'    (property "Value" "XIAO_RP2040" (at 0 -12.5 0) '
                 f'(layer "B.Fab") (uuid "{uid()}") '
                 f'(effects (font (size 1 1) (thickness 0.15)) '
                 f'(justify mirror)))')
    hw, hh = XIAO_WID / 2.0, XIAO_LEN / 2.0
    # Silk box inside the carrier pad inner edges (+-7.3) so it
    # does not cross the pads, and inside the body outline so it
    # is not clipped by the board top edge (USB end flush with it).
    lines.append(f'    (fp_rect (start -7 {fmt(-hh + 0.2)}) '
                 f'(end 7 {fmt(hh - 0.2)}) '
                 f'(stroke (width 0.12) (type default)) (fill none) '
                 f'(layer "B.SilkS") (uuid "{uid()}"))')
    # Courtyard = two strips over the carrier pad rows only.  The
    # O switch sits on top of this footprint by design (module
    # stacked under the key), so a full-body courtyard would
    # falsely claim keep-out over the switch pads/holes; the
    # strips cover exactly the carrier pads that must stay clear.
    for x1, x2 in ((-10.7, -7.1), (7.1, 10.7)):
        lines.append(f'    (fp_rect (start {fmt(x1)} -8.6) '
                     f'(end {fmt(x2)} 8.6) '
                     f'(stroke (width 0.05) (type default)) (fill none) '
                     f'(layer "B.CrtYd") (uuid "{uid()}"))')
    lines.append(f'    (fp_text user "USB" (at 0 {fmt(-hh + 1.525)} 0) '
                 f'(layer "B.SilkS") (uuid "{uid()}") '
                 f'(effects (font (size 1.2 1.2) (thickness 0.2)) '
                 f'(justify mirror)))')
    # Castellated carrier pads: B.Cu SMD, centred on the module
    # edge line, extending in/out for the solder fillet.
    pin_net = {"D0": "KEY_M", "D1": "KEY_K", "D2": "KEY_O",
               "D3": "LED_DATA", "5V": "LED_5V", "GND": "GND"}
    for pin in RIGHT_PINS + LEFT_PINS:
        px, py = pcb(*carrier_pad_kb(pin))
        lx, ly = px - cx, py - cy
        net_part = ""
        if pin in pin_net:
            nid = NET_ID[pin_net[pin]]
            net_part = f' (net {nid} "{pin_net[pin]}")'
        lines.append(
            f'    (pad "{pin}" smd roundrect '
            f'(at {fmt(lx)} {fmt(ly)}) '
            f'(size {CARRIER_PAD_SIZE[0]} {CARRIER_PAD_SIZE[1]}) '
            f'(layers "B.Cu" "B.Paste" "B.Mask") '
            f'(roundrect_rratio 0.25){net_part} (uuid "{uid()}"))')
        # Dual-purpose pin-header hole at the same centre:
        # phi0.9 plated TH, phi1.7 pads both sides.  Same pad
        # number as the SMD carrier pad (one electrical pin).
        lines.append(
            f'    (pad "{pin}" thru_hole circle '
            f'(at {fmt(lx)} {fmt(ly)}) '
            f'(size 1.7 1.7) (drill 0.9) '
            f'(layers "*.Cu" "*.Mask"){net_part} (uuid "{uid()}"))')
        # Pin name on back silkscreen, just inside the row.
        # D3/3V3/D10 labels are omitted: they would land on the
        # O switch peg holes / pin pads underneath the module.
        if pin in ("D3", "3V3", "D10", "GND"):
            continue
        inward = -3.4 if pin in RIGHT_PINS else 3.4
        lines.append(
            f'    (fp_text user "{pin}" (at {fmt(lx + inward)} {fmt(ly)} 0) '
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
    pad_net = {"DIN": din_net, "DOUT": dout_net,
               "VDD": "LED_5V", "GND": "GND"}
    lines = []
    lines.append(f'  (footprint "momoko:SK6812MINI-E_reverse" '
                 f'(layer "B.Cu") (uuid "{uid()}") '
                 f'(at {fmt(cx)} {fmt(cy)})')
    lines.append(f'    (descr "SK6812MINI-E reverse-mount RGB LED '
                 f'(LCSC C5149201), optional/DNP ok, back-side '
                 f'mount over light cutout, pads B.Cu: '
                 f'DIN SE, GND SW, VDD NE, DOUT NW (kb coords), '
                 f'polarity stripe south")')
    lines.append(f'    (attr smd)')
    lines.append(f'    (tags "led neopixel sk6812mini-e reverse")')
    # Reference on the back (visible; top is under the switch).
    lines.append(f'    (property "Reference" "{ref}" (at -3.5 6.8 0) '
                 f'(layer "B.Fab") (uuid "{uid()}") '
                 f'(effects (font (size 0.8 0.8) (thickness 0.12)) '
                 f'(justify mirror)))')
    lines.append(f'    (property "Value" "SK6812MINI-E" (at 0 -5.2 0) '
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
    # Polarity/orientation mark on the back silk: dot east of
    # the DIN pad (kb SE = KiCad local (+0.75, +2.725)), on
    # the DIN/GND stripe side.  Visible from the back during
    # LED soldering (mirrored view: DIN appears south-west).
    lines.append(f'    (fp_circle (center 1.55 2.725) (end 1.7 2.725) '
                 f'(stroke (width 0.12) (type solid)) (fill yes) '
                 f'(layer "B.SilkS") (uuid "{uid()}"))')
    # No courtyard: the LED stacks under the switch by design
    # (same rationale as the XIAO footprint).
    for pin in ("DIN", "GND", "VDD", "DOUT"):
        dx, dy = LED_PADS_KB[pin]
        net_name = pad_net[pin]
        net_part = (f' (net {NET_ID[net_name]} "{net_name}")'
                    if net_name else '')
        lines.append(
            f'    (pad "{pin}" smd roundrect '
            f'(at {fmt(dx)} {fmt(-dy)}) '
            f'(size {LED_PAD_SIZE[0]} {LED_PAD_SIZE[1]}) '
            f'(layers "B.Cu" "B.Paste" "B.Mask") '
            f'(roundrect_rratio 0.25){net_part} (uuid "{uid()}"))')
    lines.append('  )')
    return "\n".join(lines)


def cap_footprint(key, ref):
    """100 nF 0603 LED decoupling cap on B.Cu (optional/DNP ok).

    Pad 1 (north, kb +y) = LED_5V, pad 2 (south) = GND.
    """
    cx, cy = pcb(*cap_centre_kb(key))
    lines = []
    lines.append(f'  (footprint "momoko:C_0603_back" (layer "B.Cu") '
                 f'(uuid "{uid()}") (at {fmt(cx)} {fmt(cy)})')
    lines.append(f'    (descr "100nF 0603 LED decoupling, back side, '
                 f'optional/DNP ok, pad1 north = LED_5V")')
    lines.append(f'    (attr smd)')
    lines.append(f'    (property "Reference" "{ref}" (at -2.2 0 0) '
                 f'(layer "B.Fab") (uuid "{uid()}") '
                 f'(effects (font (size 0.8 0.8) (thickness 0.12)) '
                 f'(justify mirror)))')
    lines.append(f'    (property "Value" "100nF" (at 2.2 0 0) '
                 f'(layer "B.Fab") (uuid "{uid()}") '
                 f'(effects (font (size 0.8 0.8) (thickness 0.12)) '
                 f'(justify mirror)))')
    lines.append(f'    (fp_rect (start -0.9 -1.3) (end 0.9 1.3) '
                 f'(stroke (width 0.05) (type solid)) (fill none) '
                 f'(layer "B.CrtYd") (uuid "{uid()}"))')
    for num, dy_kb, net_name in (("1", CAP_PAD_DY, "LED_5V"),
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
    out.append('  (title_block (title "momoko MKO keyboard") (rev "4"))')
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
    # Signal traces + layer-change vias.
    for key in "MKO":
        nid = NET_ID[f"KEY_{key}"]
        layers, vias = ROUTES_KB[key]
        for entry in layers:
            layer, pts_kb = entry[0], entry[1]
            width = entry[2] if len(entry) > 2 else TRACE_W
            pts = [pcb(x, y) for x, y in pts_kb]
            for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                out.append(f'  (segment (start {fmt(x1)} {fmt(y1)}) '
                           f'(end {fmt(x2)} {fmt(y2)}) (width {width}) '
                           f'(layer "{layer}") (net {nid}) '
                           f'(uuid "{uid()}"))')
        for x_kb, y_kb in vias:
            vx, vy = pcb(x_kb, y_kb)
            out.append(f'  (via (at {fmt(vx)} {fmt(vy)}) '
                       f'(size {VIA_SIZE}) (drill {VIA_DRILL}) '
                       f'(layers "F.Cu" "B.Cu") (net {nid}) '
                       f'(uuid "{uid()}"))')
    # LED chain / power / GND stub traces + vias.
    for net_name, (layers, vias) in LED_ROUTES_KB.items():
        nid = NET_ID[net_name]
        for entry in layers:
            layer, pts_kb = entry[0], entry[1]
            width = entry[2] if len(entry) > 2 else TRACE_W
            pts = [pcb(x, y) for x, y in pts_kb]
            for (x1, y1), (x2, y2) in zip(pts, pts[1:]):
                out.append(f'  (segment (start {fmt(x1)} {fmt(y1)}) '
                           f'(end {fmt(x2)} {fmt(y2)}) (width {width}) '
                           f'(layer "{layer}") (net {nid}) '
                           f'(uuid "{uid()}"))')
        for x_kb, y_kb in vias:
            vx, vy = pcb(x_kb, y_kb)
            out.append(f'  (via (at {fmt(vx)} {fmt(vy)}) '
                       f'(size {VIA_SIZE}) (drill {VIA_DRILL}) '
                       f'(layers "F.Cu" "B.Cu") (net {nid}) '
                       f'(uuid "{uid()}"))')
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
        out.append('    (connect_pads (clearance 0.2))')
        out.append('    (min_thickness 0.25) (filled_areas_thickness no)')
        out.append('    (fill yes (thermal_gap 0.25) (thermal_bridge_width 0.25))')
        out.append(f'    (polygon (pts {pts_str}))')
        out.append('  )')
    # Key letters just below each switch centre hole: all three
    # at the same relative position (cx, cy+3.8 in KiCad coords,
    # i.e. 3.8 mm south of centre) and the same 2.5 mm size.
    # Centre hole r=1.994, so the glyph top (~cy+2.55) clears
    # the hole/mask edge; pins are north, peg holes at (+-5.08,0),
    # and no F.Cu trace passes south of any centre within the
    # glyph box (M route x=12.2 kb vertical clears K's letter).
    for key in "MKO":
        cx, cy = KEYS[key]
        lx, ly, size, thick = cx, cy + 3.8, 2.5, 0.4
        out.append(f'  (gr_text "{key}" (at {fmt(lx)} {fmt(ly)} 0) '
                   f'(layer "F.SilkS") (uuid "{uid()}") '
                   f'(effects (font (size {size} {size}) '
                   f'(thickness {thick}))))')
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
        f'  (label "{label}" (at {fmt(x2)} {fmt(y)} 0) '
        f'(fields_autoplaced yes) '
        f'(effects (font (size 1.27 1.27)) (justify {justify} bottom)) '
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

    out = []
    out.append('(kicad_sch (version 20231120) (generator "momoko-mko-generator")')
    out.append('  (generator_version "2.0")')
    out.append(f'  (uuid "{SHEET_UUID}")')
    out.append('  (paper "A4")')
    out.append('  (title_block (title "momoko MKO keyboard") (rev "4"))')
    out.append('  (lib_symbols')
    out.append(xiao_def)
    out.append(sw_def)
    out.append(led_def)
    out.append(cap_def)
    out.append('  )')

    ux, uy = 80.0, 60.0
    out.append(sch_instance("momoko:XIAO_RP2040", "U1", "XIAO_RP2040",
                            "momoko:XIAO_RP2040_dual_back", ux, uy,
                            xiao_left + xiao_right))
    pin_label = {"D0": "KEY_M", "D1": "KEY_K", "D2": "KEY_O",
                 "D3": "LED_DATA", "5V": "LED_5V", "GND": "GND"}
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
        for row, label in ((0, din_net), (1, "LED_5V")):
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
                                "momoko:C_0603_back", cx_, cy_,
                                ["1", "2"]))
        out.append(sch_wire_label(cx_ - 7.62 / 2 - 2.54, cy_,
                                  "LED_5V", -1))
        out.append(sch_wire_label(cx_ + 7.62 / 2 + 2.54, cy_,
                                  "GND", 1))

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
    """Two-panel preview: top view (pure staircase + keycaps) and
    back view (as seen from behind: XIAO dual-mount under O)."""
    from PIL import Image, ImageDraw, ImageFont

    scale = 11  # px per mm
    xs = [p[0] for p in OUTLINE_KB]
    ys = [p[1] for p in OUTLINE_KB]
    bw, bh = max(xs) - min(xs), max(ys) - min(ys)
    pad, label_h = 26, 34
    panel_w = int(bw * scale) + 2 * pad
    panel_h = int(bh * scale) + 2 * pad + label_h
    img = Image.new("RGB", (2 * panel_w + 10, panel_h), (24, 60, 44))
    d = ImageDraw.Draw(img)
    try:
        font_big = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 40)
        font = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 20)
        font_small = ImageFont.truetype(
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf", 15)
    except OSError:
        font_big = font = font_small = ImageFont.load_default()

    def make_T(x_off, mirror):
        def T(p):
            x = (max(xs) - p[0]) if mirror else (p[0] - min(xs))
            return (x_off + pad + x * scale,
                    pad + (max(ys) - p[1]) * scale)
        return T

    # ---- top view
    T = make_T(0, mirror=False)
    d.polygon([T(p) for p in OUTLINE_KB], fill=(30, 110, 70),
              outline=(240, 240, 240), width=3)
    for hx, hy in MOUNT_HOLES_KB.values():
        tx, ty = T((hx, hy))
        r = MOUNT_HOLE_DRILL / 2 * scale
        d.ellipse([tx - r, ty - r, tx + r, ty + r],
                  fill=(24, 60, 44), outline=(240, 240, 240), width=2)
    for key in "MKO":
        cx, cy = KEYS_KB[key]
        half = 18.1 / 2
        d.rounded_rectangle(
            [T((cx - half, cy + half)), T((cx + half, cy - half))],
            radius=10, fill=(245, 242, 235), outline=(60, 60, 60), width=2)
        tx, ty = T((cx, cy))
        d.text((tx, ty), key, fill=(30, 30, 30), font=font_big, anchor="mm")
    tx, ty = T((0.0, -9.9))
    d.text((tx, ty), "momoko", fill=(255, 255, 255), font=font, anchor="mm")
    # LED light holes (north of each switch, under keycap).
    for key in "MKO":
        ex, ey = led_centre_kb(key)
        hx, hy = LED_CUTOUT_HALF
        d.rectangle([T((ex - hx, ey + hy)), T((ex + hx, ey - hy))],
                    fill=(255, 220, 120), outline=(120, 90, 30),
                    width=2)
    d.text((pad, panel_h - label_h + 6),
           "TOP: pure staircase, LED light holes (rev 4, optional)",
           fill=(220, 220, 220), font=font_small)

    # ---- back view (mirrored horizontally, as seen from behind)
    T = make_T(panel_w + 10, mirror=True)
    d.polygon([T(p) for p in OUTLINE_KB], fill=(26, 92, 60),
              outline=(240, 240, 240), width=3)
    # Signal traces (both layers, copper colour)
    for key in "MKO":
        layers, vias = ROUTES_KB[key]
        for entry in layers:
            pts = entry[1]
            d.line([T(p) for p in pts], fill=(230, 170, 60), width=3)
        for v in vias:
            vx, vy = T(v)
            d.ellipse([vx - 4, vy - 4, vx + 4, vy + 4],
                      fill=(230, 170, 60), outline=(120, 90, 30))
    for hx, hy in MOUNT_HOLES_KB.values():
        tx, ty = T((hx, hy))
        r = MOUNT_HOLE_DRILL / 2 * scale
        d.ellipse([tx - r, ty - r, tx + r, ty + r],
                  fill=(24, 60, 44), outline=(240, 240, 240), width=2)
    # Through-hole switch pins under M/K/O (back view)
    for key in "MKO":
        cx, cy = KEYS_KB[key]
        for px, py in (TH_PIN1, TH_PIN2):
            tx, ty = T((cx + px, cy - py))
            d.ellipse([tx - 7, ty - 7, tx + 7, ty + 7],
                      fill=(220, 180, 80), outline=(120, 90, 30))
    # XIAO under O
    cx, cy = XIAO_CENTRE_KB
    d.rounded_rectangle(
        [T((cx + XIAO_WID / 2, cy + XIAO_LEN / 2)),
         T((cx - XIAO_WID / 2, cy - XIAO_LEN / 2))],
        radius=8, fill=(35, 35, 40), outline=(200, 200, 200), width=2)
    # USB-C mouth at the top edge
    d.rectangle([T((cx + 4.5, BOARD_TOP_KB)),
                 T((cx - 4.5, BOARD_TOP_KB - 3.5))],
                fill=(170, 170, 180), outline=(90, 90, 90))
    for pin in RIGHT_PINS + LEFT_PINS:
        px, py = T(carrier_pad_kb(pin))
        d.ellipse([px - 6, py - 6, px + 6, py + 6],
                  fill=(220, 180, 80), outline=(120, 90, 30))
        # Dual-purpose pin-header through-hole at the same centre.
        d.ellipse([px - 2.5, py - 2.5, px + 2.5, py + 2.5],
                  fill=(24, 60, 44), outline=(120, 90, 30))
        inward = -16 if pin in RIGHT_PINS else 16
        # In back view the D column appears on the left.
        d.text((px - inward, py), pin, fill=(255, 255, 255),
               font=font_small, anchor="mm")
    # LED bodies in their cutouts + back decoupling caps.
    for key in "MKO":
        ex, ey = led_centre_kb(key)
        d.rounded_rectangle(
            [T((ex + 1.4, ey + 1.6)), T((ex - 1.4, ey - 1.6))],
            radius=4, fill=(250, 240, 210), outline=(120, 90, 30),
            width=2)
        gx, gy = cap_centre_kb(key)
        d.rectangle([T((gx + 0.4, gy + 0.8)), T((gx - 0.4, gy - 0.8))],
                    fill=(180, 140, 90), outline=(90, 70, 40), width=1)
    tx, ty = T((cx, cy - 4.5))
    d.text((tx, ty), "XIAO", fill=(255, 255, 255), font=font, anchor="mm")
    tx, ty = T((_kx, _ky - 9.9))
    d.text((tx, ty), "momoko", fill=(255, 255, 255), font=font, anchor="mm")
    d.text((panel_w + 10 + pad, panel_h - label_h + 6),
           "BACK: XIAO dual-mount under O (USB at top edge)",
           fill=(220, 220, 220), font=font_small)
    img.save(path)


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
        "XIAO_RP2040_dual_back": xiao_footprint(),
        "MountingHole_M2": mount_hole_footprint("MK"),
        "SK6812MINI-E_reverse": led_footprint("M", "D1"),
        "C_0603_back": cap_footprint("M", "C1"),
    }
    # Remove stale footprints from earlier revisions.
    for stale in os.listdir(lib_dir):
        if stale.endswith(".kicad_mod") and stale[:-10] not in fps:
            os.remove(os.path.join(lib_dir, stale))
    for name, text in fps.items():
        with open(os.path.join(lib_dir, name + ".kicad_mod"), "w") as f:
            f.write(library_footprint(text, name))
    with open(os.path.join(OUT_DIR, "fp-lib-table"), "w") as f:
        f.write('(fp_lib_table (version 7)\n'
                '  (lib (name "momoko") (type "KiCad") '
                '(uri "${KIPRJMOD}/momoko.pretty") (options "") '
                '(descr "momoko MKO keyboard footprints"))\n'
                ')\n')


def main():
    with open(os.path.join(OUT_DIR, f"{PROJECT}.kicad_pcb"), "w") as f:
        f.write(build_pcb())
    with open(os.path.join(OUT_DIR, f"{PROJECT}.kicad_sch"), "w") as f:
        f.write(build_sch())
    with open(os.path.join(OUT_DIR, f"{PROJECT}.kicad_pro"), "w") as f:
        f.write(build_pro())
    build_library()
    build_preview(os.path.join(OUT_DIR, "preview.png"))
    xs = [p[0] for p in OUTLINE_KB]
    ys = [p[1] for p in OUTLINE_KB]
    print("wrote", PROJECT + ".kicad_pcb/.kicad_sch/.kicad_pro, preview.png")
    print("switch centres (PCB mm):", {k: KEYS[k] for k in "MKO"})
    print(f"outline: {len(OUTLINE)} vertices, "
          f"{max(xs)-min(xs):.3f} x {max(ys)-min(ys):.3f} mm")


if __name__ == "__main__":
    main()
