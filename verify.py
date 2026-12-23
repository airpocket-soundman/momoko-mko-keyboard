#!/usr/bin/env python3
"""Verify momoko-mko.kicad_pcb rev 5 (and that the schematic parses).

DRC only knows copper rules, so this script checks what DRC cannot:
that the board fits the real parts.  The PART_* constants below come
from datasheets, NOT from generate.py -- do not "fix" a failure by
copying the generator's number here.  (Rev 4 passed because the checks
repeated the generator's own mistakes.)

Also checked: key stagger, outline, net assignment, routing clearances.
Works on generator output and on the file as re-saved by KiCad.
"""

import math
import os
import sys

# Seeed "XIAO Series Package and PCB Design": through-hole footprint.
PART_XIAO_ROW = 15.24        # header hole rows, centre to centre
PART_XIAO_PITCH = 2.54
PART_XIAO_DRILL = 1.0
PART_XIAO_BODY = (17.8, 21.0)
# XIAO pinout seen from the component side, USB up.
PART_XIAO_LEFT = ["D0", "D1", "D2", "D3", "D4", "D5", "D6"]
PART_XIAO_RIGHT = ["5V", "GND", "3V3", "D10", "D9", "D8", "D7"]
# MX switch: contacts and LED window on opposite sides (KiCad y down).
PART_MX_PINS = {(2.54, -5.08), (-3.81, -2.54)}
PART_MX_LED = (0.0, 5.08)
PART_MX_BODY = 14.0
# OPSCO SK6812MINI-E datasheet: lead order clockwise from the light side,
# body, and how far the leads reach from the centre.
PART_LED_CLOCKWISE = ["VDD", "DIN", "GND", "DOUT"]
PART_LED_BODY = (3.2, 2.8)
PART_LED_LEAD_REACH = 5.88 / 2
PART_M2_HEAD_R = 1.9
PART_CAP_AREA = (1.8, 4.45)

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

    with open(os.path.join(HERE, "momoko-mko.kicad_pcb"), encoding="utf-8") as f:
        pcb = parse(f.read())
    with open(os.path.join(HERE, "momoko-mko.kicad_sch"), encoding="utf-8") as f:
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
                                 "D4", "J1", "J2", "MH_KO", "MH_MK",
                                 "SW1", "SW2", "SW3", "SW4", "U1"],
          f"footprints present: {sorted(footprints)}")
    # Mounting holes: NPTH, and an M2 screw head fits on both sides.
    def gap_to_box(px, py, cx, cy, w, h):
        return math.hypot(max(0, abs(px - cx) - w / 2),
                          max(0, abs(py - cy) - h / 2))

    for mh in ("MH_MK", "MH_KO"):
        fp, hx, hy = footprints[mh]
        pads = children(fp, "pad")
        check(len(pads) == 1 and pads[0][2] == "np_thru_hole"
              and child(pads[0], "net") is None,
              f"{mh} is a single NPTH pad with no net")
        gaps = {sw: gap_to_box(hx, hy, *footprints[sw][1:],
                               PART_MX_BODY, PART_MX_BODY)
                for sw in ("SW1", "SW2", "SW3")}
        gaps["XIAO"] = gap_to_box(hx, hy, *footprints["U1"][1:],
                                  *PART_XIAO_BODY)
        for cap in ("C1", "C2", "C3"):  # 1206 with hand-solder pads
            gaps[cap] = gap_to_box(hx, hy, *footprints[cap][1:],
                                   *PART_CAP_AREA)
        near = min(gaps, key=gaps.get)
        check(gaps[near] >= PART_M2_HEAD_R,
              f"{mh} screw head r={PART_M2_HEAD_R} clears {near} "
              f"({gaps[near]:.2f} mm from hole centre)")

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

    # Switches: pins where a real MX switch has them.
    for ref in ("SW1", "SW2", "SW3"):
        pads = [p for p in children(footprints[ref][0], "pad")
                if p[1] in ("1", "2")]
        got = {(float(child(p, "at")[1]), float(child(p, "at")[2]))
               for p in pads}
        check(got == PART_MX_PINS and all(p[2] == "thru_hole" for p in pads),
              f"{ref} contact pins at MX positions, through-hole")

    # XIAO header holes.  The module sits on the back, component side
    # out, so the component-side LEFT column is at +x seen from the top.
    u1 = {}
    for pad in children(u1_fp, "pad"):
        check(pad[1] not in u1, f"U1 pin {pad[1]} has exactly one pad")
        u1[pad[1]] = pad
    check(sorted(u1) == sorted(PART_XIAO_LEFT + PART_XIAO_RIGHT),
          f"U1 pins: {sorted(u1)}")
    for column, side in ((PART_XIAO_LEFT, 1), (PART_XIAO_RIGHT, -1)):
        y0 = float(child(u1[column[0]], "at")[2])
        for i, pin in enumerate(column):
            at = child(u1[pin], "at")
            check(abs(float(at[1]) - side * PART_XIAO_ROW / 2) < 1e-3
                  and abs(float(at[2]) - y0 - i * PART_XIAO_PITCH) < 1e-3
                  and float(child(u1[pin], "drill")[1])
                  >= PART_XIAO_DRILL - 1e-6,
                  f"U1 {pin} hole fits the module's header pin "
                  f"(x={float(at[1]):.3f})")
    # The first pin is 2.88 mm from the USB end on a 21 mm module.
    check(abs(float(child(u1["D0"], "at")[2]) + 3 * PART_XIAO_PITCH) < 0.1,
          "U1 rows centred along the module (within 0.1 mm)")

    # LEDs: under the switch's LED window, leads in datasheet order.
    for i, ref in enumerate(("SW1", "SW2", "SW3"), start=1):
        dref = f"D{i}"
        sx, sy = footprints[ref][1:]
        dfp, dx_, dy_ = footprints[dref]
        check(child(dfp, "layer")[1] == "B.Cu", f"{dref} on the back")
        off = math.hypot(dx_ - sx - PART_MX_LED[0], dy_ - sy - PART_MX_LED[1])
        check(off < 0.5, f"{dref} under the LED window of {ref} "
                         f"({off:.2f} mm off)")
        pts = [(float(child(l, t)[1]), float(child(l, t)[2]))
               for l in children(dfp, "fp_line")
               if child(l, "layer")[1] == "Edge.Cuts"
               for t in ("start", "end")]
        half = (max(p[0] for p in pts), max(p[1] for p in pts))
        check(half[0] * 2 >= PART_LED_BODY[0] + 0.2
              and half[1] * 2 >= PART_LED_BODY[1] + 0.2,
              f"{dref} body fits its cutout "
              f"({half[0]*2:.2f} x {half[1]*2:.2f})")
        hole_gap = abs(dy_ - sy) - half[1] - 3.9878 / 2
        check(hole_gap > 1.0, f"{dref} cutout {hole_gap:.2f} mm from the "
                              f"switch centre hole")
        pads = {p[1]: (float(child(p, "at")[1]), float(child(p, "at")[2]))
                for p in children(dfp, "pad")}
        # y is down, so increasing atan2 is clockwise seen from the top,
        # which is the side the light leaves.
        order = sorted(pads, key=lambda n: math.atan2(pads[n][1],
                                                      pads[n][0]))
        k = order.index("VDD")
        check(order[k:] + order[:k] == PART_LED_CLOCKWISE,
              f"{dref} leads clockwise from the light side: "
              f"{order[k:] + order[:k]}")
        reach = min(abs(p[0]) for p in pads.values()) + 1.3 / 2
        check(reach >= PART_LED_LEAD_REACH + 0.3
              and all("B.Cu" in child(p, "layers")[1:]
                      for p in children(dfp, "pad")),
              f"{dref} pads on B.Cu reach {reach:.2f} mm "
              f"(leads {PART_LED_LEAD_REACH:.2f})")

    # Battery: the parked third wire must stay isolated.
    j1 = {p[1]: p for p in children(footprints["J1"][0], "pad")}
    parked = net_name_of(child(j1["T"], "net"))
    users = [c for kind in ("segment", "via") for c in children(pcb, kind)
             if net_name_of(child(c, "net")) == parked]
    check(parked is None or (parked.startswith("unconnected-")
                             and not users),
          f"J1.T (spare battery wire) isolated: {parked}")

    # Pads inside outline + net assignments; collect pad geometry
    # for clearance checks: (centre, radius, layers, net, label).
    expected_pad_nets = {
        "SW1": {"1": "KEY_M", "2": "GND"},
        "SW2": {"1": "KEY_K", "2": "GND"},
        "SW3": {"1": "KEY_O", "2": "GND"},
        "U1": {"D0": "KEY_M", "D1": "KEY_K", "D2": "KEY_O",
               "D3": "LED_DATA", "5V": "LED_PWR", "GND": "GND"},
        "D1": {"DIN": "LED_DATA", "DOUT": "LED_MK",
               "VDD": "LED_VDD", "GND": "GND"},
        "D2": {"DIN": "LED_MK", "DOUT": "LED_KO",
               "VDD": "LED_VDD", "GND": "GND"},
        "D3": {"DIN": "LED_KO", "VDD": "LED_VDD", "GND": "GND"},
        "D4": {"A": "LED_PWR", "K": "LED_VDD"},
        "C1": {"1": "LED_VDD", "2": "GND"},
        "C2": {"1": "LED_VDD", "2": "GND"},
        "C3": {"1": "LED_VDD", "2": "GND"},
        "J1": {"+": "BAT_P", "-": "BAT_N"},
        "SW4": {"1": "BAT_P", "2": "BAT_SW"},
        "J2": {"+": "BAT_SW", "-": "BAT_N"},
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
            # Pad copper may be shifted relative to its hole.
            drill = child(pad, "drill")
            shift = child(drill, "offset") if drill else None
            if shift:
                px, py = px + float(shift[1]), py + float(shift[2])
            layers = child(pad, "layers")[1:]
            if "*.Cu" in layers:
                pad_layers = {"F.Cu", "B.Cu"}
            else:
                pad_layers = {l for l in layers if l.endswith(".Cu")}
            pad_geoms.append(((px, py), shape, pad_layers, got,
                              f"{ref}.{pad[1] or 'NPTH'}"))

    # Segments / vias / zones per net.
    seg_geoms = []  # (a, b, layer, net_name)
    for net_name in ("KEY_M", "KEY_K", "KEY_O", "LED_PWR", "LED_VDD",
                     "LED_DATA", "LED_MK", "LED_KO", "BAT_P", "BAT_N",
                     "BAT_SW", "GND"):
        segs = [s for s in children(pcb, "segment")
                if net_name_of(child(s, "net")) == net_name]
        check(len(segs) >= 1, f"{net_name}: {len(segs)} segments")
        for s in segs:
            st, en = child(s, "start"), child(s, "end")
            seg_geoms.append((((float(st[1]), float(st[2])),
                               (float(en[1]), float(en[2]))),
                              child(s, "layer")[1], net_name,
                              float(child(s, "width")[1]) / 2.0))
    zone_layers = sorted(child(z, "layer")[1] for z in children(pcb, "zone")
                         if child(z, "keepout") is None)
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
    check(worst[0] >= 0.2 - 1e-6,
          f"min segment-to-pad edge clearance {worst[0]:.3f} mm "
          f"({worst[1]}), want >= 0.2")

    # Clearance: segments vs other nets' segments on same layer.
    worst = (1e9, "")
    for i in range(len(seg_geoms)):
        for j in range(i + 1, len(seg_geoms)):
            (a, b), layer_i, net_i, half_i = seg_geoms[i]
            (c, d), layer_j, net_j, half_j = seg_geoms[j]
            if layer_i != layer_j or net_i == net_j:
                continue
            gap = dist_segment_segment(a, b, c, d) - half_i - half_j
            if gap < worst[0]:
                worst = (gap, f"{net_i} vs {net_j} on {layer_i}")
    check(worst[0] >= 0.2 - 1e-6,
          f"min segment-to-segment gap {worst[0]:.3f} mm "
          f"({worst[1]}), want >= 0.2")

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
