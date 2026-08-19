#!/usr/bin/env python3
"""Render an Appian process model node dump to SVG and report layout problems.

Input: the JSON returned by the Appian Dev MCP `listProcessModelNodes` tool —
either {"totalCount": N, "nodes": [...]} or a bare [...] list. Large MCP
responses spill to a .txt file; that file is directly usable here.

Usage:
    render_pm.py NODES_JSON [OUT_SVG]

Prints warnings to stdout (OVERLAP / THROUGH-NODE / LEFTWARD) and writes an
SVG approximation of the Modeler canvas.

CALIBRATION (draft): a node is treated as a NODE_W x NODE_H box anchored
top-left at its `coordinates`. Compare one real Modeler screenshot against the
SVG and adjust NODE_W / NODE_H / the anchor if boxes sit visibly off.

KNOWN LIMITATION: connectors are modeled as straight lines, but the Modeler
routes elbows (orthogonal segments), so THROUGH-NODE over-reports on branchy
models (a hand-built 44-node PM produced ~15 such flags). Treat THROUGH-NODE
as "inspect in the screenshot step", OVERLAP and LEFTWARD as reliable.
Improving this to elbow-aware routing is the top calibration TODO.
"""
import json
import sys

NODE_W, NODE_H = 110, 70
GATEWAYS = {"XOR", "OR", "AND", "Complex"}


def load_nodes(path):
    with open(path) as f:
        data = json.load(f)
    return data["nodes"] if isinstance(data, dict) else data


def node_name(n):
    name = n.get("name")
    if isinstance(name, dict):
        name = name.get("en_US") or next((v for v in name.values() if v), "")
    return name or n.get("typeName", "?")


def center(n):
    x, y = n["coordinates"]
    return x + NODE_W / 2, y + NODE_H / 2


def seg_hits_box(x1, y1, x2, y2, bx, by, samples=24):
    """Crude sampled segment-vs-box test (box anchored top-left at bx,by)."""
    for t in range(1, samples):
        px = x1 + (x2 - x1) * t / samples
        py = y1 + (y2 - y1) * t / samples
        if bx < px < bx + NODE_W and by < py < by + NODE_H:
            return True
    return False


def main():
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    path = sys.argv[1]
    out = sys.argv[2] if len(sys.argv) > 2 else path.rsplit(".", 1)[0] + ".svg"
    nodes = load_nodes(path)
    by_id = {n["id"]: n for n in nodes}
    warnings = []

    ids = list(by_id)
    for i, a in enumerate(ids):
        ax, ay = by_id[a]["coordinates"]
        for b in ids[i + 1:]:
            bx, by = by_id[b]["coordinates"]
            if abs(ax - bx) < NODE_W and abs(ay - by) < NODE_H:
                warnings.append(
                    f"OVERLAP: node {a} '{node_name(by_id[a])}' and node {b} "
                    f"'{node_name(by_id[b])}' at ({ax},{ay})/({bx},{by})"
                )

    arrows = []
    for n in nodes:
        x1, y1 = center(n)
        for c in n.get("connections") or []:
            t = c["targetNodeId"]
            if t not in by_id:
                warnings.append(f"DANGLING: node {n['id']} -> missing node {t}")
                continue
            x2, y2 = center(by_id[t])
            arrows.append((x1, y1, x2, y2, c.get("label") or ""))
            if x2 < x1 - NODE_W:
                warnings.append(
                    f"LEFTWARD: {n['id']} '{node_name(n)}' -> {t} "
                    f"'{node_name(by_id[t])}' (loop-back? route on its own band)"
                )
            for m, mn in by_id.items():
                if m in (n["id"], t):
                    continue
                mx, my = mn["coordinates"]
                if seg_hits_box(x1, y1, x2, y2, mx, my):
                    warnings.append(
                        f"THROUGH-NODE: connector {n['id']}->{t} passes "
                        f"through node {m} '{node_name(mn)}'"
                    )

    xs = [n["coordinates"][0] for n in nodes]
    ys = [n["coordinates"][1] for n in nodes]
    w, h = max(xs) + NODE_W + 60, max(ys) + NODE_H + 60
    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" font-family="sans-serif" font-size="10">',
        '<defs><marker id="a" markerWidth="8" markerHeight="8" refX="7" '
        'refY="3" orient="auto"><path d="M0,0 L7,3 L0,6 z"/></marker></defs>',
        f'<rect width="{w}" height="{h}" fill="#fafafa"/>',
    ]
    for x1, y1, x2, y2, label in arrows:
        svg.append(
            f'<line x1="{x1:.0f}" y1="{y1:.0f}" x2="{x2:.0f}" y2="{y2:.0f}" '
            'stroke="#666" marker-end="url(#a)"/>'
        )
        if label:
            svg.append(
                f'<text x="{(x1+x2)/2:.0f}" y="{(y1+y2)/2 - 4:.0f}" '
                f'fill="#06c">{label}</text>'
            )
    for n in nodes:
        x, y = n["coordinates"]
        tn = n.get("typeName", "")
        if tn in GATEWAYS:
            cx, cy = center(n)
            svg.append(
                f'<path d="M{cx:.0f},{y} L{x+NODE_W},{cy:.0f} '
                f'L{cx:.0f},{y+NODE_H} L{x},{cy:.0f} z" fill="#fff3cd" '
                'stroke="#b8860b"/>'
            )
        else:
            fill = "#d4edda" if tn in ("Start Node", "End Node") else "#e7f1ff"
            svg.append(
                f'<rect x="{x}" y="{y}" width="{NODE_W}" height="{NODE_H}" '
                f'rx="6" fill="{fill}" stroke="#456"/>'
            )
        svg.append(
            f'<text x="{x + 4}" y="{y + NODE_H + 12}">'
            f'{n["id"]}: {node_name(n)[:28]}</text>'
        )
    svg.append("</svg>")
    with open(out, "w") as f:
        f.write("\n".join(svg))

    print(f"SVG written: {out}  ({len(nodes)} nodes, {len(arrows)} connectors)")
    if warnings:
        print(f"\n{len(warnings)} layout warning(s):")
        for wmsg in warnings:
            print(f"  - {wmsg}")
        sys.exit(1)
    print("No layout warnings.")


if __name__ == "__main__":
    main()
