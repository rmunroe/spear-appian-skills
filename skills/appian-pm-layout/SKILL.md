---
name: appian-pm-layout
description: Use when creating or editing Appian process models headlessly (MCP/LCP-API) — before choosing any node coordinates, and whenever a model's canvas layout has not been visually verified (overlapping nodes, crossing or backtracking connectors, a messy Process Modeler view).
---

# Appian Process Model Layout

> **STATUS: DRAFT — untested.** Baseline failure is documented (blind coordinate placement produced overlapping nodes and arbitrary spacing on HomeDev, 2026-08-17/18: an End node placed on top of an XOR, loop-backs crossing the main flow). The GREEN/REFACTOR test loop has not run yet — see *Testing plan* at the bottom before trusting or editing this skill.

## Overview

Headless PM building gives no visual feedback: the API accepts any coordinates, and the Process Modeler is where humans will actually read the model. **Layout is part of the deliverable.** The fix is a three-part discipline: *place by convention, verify visually, fix by coordinates only.*

## When to use

- Before the first `createProcessModelNode` call on any model — read the conventions first.
- After any batch of node adds/moves — run the verification loop before declaring done.
- When inserting nodes into an **existing** model (highest mess risk — match its established grid).

Not for: interface layout (different world), or models a human is actively editing in the Modeler (locks — see cautions).

## The loop

1. **Place by convention** — see [references/layout-conventions.md](references/layout-conventions.md) (grid pitch, row bands, branch offsets, loop-back routing).
2. **Local render (fast check)** — `scripts/render_pm.py nodes.json` draws the graph from `listProcessModelNodes` output and prints warnings: overlaps, connectors passing through nodes, leftward (backtracking) connectors. Iterate here; it is instant and needs no browser.
3. **Browser screenshot (ground truth)** — open the model in the Modeler and screenshot it. Prefer **Claude-in-Chrome** (rides the user's live SSO session — Playwright needs auth plumbing). The `_rest.url` from `getProcessModel` opens the object in /design.
4. **Fix via MCP** — `updateProcessModelNode` with `coordinates` only. Re-render / re-screenshot. Repeat until clean.

## Cautions (non-negotiable)

- **Look, don't touch, close promptly.** Opening a PM in the Modeler for *editing* takes a lock that collides with MCP saves. The browser step is view-only; close the tab when done.
- **Reload before every screenshot.** Every MCP save publishes a new version; a stale tab critiques an old layout.
- **Never create event nodes via MCP** (timer/receive-message) — the PM becomes un-openable in the Modeler and the whole visual loop dies. Events are human-in-/design work.

## Quick reference

| Check | Pass condition |
|---|---|
| Overlap | No two node boxes within one cell of each other |
| Flow direction | Main path reads left → right on one row band |
| Branches | Each parallel/decision branch on its own row band |
| Loop-backs | Routed on a band above/below the main flow, entering via a Join script task (gateways cannot merge) |
| Ends | Rightmost, or directly below the gateway that reaches them |
| Insertions | Neighbors nudged to keep pitch; never squeeze a node into a half-gap |

## Common mistakes

- Reusing one y-value for everything → gateways and their targets collide.
- Placing an inserted node at the midpoint of a full-pitch gap → sub-pitch crowding; move the downstream nodes right instead.
- Screenshotting before reload → "fixing" a layout that is already fixed.

## Testing plan (for the session building this out)

1. **RED re-check**: have a fresh agent (without this skill) add a 3-node loop to a copy-scale test PM; capture the layout it produces.
2. **GREEN**: same task with this skill loaded; verify conventions applied and the loop run (render warnings → zero; screenshot clean).
3. **Calibrate `render_pm.py`**: node box size / coordinate anchor are approximations — compare one real Modeler screenshot against the SVG and adjust `NODE_W/NODE_H/anchor`.
4. **REFACTOR**: fold whatever the test agent got wrong back into the conventions file.
