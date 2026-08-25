#!/usr/bin/env python3
"""Render an Appian process model node dump to SVG and lint the layout.

Input: JSON from the Appian Dev MCP `listProcessModelNodes` tool — either
{"totalCount": N, "nodes": [...]} or a bare [...] list. Large MCP responses
spill to a .txt file; that file is directly usable here.

Usage:
    render_pm.py NODES_JSON [OUT_SVG]

Exit 1 if any ERROR-level finding; INFO lines never fail the run.

GEOMETRY (measured against Process Modeler DOM, Appian 26.6, zoom 100%):
- A node's stored coordinate is the CENTER of its icon.
- Icon sizes: event (start/end) 28x28; gateway 34x34; activity 60x40.
- Name label: up to 120px wide, 37px tall, centered below the icon
  (label top = icon bottom + 4px). Effective footprint of a node is
  therefore ~120w, from y-iconH/2 to y+iconH/2+41.
- The Modeler snaps to a 28px grid ON OPEN: stored coordinates that are
  not multiples of 28 are silently moved (nearest multiple, ties round up),
  so off-grid coordinates drift from what you computed. Always place on
  multiples of 28. Standard pitch 140 = 5 cells; band gap 112 = 4 cells.

ROUTING MODEL (calibrated against Modeler renderings, 26.6):
- A connector is a straight line when source and target are axis-aligned,
  otherwise a single-corner orthogonal elbow.
- Exit side = the dominant axis toward the target (|dx| >= |dy| exits
  left/right; otherwise top/bottom). A horizontal exit runs
  horizontal-FIRST (corner at the target's x); a vertical exit runs
  vertical-first (corner at the source's x). The arrow lands on the side
  of the target facing the final leg.
- The router is NODE-BLIND: it will draw a flow straight underneath a
  node that sits in the corridor (verified: a gateway branch ran under an
  activity, making the arrow unreadable). Node placement is the only way
  to keep corridors clear.
- Each node side effectively hosts one anchor. When two flows want the
  same side, the Modeler bumps one to another side with an up-and-over
  dogleg you cannot predict. The lint flags the underlying conflict
  (FLOW-OVERLAP) instead of simulating the bump.
- Near-tie diagonals (|dx| close to |dy|) are UNPREDICTABLE: the router
  has been observed taking either L-route and even a Z-route (three
  segments with a mid-gap crossbar) that threaded through the straight
  corridor between two aligned nodes, entangling their flow. Prefer
  exact alignment (straight flows); a necessary diagonal should have one
  clearly dominant axis.

CHECKS
ERROR (exit 1):
  OVERLAP        effective node footprints collide
  OFF-GRID       coordinate not a multiple of 28 (Modeler will move it)
  STAIR-STEP     a run continues in the same direction but the next node
                 is offset a band/column — the connector doglegs mid-run
                 where the process does not turn. Keep nodes of a
                 same-direction run exactly aligned (straight flows);
                 corners belong only where the flow genuinely turns
  NODE-ON-FLOW   a node sits on another flow's corridor — the flow renders
                 underneath the node and its arrow direction is unreadable
  FLOW-OVERLAP   two flows share a line segment (also fired when two flows
                 fight for the same side of a node) — they render as one
                 line; which arrow belongs to which flow is ambiguous
  FLOW-CROSS     two flows cross — visual confusion about which is which
  GATEWAY-MERGE  gateway with >1 incoming flow (platform rule: gateways
                 split OR merge, never both — insert a Join script task)
  ORPHAN         non-start node with no incoming flow (an extra start node:
                 it will execute on every process start)
  DANGLING       connection to a node id that does not exist
INFO (reported, no exit code):
  TIGHT          same-band neighbors closer than the 140px pitch
                 (long names may collide; 112 is the observed minimum)
  SHARED-END     an End node collects 2+ flows and at least one needs a
                 corner — separate End nodes per terminal path are
                 preferred (a shared End invites corner routes that steal
                 corridors and overlap; Ends are cheap)
  AMBIG-DIAGONAL a corner flow with no clearly dominant axis — the
                 router's choice is unpredictable (either L, or a Z);
                 align the nodes or grow the dominant delta, then verify
                 the screenshot
"""
import json
import sys

GRID = 140            # standard column pitch (5 grid cells)
CELL = 28             # Modeler snap grid
LABEL_W = 120         # max label width, centered on icon center
LABEL_H = 41          # label height + gap below icon
ERROR_DX = 112        # same-band spacing below this = footprint collision
GATEWAY_TYPES = {"core.2", "core.3", "core.4", "core.5"}
EVENT_TYPES = {"core.0", "core.1"}


def icon_size(n):
    t = n.get("type", "")
    if t in EVENT_TYPES or t.startswith("event."):
        return 28, 28
    if t in GATEWAY_TYPES:
        return 34, 34
    return 60, 40


def footprint(n):
    """(x1, y1, x2, y2) of icon + label, coordinate = icon center."""
    x, y = n["coordinates"]
    w, h = icon_size(n)
    return (x - LABEL_W / 2, y - h / 2, x + LABEL_W / 2, y + h / 2 + LABEL_H)


def node_name(n):
    name = n.get("name")
    if isinstance(name, dict):
        name = name.get("en_US") or next((v for v in name.values() if v), "")
    return name or n.get("typeName", "?")


def boxes_intersect(a, b):
    return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]


def predict_route(src, dst):
    """Points of the Modeler's route, icon edge to icon edge (see
    ROUTING MODEL above). None if the nodes share a center."""
    (sx, sy), (tx, ty) = src["coordinates"], dst["coordinates"]
    sw, sh = icon_size(src)
    tw, th = icon_size(dst)
    dx, dy = tx - sx, ty - sy
    if dx == 0 and dy == 0:
        return None
    if dy == 0 or (dx != 0 and abs(dx) >= abs(dy)):   # exits left/right
        hs = 1 if dx > 0 else -1
        start = (sx + hs * sw / 2, sy)
        if dy == 0:
            return [start, (tx - hs * tw / 2, ty)]
        vs = 1 if dy > 0 else -1
        return [start, (tx, sy), (tx, ty - vs * th / 2)]
    vs = 1 if dy > 0 else -1                          # exits top/bottom
    start = (sx, sy + vs * sh / 2)
    if dx == 0:
        return [start, (tx, ty - vs * th / 2)]
    hs = 1 if dx > 0 else -1
    return [start, (sx, ty), (tx - hs * tw / 2, ty)]


def segments(route):
    return list(zip(route, route[1:]))


def seg_hits_box(p, q, box):
    """Axis-aligned segment vs box interior."""
    (x1, y1), (x2, y2) = p, q
    bx1, by1, bx2, by2 = box
    if y1 == y2:
        return by1 < y1 < by2 and min(x1, x2) < bx2 and max(x1, x2) > bx1
    if x1 == x2:
        return bx1 < x1 < bx2 and min(y1, y2) < by2 and max(y1, y2) > by1
    return False


def seg_overlap(a, b):
    """Collinear shared length of two axis-aligned segments (0 if none)."""
    (ax1, ay1), (ax2, ay2) = a
    (bx1, by1), (bx2, by2) = b
    if ay1 == ay2 and by1 == by2 and ay1 == by1:      # both horizontal
        lo = max(min(ax1, ax2), min(bx1, bx2))
        hi = min(max(ax1, ax2), max(bx1, bx2))
        return max(0, hi - lo)
    if ax1 == ax2 and bx1 == bx2 and ax1 == bx1:      # both vertical
        lo = max(min(ay1, ay2), min(by1, by2))
        hi = min(max(ay1, ay2), max(by1, by2))
        return max(0, hi - lo)
    return 0


def seg_cross(a, b):
    """True if a horizontal and a vertical segment properly cross."""
    (ax1, ay1), (ax2, ay2) = a
    (bx1, by1), (bx2, by2) = b
    if ay1 == ay2 and bx1 == bx2:                     # a horiz, b vert
        return (min(ax1, ax2) < bx1 < max(ax1, ax2)
                and min(by1, by2) < ay1 < max(by1, by2))
    if ax1 == ax2 and by1 == by2:                     # a vert, b horiz
        return seg_cross(b, a)
    return False


def load_nodes(path):
    with open(path) as f:
        data = json.load(f)
    return data["nodes"] if isinstance(data, dict) else data


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    path = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else path.rsplit(".", 1)[0] + ".svg"
    nodes = load_nodes(path)
    by_id = {n["id"]: n for n in nodes}
    errors, infos = [], []

    incoming = {n["id"]: 0 for n in nodes}
    arrows = []           # (src, dst, label, route)
    for n in nodes:
        for c in n.get("connections") or []:
            t = c["targetNodeId"]
            if t not in by_id:
                errors.append(f"DANGLING: node {n['id']} -> missing node {t}")
                continue
            incoming[t] += 1
            route = predict_route(n, by_id[t])
            arrows.append((n, by_id[t], c.get("label") or "", route))

    for n in nodes:
        x, y = n["coordinates"]
        if x % CELL or y % CELL:
            sx = CELL * int(x / CELL + 0.5)  # nearest cell, ties round up
            sy = CELL * int(y / CELL + 0.5)
            errors.append(
                f"OFF-GRID: node {n['id']} '{node_name(n)}' at ({x},{y}) — "
                f"not on the 28px grid; the Modeler will move it to ({sx},{sy})"
            )
        if n.get("type") in GATEWAY_TYPES and incoming[n["id"]] > 1:
            errors.append(
                f"GATEWAY-MERGE: gateway {n['id']} '{node_name(n)}' has "
                f"{incoming[n['id']]} incoming flows — insert a Join script "
                f"task in front of it (gateways cannot merge)"
            )
        if n.get("type") != "core.0" and incoming[n["id"]] == 0:
            errors.append(
                f"ORPHAN: node {n['id']} '{node_name(n)}' has no incoming "
                f"flow — it is an extra start node and WILL run on every start"
            )

    ids = sorted(by_id)
    for i, a in enumerate(ids):
        for b in ids[i + 1:]:
            na, nb = by_id[a], by_id[b]
            if boxes_intersect(footprint(na), footprint(nb)):
                (ax, ay), (bx, by) = na["coordinates"], nb["coordinates"]
                if ay == by and ERROR_DX <= abs(ax - bx) < GRID:
                    infos.append(
                        f"TIGHT: nodes {a} '{node_name(na)}' and {b} "
                        f"'{node_name(nb)}' are {abs(ax-bx)}px apart on one "
                        f"band (standard pitch {GRID}; labels may touch)"
                    )
                else:
                    errors.append(
                        f"OVERLAP: node {a} '{node_name(na)}' and node {b} "
                        f"'{node_name(nb)}' at ({ax},{ay})/({bx},{by})"
                    )

    bad_flows = set()     # arrow indices to draw in red

    for idx, (src, dst, _label, route) in enumerate(arrows):
        if route is None:
            continue
        for m in nodes:
            if m["id"] in (src["id"], dst["id"]):
                continue
            if any(seg_hits_box(p, q, footprint(m)) for p, q in segments(route)):
                bad_flows.add(idx)
                errors.append(
                    f"NODE-ON-FLOW: node {m['id']} '{node_name(m)}' sits on "
                    f"the corridor of flow {src['id']}->{dst['id']} — the "
                    f"flow renders underneath it and cannot be followed. "
                    f"Move node {m['id']} or the flow's endpoints to another "
                    f"column/band"
                )

    def seg_dir(p, q):
        (x1, y1), (x2, y2) = p, q
        return ((x2 > x1) - (x2 < x1), (y2 > y1) - (y2 < y1))

    straight_in = {}      # node id -> directions of straight incoming flows
    for src, dst, _l, route in arrows:
        if route and len(route) == 2:
            straight_in.setdefault(dst["id"], set()).add(seg_dir(*route))

    for idx, (src, dst, _l, route) in enumerate(arrows):
        if route is None or len(route) == 2:
            continue
        (sx, sy), (tx, ty) = src["coordinates"], dst["coordinates"]
        if seg_dir(route[0], route[1]) in straight_in.get(src["id"], ()):
            bad_flows.add(idx)
            errors.append(
                f"STAIR-STEP: the run through node {src['id']} "
                f"'{node_name(src)}' continues in the same direction but "
                f"node {dst['id']} '{node_name(dst)}' is offset "
                f"({tx - sx:+},{ty - sy:+}) — keep same-direction runs "
                f"exactly aligned (straight flows); put turns at nodes, "
                f"never mid-run"
            )
        dx, dy = abs(tx - sx), abs(ty - sy)
        if dx and dy and max(dx, dy) < 1.5 * min(dx, dy):
            infos.append(
                f"AMBIG-DIAGONAL: flow {src['id']}->{dst['id']} has no "
                f"clearly dominant axis ({dx}x{dy}) — the router may take "
                f"either L-route or a Z; prefer aligning the nodes, and "
                f"verify the screenshot"
            )

    for n in nodes:
        if n.get("type") != "core.1":
            continue
        inc = [a for a in arrows if a[1]["id"] == n["id"] and a[3]]
        corners = sum(1 for a in inc if len(a[3]) > 2)
        if len(inc) > 1 and corners:
            infos.append(
                f"SHARED-END: End node {n['id']} collects {len(inc)} flows "
                f"({corners} via corners) — separate End nodes per terminal "
                f"path are preferred; an End directly in line with its "
                f"final node beats a shared one"
            )

    for i in range(len(arrows)):
        for j in range(i + 1, len(arrows)):
            si, di, _li, ri = arrows[i]
            sj, dj, _lj, rj = arrows[j]
            if ri is None or rj is None:
                continue
            fi = f"{si['id']}->{di['id']}"
            fj = f"{sj['id']}->{dj['id']}"
            shared = {si["id"], di["id"]} & {sj["id"], dj["id"]}
            for sa in segments(ri):
                for sb in segments(rj):
                    if seg_overlap(sa, sb) > 2:
                        bad_flows.update((i, j))
                        hint = (
                            f" — flows {fi} and {fj} fight for the same side "
                            f"of node {shared.pop()}; give every flow its own "
                            f"side (happy path right, one branch below, one "
                            f"above)" if shared else
                            " — re-place nodes so each flow has its own "
                            "corridor"
                        )
                        errors.append(
                            f"FLOW-OVERLAP: flows {fi} and {fj} share a line "
                            f"segment; they render as one line and the arrows "
                            f"are ambiguous{hint}"
                        )
                    elif seg_cross(sa, sb):
                        bad_flows.update((i, j))
                        errors.append(
                            f"FLOW-CROSS: flows {fi} and {fj} cross — move "
                            f"nodes (add a band or column) until no flow "
                            f"crosses another"
                        )

    xs = [n["coordinates"][0] for n in nodes]
    ys = [n["coordinates"][1] for n in nodes]
    ox, oy = min(xs) - 100, min(ys) - 80
    w, h = max(xs) - ox + 130, max(ys) - oy + 110
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="{ox} {oy} {w} {h}" font-family="sans-serif" font-size="11">',
        '<defs>'
        '<marker id="a" markerWidth="8" markerHeight="8" refX="7" refY="3" '
        'orient="auto"><path d="M0,0 L7,3 L0,6 z"/></marker>'
        '<marker id="ared" markerWidth="8" markerHeight="8" refX="7" refY="3" '
        'orient="auto"><path d="M0,0 L7,3 L0,6 z" fill="#c00"/></marker>'
        '</defs>',
        f'<rect x="{ox}" y="{oy}" width="{w}" height="{h}" fill="#fafafa"/>',
    ]
    for idx, (src, dst, label, route) in enumerate(arrows):
        if route is None:
            continue
        color, marker = ("#c00", "ared") if idx in bad_flows else ("#666", "a")
        pts = " ".join(f"{x},{y}" for x, y in route)
        svg.append(
            f'<polyline points="{pts}" fill="none" stroke="{color}" '
            f'marker-end="url(#{marker})"/>'
        )
        if label:
            (lx1, ly1), (lx2, ly2) = max(
                segments(route),
                key=lambda s: abs(s[1][0] - s[0][0]) + abs(s[1][1] - s[0][1]),
            )
            lx, ly = (lx1 + lx2) / 2, (ly1 + ly2) / 2 - 6
            svg.append(f'<text x="{lx}" y="{ly}" fill="#06c" '
                       f'text-anchor="middle">{label}</text>')
    for n in nodes:
        x, y = n["coordinates"]
        iw, ih = icon_size(n)
        t = n.get("type", "")
        if t in GATEWAY_TYPES:
            svg.append(
                f'<path d="M{x},{y - ih/2} L{x + iw/2},{y} L{x},{y + ih/2} '
                f'L{x - iw/2},{y} z" fill="#fff3cd" stroke="#b8860b"/>'
            )
        elif t in EVENT_TYPES or t.startswith("event."):
            svg.append(
                f'<circle cx="{x}" cy="{y}" r="{iw/2}" fill="#d4edda" '
                'stroke="#456" stroke-width="2"/>'
            )
        else:
            svg.append(
                f'<rect x="{x - iw/2}" y="{y - ih/2}" width="{iw}" '
                f'height="{ih}" rx="5" fill="#e7f1ff" stroke="#456"/>'
            )
        svg.append(
            f'<text x="{x}" y="{y + ih/2 + 13}" text-anchor="middle">'
            f'{n["id"]}: {node_name(n)[:24]}</text>'
        )
    svg.append("</svg>")
    with open(out, "w") as f:
        f.write("\n".join(svg))

    print(f"SVG written: {out}  ({len(nodes)} nodes, {len(arrows)} connectors)")
    for msg in infos:
        print(f"  INFO {msg}")
    if errors:
        print(f"\n{len(errors)} layout error(s):")
        for msg in errors:
            print(f"  - {msg}")
        sys.exit(1)
    print("No layout errors.")


if __name__ == "__main__":
    main()
