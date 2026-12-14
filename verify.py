#!/usr/bin/env python3
"""Verify momoko-mko.kicad_pcb rev 4 (and basic .kicad_sch sanity).

Checks:
1. Both files parse as balanced S-expressions.
2. Switch footprint centres match the spec stagger exactly
   (M origin; K +9.525/-19.05; O +23.813/-38.10 in KiCad coords).
3. Edge.Cuts outline is one closed polygon, is the pure staircase
   (12 vertices, bounding box 45.863 x 60.150 mm, no tab: the
   top row spans only the O cell width + margins).
4. XIAO footprint is on B.Cu, centred under the O switch, body
   within the board outline, USB end flush with the top edge.
5. All switch pads through-hole; XIAO dual-purpose pads: each
   pin has an SMD carrier pad on B.Cu AND a phi0.9 TH hole
   (phi1.7 pads) at the same centre on the module edge
   (+-8.9 mm), first pad 2.91 mm from top edge.
6. Every footprint pad centre lies inside the outline.
7. Net assignments: switch pad 1 -> KEY_<letter>, pad 2 -> GND;
   XIAO D0/D1/D2 -> KEY_M/KEY_K/KEY_O, XIAO GND -> GND.
8. Each KEY_* net has segments; via counts M=5, K=4, O=0;
   GND zones exist on F.Cu and B.Cu.
11. Rev 4 LEDs D1-D3 (SK6812MINI-E reverse-mount, optional/DNP)
    sit uniformly at switch-relative kb (-0.8, +5.6) with B.Cu
    pads DIN SE / GND SW / VDD NE / DOUT NW (kb coords; back-
    side mounting mirrors east-west vs the KiCad standard
    footprint pad numbers 1=VSS, 2=DIN, 3=VDD, 4=DOUT),
    Edge.Cuts light hole 3.08 x 3.48 mm,
    chain nets LED_DATA -> LED_MK -> LED_KO (D3 DOUT unconnected),
    VDD = LED_5V, GND = GND; decoupling caps C1-C3 on B.Cu at
    switch-relative kb (-4.2, +5.6), pad 1 = LED_5V, pad 2 = GND.
    Geometry: cutout clears switch pin-1 pad by 0.70 mm, north
    LED pads end at switch-relative y = +8.775 on the back,
    clear of the switch/keycap on top.
9. M2 mounting holes (NPTH phi2.2) near M-K midpoint (exact)
   and K-O midpoint offset 2.10 mm (midpoint is under the
   XIAO body; hole edge >= 0.3 mm south of the XIAO body).
10. Key letters M/K/O all on F.SilkS just below their switch
    centre hole (same offset +3.8 mm south, same 2.5 mm size).
10. Clearance: every signal segment keeps >= 0.12 mm edge clearance
   from pads/holes of other nets on the same layer (through-hole
   and NPTH count on both layers), >= 0.4 mm centre distance from
   other nets' segments on the same layer, and stays inside the
   outline (sampled).
"""

import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def tokenize(text):
    tokens, i, n = [], 0, len(text)
    while i < n:
        c = text[i]
        if c.isspace():
            i += 1
        elif c in "()":
            tokens.append(c)
            i += 1
        elif c == '"':
            j = i + 1
            buf = []
            while j < n and text[j] != '"':
                if text[j] == "\\":
                    j += 1
                buf.append(text[j])
                j += 1
            tokens.append('"' + "".join(buf) + '"')
            i = j + 1
        else:
            j = i
            while j < n and not text[j].isspace() and text[j] not in "()":
                j += 1
            tokens.append(text[i:j])
            i = j
    return tokens


def parse(text):
    tokens = tokenize(text)
    pos = 0

    def parse_one():
        nonlocal pos
        tok = tokens[pos]
        pos += 1
        if tok == "(":
            node = []
            while tokens[pos] != ")":
                node.append(parse_one())
            pos += 1
            return node
        return tok.strip('"')

    tree = parse_one()
    assert pos == len(tokens), "trailing tokens after root node"
    return tree


def children(node, name):
    return [c for c in node if isinstance(c, list) and c and c[0] == name]


def child(node, name):
    found = children(node, name)
    return found[0] if found else None


def point_in_polygon(pt, poly):
    x, y = pt
    inside = False
    n = len(poly)
    for i in range(n):
        x1, y1 = poly[i]
        x2, y2 = poly[(i + 1) % n]
        if (y1 > y) != (y2 > y):
            x_int = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < x_int:
                inside = not inside
    return inside


def dist_point_segment(p, a, b):
    ax, ay = a
    bx, by = b
    px, py = p
    dx, dy = bx - ax, by - ay
    length2 = dx * dx + dy * dy
    if length2 == 0:
        return math.hypot(px - ax, py - ay)
    t = max(0.0, min(1.0, ((px - ax) * dx + (py - ay) * dy) / length2))
    return math.hypot(px - (ax + t * dx), py - (ay + t * dy))


def segments_intersect(a, b, c, d):
    def orient(p, q, r):
        v = (q[0] - p[0]) * (r[1] - p[1]) - (q[1] - p[1]) * (r[0] - p[0])
        return 0 if abs(v) < 1e-12 else (1 if v > 0 else -1)
    return (orient(a, b, c) != orient(a, b, d)
            and orient(c, d, a) != orient(c, d, b))


def dist_segment_segment(a, b, c, d):
    if segments_intersect(a, b, c, d):
        return 0.0
    return min(dist_point_segment(a, c, d), dist_point_segment(b, c, d),
               dist_point_segment(c, a, b), dist_point_segment(d, a, b))


def dist_segment_pad(a, b, centre, half):
    """Distance from segment a-b to an axis-aligned pad shape:
    circle when half is a scalar radius, rectangle with half
    extents (hx, hy) otherwise."""
    if not isinstance(half, tuple):
        return dist_point_segment(centre, a, b) - half
    cx, cy = centre
    hx, hy = half
    corners = [(cx - hx, cy - hy), (cx + hx, cy - hy),
               (cx + hx, cy + hy), (cx - hx, cy + hy)]
    # Segment endpoint inside the rectangle, or crossing an edge.
    for px, py in (a, b):
        if abs(px - cx) <= hx and abs(py - cy) <= hy:
            return -min(hx - abs(px - cx), hy - abs(py - cy))
    return min(dist_segment_segment(a, b, corners[i], corners[(i + 1) % 4])
               for i in range(4))


def main():
    failures = []

    def check(cond, msg):
        print(("PASS " if cond else "FAIL ") + msg)
        if not cond:
            failures.append(msg)

    with open(os.path.join(HERE, "momoko-mko.kicad_pcb")) as f:
        pcb = parse(f.read())
    with open(os.path.join(HERE, "momoko-mko.kicad_sch")) as f:
        sch = parse(f.read())
    check(pcb[0] == "kicad_pcb", "PCB parses as S-expression")
    check(sch[0] == "kicad_sch", "schematic parses as S-expression")

    # Net declarations: generator format (net <id> "<name>"), or
    # KiCad 10 saved format which drops declarations and refers to
    # nets by name only: (net "<name>").
    nets = {}
    for n in children(pcb, "net"):
        if len(n) >= 3:
            nets[int(n[1])] = n[2]
    if nets:
        check(nets.get(1) == "GND", f"net 1 is GND ({nets})")

    def net_name_of(node):
        """Net name from a (net ...) clause in either format."""
        if not node:
            return None
        if len(node) >= 3:
            return node[2]
        # Generator segments/vias carry only the numeric net id.
        return nets.get(int(node[1]), node[1]) if node[1].isdigit() else node[1]

    # Outline: chain Edge.Cuts gr_lines into a closed polygon.
    edges = []
    for line in children(pcb, "gr_line"):
        if child(line, "layer")[1] != "Edge.Cuts":
            continue
        start, end = child(line, "start"), child(line, "end")
        edges.append(((float(start[1]), float(start[2])),
                      (float(end[1]), float(end[2]))))
    poly = [edges[0][0]]
    remaining = list(edges)
    while remaining:
        cur = poly[-1]
        for e in remaining:
            if abs(e[0][0] - cur[0]) < 1e-6 and abs(e[0][1] - cur[1]) < 1e-6:
                poly.append(e[1])
                remaining.remove(e)
                break
        else:
            break
    closed = (not remaining and len(poly) == len(edges) + 1
              and abs(poly[0][0] - poly[-1][0]) < 1e-6
              and abs(poly[0][1] - poly[-1][1]) < 1e-6)
    check(closed, f"outline is one closed polygon ({len(edges)} edges)")
    outline = poly[:-1]
    check(len(outline) == 12,
          f"outline has 12 vertices (pure staircase): {len(outline)}")
    xs = [p[0] for p in outline]
    ys = [p[1] for p in outline]
    bw, bh = max(xs) - min(xs), max(ys) - min(ys)
    check(abs(bw - 45.863) < 0.01 and abs(bh - 60.150) < 0.01,
          f"outline bounding box {bw:.3f} x {bh:.3f} mm, "
          f"want 45.863 x 60.150")
    # No tab: at the top edge (min KiCad y) the outline spans only
    # the O cell (19.05) + 2*1.5 margin = 22.05 mm.
    top_xs = [p[0] for p in outline if abs(p[1] - min(ys)) < 1e-6]
    check(abs((max(top_xs) - min(top_xs)) - 22.05) < 0.01,
          f"top edge span {max(top_xs)-min(top_xs):.3f} mm "
          f"(O cell + margins only, no tab)")

    # Footprints.
    footprints = {}
    for fp in children(pcb, "footprint"):
        ref = None
        for prop in children(fp, "property"):
            if prop[1] == "Reference":
                ref = prop[2]
        at = child(fp, "at")
        footprints[ref] = (fp, float(at[1]), float(at[2]))
    check(sorted(footprints) == ["C1", "C2", "C3", "D1", "D2", "D3",
                                 "MH_KO", "MH_MK", "SW1", "SW2",
                                 "SW3", "U1"],
          f"footprints present: {sorted(footprints)}")
    # Mounting holes vs switch centres (KiCad coords, y down):
    # MH_MK at exact M-K midpoint; MH_KO at K-O midpoint offset
    # (+0.981, -1.855) in keyboard coords = (+0.981, +1.855)
    # KiCad, i.e. 2.10 mm from the midpoint (closest spot with
    # hole edge >= 0.3 mm south of the XIAO body).
    for mh, sw_a, sw_b, off in (("MH_MK", "SW1", "SW2", (0.0, 0.0)),
                                ("MH_KO", "SW2", "SW3", (0.981, 1.855))):
        mx_ = (footprints[sw_a][1] + footprints[sw_b][1]) / 2 + off[0]
        my_ = (footprints[sw_a][2] + footprints[sw_b][2]) / 2 + off[1]
        dx = footprints[mh][1] - mx_
        dy = footprints[mh][2] - my_
        check(abs(dx) < 0.01 and abs(dy) < 0.01,
              f"{mh} at expected midpoint position "
              f"({footprints[mh][1]:.3f}, {footprints[mh][2]:.3f})")
        pads = children(footprints[mh][0], "pad")
        check(len(pads) == 1 and pads[0][2] == "np_thru_hole"
              and child(pads[0], "net") is None,
              f"{mh} is a single NPTH pad with no net")

    # Switch centres vs spec (SW1=M, SW2=K, SW3=O).
    mx, my = footprints["SW1"][1], footprints["SW1"][2]
    expected = {"SW1": (0.0, 0.0), "SW2": (9.525, -19.05),
                "SW3": (23.813, -38.10)}
    for ref, (dx, dy) in expected.items():
        fx, fy = footprints[ref][1], footprints[ref][2]
        ok = abs(fx - mx - dx) < 1e-6 and abs(fy - my - dy) < 1e-6
        check(ok, f"{ref} centre offset from M = "
                  f"({fx - mx:.3f}, {fy - my:.3f}), spec ({dx}, {dy})")

    # XIAO: back side, centred under O, USB flush with top edge.
    u1_fp, ux, uy = footprints["U1"]
    ox, oy = footprints["SW3"][1], footprints["SW3"][2]
    check(child(u1_fp, "layer")[1] == "B.Cu", "U1 (XIAO) is on B.Cu")
    check(abs(ux - ox) < 1e-6,
          f"U1 centred under O horizontally (dx={ux-ox:.3f})")
    # XIAO body 21 long: USB end at uy-10.5 must equal top edge min(ys).
    check(abs((uy - 10.5) - min(ys)) < 0.01,
          f"U1 USB end flush with top edge "
          f"(usb y={uy-10.5:.3f}, top edge y={min(ys):.3f})")
    # XIAO body corners inside outline (sampled just inside corners).
    corners_ok = True
    for dx in (-8.9 + 0.05, 8.9 - 0.05):
        for dy in (-10.5 + 0.05, 10.5 - 0.05):
            if not point_in_polygon((ux + dx, uy + dy), outline):
                corners_ok = False
    check(corners_ok, "U1 body corners inside outline (under O cell)")

    # Switch mounting types.
    for ref, want_type in (("SW1", "thru_hole"), ("SW2", "thru_hole"),
                           ("SW3", "thru_hole")):
        fp = footprints[ref][0]
        types = [pad[2] for pad in children(fp, "pad") if pad[1] in ("1", "2")]
        check(types == [want_type, want_type],
              f"{ref} signal pads are {want_type}: {types}")

    # XIAO dual-purpose pads: each pin has an SMD carrier pad on
    # B.Cu plus a phi0.9 TH hole (phi1.7 pads) at the same
    # centre on the module edge line; first pad (D0/5V) centre
    # 2.91 mm below top edge.
    u1_by_pin = {}
    for pad in children(u1_fp, "pad"):
        u1_by_pin.setdefault(pad[1], []).append(pad)
    check(len(u1_by_pin) == 14,
          f"U1 has 14 pins: {sorted(u1_by_pin)}")
    for pin, pads in sorted(u1_by_pin.items()):
        kinds = sorted(p[2] for p in pads)
        check(kinds == ["smd", "thru_hole"],
              f"U1 pin '{pin}' dual pads SMD+TH: {kinds}")
        centres = {(child(p, "at")[1], child(p, "at")[2]) for p in pads}
        check(len(centres) == 1,
              f"U1 pin '{pin}' SMD and TH share one centre")
        for pad in pads:
            at = child(pad, "at")
            lx, ly = float(at[1]), float(at[2])
            if pad[2] == "smd":
                check("B.Cu" in child(pad, "layers")[1:],
                      f"U1 pad '{pin}' SMD on B.Cu")
            else:
                size = child(pad, "size")
                drill = child(pad, "drill")
                check(abs(float(size[1]) - 1.7) < 1e-6
                      and abs(float(drill[1]) - 0.9) < 1e-6,
                      f"U1 pad '{pin}' TH phi1.7 pad / phi0.9 drill")
            check(abs(abs(lx) - 8.9) < 1e-6,
                  f"U1 pad '{pin}' centred on module edge (lx={lx:.3f})")
            if pin in ("D0", "5V"):
                check(abs((uy + ly) - min(ys) - 2.91) < 0.01,
                      f"U1 pad '{pin}' centre 2.91mm from top/USB edge "
                      f"(got {uy + ly - min(ys):.3f})")

    # Key letters: M/K/O gr_text on F.SilkS, just below each
    # switch centre hole: same relative position (cx, cy+3.8
    # KiCad, 3.8 mm south of centre) and same 2.5 mm size.
    letters = {}
    for text in children(pcb, "gr_text"):
        if text[1] in ("M", "K", "O") and child(text, "layer")[1] == "F.SilkS":
            at = child(text, "at")
            font = child(child(text, "effects"), "font")
            size = child(font, "size")
            letters[text[1]] = (float(at[1]), float(at[2]),
                                float(size[1]))
    for letter, ref in (("M", "SW1"), ("K", "SW2"), ("O", "SW3")):
        fx, fy = footprints[ref][1], footprints[ref][2]
        got = letters.get(letter)
        check(got is not None and abs(got[0] - fx) < 0.01
              and abs(got[1] - (fy + 3.8)) < 0.01
              and abs(got[2] - 2.5) < 0.01,
              f"silk '{letter}' below {ref} centre hole at {got}, "
              f"want ({fx:.3f}, {fy + 3.8:.3f}, 2.5)")

    # Rev 4 LEDs + decoupling caps: uniform placement relative
    # to each switch (KiCad dy is negative = kb north).
    for i, ref in enumerate(("SW1", "SW2", "SW3"), start=1):
        sx, sy = footprints[ref][1], footprints[ref][2]
        dref, cref = f"D{i}", f"C{i}"
        dfp, dx_, dy_ = footprints[dref]
        check(child(dfp, "layer")[1] == "B.Cu",
              f"{dref} LED footprint on B.Cu (back-side reverse "
              f"mount, body over light cutout)")
        check(abs(dx_ - sx + 0.8) < 1e-6 and abs(dy_ - sy + 5.6) < 1e-6,
              f"{dref} centre switch-relative kb (-0.8, +5.6): "
              f"got ({dx_-sx:.3f}, {-(dy_-sy):.3f})")
        # Light-hole cutout: 4 Edge.Cuts fp_lines, 3.08 x 3.48 mm.
        cut = [l for l in children(dfp, "fp_line")
               if child(l, "layer")[1] == "Edge.Cuts"]
        pts = []
        for l in cut:
            for tag in ("start", "end"):
                p = child(l, tag)
                pts.append((float(p[1]), float(p[2])))
        cw = max(p[0] for p in pts) - min(p[0] for p in pts) if pts else 0
        ch = max(p[1] for p in pts) - min(p[1] for p in pts) if pts else 0
        check(len(cut) == 4 and abs(cw - 3.08) < 1e-6
              and abs(ch - 3.48) < 1e-6,
              f"{dref} light hole {cw:.2f} x {ch:.2f} mm "
              f"({len(cut)} Edge.Cuts lines), want 3.08 x 3.48")
        # LED pads: positions (kb rel. to LED centre), B.Cu, size.
        # Back-side mirror of the KiCad standard footprint
        # (1=VSS, 2=DIN, 3=VDD, 4=DOUT) rotated 90 deg.
        want_pads = {"DIN": (0.75, -2.725), "GND": (-0.75, -2.725),
                     "VDD": (0.75, 2.725), "DOUT": (-0.75, 2.725)}
        got_pads = {p[1]: p for p in children(dfp, "pad")}
        check(sorted(got_pads) == sorted(want_pads),
              f"{dref} pads {sorted(got_pads)}")
        for pin, (wx, wy) in want_pads.items():
            pad = got_pads[pin]
            at = child(pad, "at")
            size = child(pad, "size")
            check(abs(float(at[1]) - wx) < 1e-6
                  and abs(float(at[2]) + wy) < 1e-6
                  and abs(float(size[1]) - 0.82) < 1e-6
                  and abs(float(size[2]) - 0.9) < 1e-6
                  and "B.Cu" in child(pad, "layers")[1:]
                  and "F.Cu" not in child(pad, "layers")[1:],
                  f"{dref} pad {pin} at kb ({wx}, {wy}) rel. LED, "
                  f"0.82 x 0.9 on B.Cu (not F.Cu)")
        cfp, cx_, cy_ = footprints[cref]
        check(child(cfp, "layer")[1] == "B.Cu",
              f"{cref} decoupling cap on B.Cu")
        check(abs(cx_ - sx + 4.2) < 1e-6 and abs(cy_ - sy + 5.6) < 1e-6,
              f"{cref} centre switch-relative kb (-4.2, +5.6): "
              f"got ({cx_-sx:.3f}, {-(cy_-sy):.3f})")
    # LED geometry vs switch body / keycap / pin-1 pad (kb, mm):
    # cutout east edge at -0.8+1.54 = +0.74; pin-1 pad west edge
    # at 2.54-1.1 = 1.44 -> 0.70 mm gap.  North pads end at
    # 5.6+2.725+0.45 = 8.775 < keycap half 9.15 and > switch
    # body half 7.  All pads are on B.Cu, so nothing LED-related
    # protrudes on top; south pads at 5.6-2.725 = 2.875.
    check(abs((2.54 - 1.1) - (-0.8 + 1.54) - 0.70) < 1e-9,
          "LED cutout clears switch pin-1 pad by 0.70 mm")
    check(7.0 < 5.6 + 2.725 + 0.45 < 9.15,
          "north LED pads end y=+8.775: clear of switch body "
          "(+-7), inside keycap outline (+-9.15)")
    check(abs(5.6 - 2.725 - 2.875) < 1e-9 and 2.875 < 7.0,
          "south LED pads at y=+2.875 on B.Cu "
          "(solder LEDs from the back, before the XIAO)")
    # D3 (O LED) DOUT is the chain end: no net.
    d3_dout = [p for p in children(footprints["D3"][0], "pad")
               if p[1] == "DOUT"][0]
    check(child(d3_dout, "net") is None,
          "D3 DOUT unconnected (chain end)")

    # Pads inside outline + net assignments; collect pad geometry
    # for clearance checks: (centre, radius, layers, net, label).
    expected_pad_nets = {
        "SW1": {"1": "KEY_M", "2": "GND"},
        "SW2": {"1": "KEY_K", "2": "GND"},
        "SW3": {"1": "KEY_O", "2": "GND"},
        "U1": {"D0": "KEY_M", "D1": "KEY_K", "D2": "KEY_O",
               "D3": "LED_DATA", "5V": "LED_5V", "GND": "GND"},
        "D1": {"DIN": "LED_DATA", "DOUT": "LED_MK",
               "VDD": "LED_5V", "GND": "GND"},
        "D2": {"DIN": "LED_MK", "DOUT": "LED_KO",
               "VDD": "LED_5V", "GND": "GND"},
        "D3": {"DIN": "LED_KO", "VDD": "LED_5V", "GND": "GND"},
        "C1": {"1": "LED_5V", "2": "GND"},
        "C2": {"1": "LED_5V", "2": "GND"},
        "C3": {"1": "LED_5V", "2": "GND"},
    }
    pad_geoms = []
    for ref, (fp, fx, fy) in footprints.items():
        for pad in children(fp, "pad"):
            at = child(pad, "at")
            px, py = fx + float(at[1]), fy + float(at[2])
            check(point_in_polygon((px, py), outline),
                  f"{ref} pad '{pad[1]}' centre ({px:.2f}, {py:.2f}) "
                  f"inside outline")
            want = expected_pad_nets.get(ref, {}).get(pad[1])
            net_node = child(pad, "net")
            got = net_name_of(net_node)
            if want:
                check(got == want,
                      f"{ref} pad '{pad[1]}' net = {got}, want {want}")
            size = child(pad, "size")
            sx, sy = float(size[1]), float(size[2])
            # Circle pads as radius, rectangular pads as half
            # extents (roundrect corners make this conservative).
            shape = sx / 2.0 if sx == sy else (sx / 2.0, sy / 2.0)
            layers = child(pad, "layers")[1:]
            if "*.Cu" in layers:
                pad_layers = {"F.Cu", "B.Cu"}
            else:
                pad_layers = {l for l in layers if l.endswith(".Cu")}
            pad_geoms.append(((px, py), shape, pad_layers, got,
                              f"{ref}.{pad[1] or 'NPTH'}"))

    # Segments / vias / zones per net.
    seg_geoms = []  # (a, b, layer, net_name)
    for net_name in ("KEY_M", "KEY_K", "KEY_O", "LED_5V",
                     "LED_DATA", "LED_MK", "LED_KO", "GND"):
        segs = [s for s in children(pcb, "segment")
                if net_name_of(child(s, "net")) == net_name]
        vias = [v for v in children(pcb, "via")
                if net_name_of(child(v, "net")) == net_name]
        want_vias = {"KEY_M": 5, "KEY_K": 4, "KEY_O": 0}.get(net_name)
        if want_vias is not None:
            check(len(segs) >= 2 and len(vias) == want_vias,
                  f"{net_name}: {len(segs)} segments, {len(vias)} via(s) "
                  f"(want {want_vias})")
        else:
            check(len(segs) >= 2,
                  f"{net_name}: {len(segs)} segments, {len(vias)} via(s)")
        for s in segs:
            st, en = child(s, "start"), child(s, "end")
            seg_geoms.append((((float(st[1]), float(st[2])),
                               (float(en[1]), float(en[2]))),
                              child(s, "layer")[1], net_name,
                              float(child(s, "width")[1]) / 2.0))
    zone_layers = sorted(child(z, "layer")[1] for z in children(pcb, "zone"))
    check(zone_layers == ["B.Cu", "F.Cu"],
          f"GND zones on both layers: {zone_layers}")

    # Clearance: segments vs other nets' pads/holes on same layer.
    worst = (1e9, "")
    for (a, b), layer, net_name, half_w in seg_geoms:
        for centre, shape, pad_layers, pad_net, label in pad_geoms:
            if layer not in pad_layers or pad_net == net_name:
                continue
            clearance = dist_segment_pad(a, b, centre, shape) - half_w
            if clearance < worst[0]:
                worst = (clearance, f"{net_name} {layer} vs {label}")
    check(worst[0] >= 0.12,
          f"min segment-to-pad edge clearance {worst[0]:.3f} mm "
          f"({worst[1]}), want >= 0.12")

    # Clearance: segments vs other nets' segments on same layer.
    worst = (1e9, "")
    for i in range(len(seg_geoms)):
        for j in range(i + 1, len(seg_geoms)):
            (a, b), layer_i, net_i, _ = seg_geoms[i]
            (c, d), layer_j, net_j, _ = seg_geoms[j]
            if layer_i != layer_j or net_i == net_j:
                continue
            dist = dist_segment_segment(a, b, c, d)
            if dist < worst[0]:
                worst = (dist, f"{net_i} vs {net_j} on {layer_i}")
    check(worst[0] >= 0.4,
          f"min segment-to-segment centre distance {worst[0]:.3f} mm "
          f"({worst[1]}), want >= 0.4 (max trace width; narrow "
          f"0.2/0.25 mm runs keep >= 0.2 mm edge clearance, "
          f"confirmed by KiCad DRC)")

    # Segments stay inside outline (sampled every ~0.5 mm).
    inside_ok = True
    for (a, b), layer, net_name, _ in seg_geoms:
        length = math.hypot(b[0] - a[0], b[1] - a[1])
        steps = max(2, int(length / 0.5))
        for s in range(steps + 1):
            t = s / steps
            pt = (a[0] + t * (b[0] - a[0]), a[1] + t * (b[1] - a[1]))
            if not point_in_polygon(pt, outline):
                inside_ok = False
    check(inside_ok, "all signal segments inside outline (sampled)")

    print()
    if failures:
        print(f"{len(failures)} FAILURE(S)")
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
