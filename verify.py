#!/usr/bin/env python3
"""Verify momoko-mko.kicad_pcb (and basic .kicad_sch sanity).

Checks:
1. Both files parse as balanced S-expressions.
2. Switch footprint centres match the spec stagger exactly
   (M origin; K +9.525/-19.05; O +23.813/-38.10 in KiCad coords).
3. Edge.Cuts outline forms a single closed polygon.
4. Every footprint pad centre lies inside the outline.
5. Net assignments: each switch pad 1 -> KEY_<letter>, pad 2 -> GND;
   XIAO D0/D1/D2 -> KEY_M/KEY_K/KEY_O, XIAO GND -> GND.
6. Each KEY_* net has B.Cu segments and exactly one via;
   GND zones exist on F.Cu and B.Cu.
"""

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

    nets = {int(n[1]): n[2] for n in children(pcb, "net")}
    check(nets.get(1) == "GND", f"net 1 is GND ({nets})")

    # Outline: chain Edge.Cuts gr_lines into a closed polygon.
    edges = []
    for line in children(pcb, "gr_line"):
        layer = child(line, "layer")[1]
        if layer != "Edge.Cuts":
            continue
        start = child(line, "start")
        end = child(line, "end")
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

    # Pads inside outline + net assignments.
    expected_pad_nets = {
        "SW1": {"1": "KEY_M", "2": "GND"},
        "SW2": {"1": "KEY_K", "2": "GND"},
        "SW3": {"1": "KEY_O", "2": "GND"},
        "U1": {"D0": "KEY_M", "D1": "KEY_K", "D2": "KEY_O", "GND": "GND"},
    }
    for ref, (fp, fx, fy) in footprints.items():
        for pad in children(fp, "pad"):
            at = child(pad, "at")
            px, py = fx + float(at[1]), fy + float(at[2])
            check(point_in_polygon((px, py), outline),
                  f"{ref} pad '{pad[1]}' centre ({px:.2f}, {py:.2f}) "
                  f"inside outline")
            want = expected_pad_nets.get(ref, {}).get(pad[1])
            if want:
                net_node = child(pad, "net")
                got = net_node[2] if net_node else None
                check(got == want,
                      f"{ref} pad '{pad[1]}' net = {got}, want {want}")

    # Traces / vias / zones per net.
    for net_name in ("KEY_M", "KEY_K", "KEY_O"):
        nid = [k for k, v in nets.items() if v == net_name][0]
        segs = [s for s in children(pcb, "segment")
                if int(child(s, "net")[1]) == nid]
        vias = [v for v in children(pcb, "via")
                if int(child(v, "net")[1]) == nid]
        check(len(segs) >= 3 and len(vias) == 1,
              f"{net_name}: {len(segs)} B.Cu segments, {len(vias)} via(s)")
    zone_layers = sorted(child(z, "layer")[1] for z in children(pcb, "zone"))
    check(zone_layers == ["B.Cu", "F.Cu"],
          f"GND zones on both layers: {zone_layers}")

    print()
    if failures:
        print(f"{len(failures)} FAILURE(S)")
        return 1
    print("ALL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
