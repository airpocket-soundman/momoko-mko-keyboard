#!/usr/bin/env python3
"""Verify momoko-mko.kicad_pcb rev 2 (and basic .kicad_sch sanity).

Checks:
1. Both files parse as balanced S-expressions.
2. Switch footprint centres match the spec stagger exactly
   (M origin; K +9.525/-19.05; O +23.813/-38.10 in KiCad coords).
3. Edge.Cuts outline is one closed polygon, is the pure staircase
   (12 vertices, bounding box 45.863 x 60.150 mm, no tab: the
   top row spans only the O cell width + margins).
4. XIAO footprint is on B.Cu, centred under the O switch, body
   within the board outline, USB end flush with the top edge.
5. O switch pads are through-hole; M/K socket pads are SMD on B.Cu.
6. Every footprint pad centre lies inside the outline.
7. Net assignments: switch pad 1 -> KEY_<letter>, pad 2 -> GND;
   XIAO D0/D1/D2 -> KEY_M/KEY_K/KEY_O, XIAO GND -> GND.
8. Each KEY_* net has segments; via counts M=1, K=1, O=0;
   GND zones exist on F.Cu and B.Cu.
9. Clearance: every signal segment keeps >= 0.12 mm edge clearance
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
    check(sorted(footprints) == ["SW1", "SW2", "SW3", "U1"],
          f"footprints present: {sorted(footprints)}")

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
    for ref, want_type in (("SW1", "smd"), ("SW2", "smd"),
                           ("SW3", "thru_hole")):
        fp = footprints[ref][0]
        types = [pad[2] for pad in children(fp, "pad") if pad[1] in ("1", "2")]
        check(types == [want_type, want_type],
              f"{ref} signal pads are {want_type}: {types}")

    # Pads inside outline + net assignments; collect pad geometry
    # for clearance checks: (centre, radius, layers, net, label).
    expected_pad_nets = {
        "SW1": {"1": "KEY_M", "2": "GND"},
        "SW2": {"1": "KEY_K", "2": "GND"},
        "SW3": {"1": "KEY_O", "2": "GND"},
        "U1": {"D0": "KEY_M", "D1": "KEY_K", "D2": "KEY_O", "GND": "GND"},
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
            radius = max(float(size[1]), float(size[2])) / 2.0
            layers = child(pad, "layers")[1:]
            if "*.Cu" in layers:
                pad_layers = {"F.Cu", "B.Cu"}
            else:
                pad_layers = {l for l in layers if l.endswith(".Cu")}
            pad_geoms.append(((px, py), radius, pad_layers, got,
                              f"{ref}.{pad[1] or 'NPTH'}"))

    # Segments / vias / zones per net.
    seg_geoms = []  # (a, b, layer, net_name)
    for net_name in ("KEY_M", "KEY_K", "KEY_O"):
        segs = [s for s in children(pcb, "segment")
                if net_name_of(child(s, "net")) == net_name]
        vias = [v for v in children(pcb, "via")
                if net_name_of(child(v, "net")) == net_name]
        want_vias = {"KEY_M": 1, "KEY_K": 1, "KEY_O": 0}[net_name]
        check(len(segs) >= 2 and len(vias) == want_vias,
              f"{net_name}: {len(segs)} segments, {len(vias)} via(s) "
              f"(want {want_vias})")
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
        for centre, radius, pad_layers, pad_net, label in pad_geoms:
            if layer not in pad_layers or pad_net == net_name:
                continue
            clearance = (dist_point_segment(centre, a, b)
                         - radius - half_w)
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
          f"({worst[1]}), want >= 0.4 (trace width)")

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
