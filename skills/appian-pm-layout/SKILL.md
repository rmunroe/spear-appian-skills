---
name: appian-pm-layout
description: Use when creating or editing Appian process models headlessly (MCP/LCP-API) — before choosing any node coordinates, and whenever a model's canvas layout has not been visually verified (overlapping nodes, crossing or backtracking connectors, a messy Process Modeler view).
---

# Appian Process Model Layout

## Overview

Headless PM building gives no visual feedback: the API accepts any coordinates, and the Process Modeler is where humans will actually read the model. **Layout is part of the deliverable.** The discipline: *place by convention, lint before you publish, verify visually, fix by coordinates only.*

## When to use

- Before the first `createProcessModelNode` call on any model — read the conventions first.
- After any batch of node adds/moves — run the verification loop before declaring done.
- When inserting nodes into an **existing** model (highest mess risk — make room, never squeeze).

Not for: interface layout (different world), or models a human is actively editing in the Modeler (locks — see cautions).

## The loop

1. **Plan by convention** — [references/layout-conventions.md](references/layout-conventions.md): 28px grid (mandatory — the Modeler silently snaps off-grid coordinates on open), 140px pitch, row bands, branch offsets, loop-back routing, insertion = shift downstream nodes right.
2. **Pre-flight lint** — write your *planned* node list as JSON and run `scripts/render_pm.py plan.json` **before the first server write**. Every MCP save publishes a PM version; catch collisions before publishing them, not after.
3. **Apply via MCP** — follow the *Insertion write order* in the conventions file: move downstream nodes first, create new nodes fully wired where possible, repoint the upstream node last. Coordinate-only `updateProcessModelNode` calls preserve connections. API asymmetry: `createProcessModelNode` takes `id`; `updateProcessModelNode` takes `nodeId`.
4. **Post-change lint** — run `render_pm.py` on the actual `listProcessModelNodes` output. ERROR lines (exit 1) are real defects: overlap, off-grid, node sitting on a flow corridor, flows overlapping or crossing, gateway merge, orphan start. Fix them.
5. **Browser screenshot (ground truth)** — open the model in the Process Modeler and screenshot it. Navigate via /design → Objects → search the PM name → click (the Modeler opens at `…/suite/process/startdesigner.none?idToOpen=<id>`; the opaque `_rest.url` token from `getProcessModel` may fail with "Unknown URL Path"). Claude-in-Chrome or Playwright riding the user's signed-in SSO session both work — the user handles any 2FA.
6. **Fix via MCP** — `updateProcessModelNode` with `coordinates` only. Re-lint / re-screenshot until clean.

## Cautions (non-negotiable)

- **The Modeler opens in EDIT mode** ("[Editing Model]" in the title) and takes a lock that collides with MCP saves. Look, don't touch, and close the tab as soon as the screenshot is taken.
- **Re-open before every screenshot.** Every MCP save publishes a new version; a stale Modeler tab critiques an old layout.
- **Never create event nodes via MCP** (timer/receive-message) — the PM becomes un-openable in the Modeler and the whole visual loop dies. Events are human-in-/design work.

## Quick reference (geometry measured on 26.6)

| Check | Pass condition |
|---|---|
| Grid | Every coordinate a multiple of 28 (else the Modeler moves it on open) |
| Anchor | Coordinate = **icon center**; footprint ≈ 120w × (icon/2+41) below, labels included |
| Spacing | Same band ≥ 112px apart (140 standard); stacked bands ≥ 84px (112 standard) |
| Flow direction | Main path reads left → right on one row band |
| Flow corridors | Every connection's L-corridor (straight, or one elbow: horizontal exit turns at the *target's* x, vertical exit at the *source's* x) is free of nodes; no two flows share a segment; no flows cross. The router is **node-blind** — placement is the only defense |
| Gateway fans | One side per flow: in left, happy path right, second branch directly **below** (same column), third directly **above**; 4+ outflows → chain a second gateway |
| Branches | Each decision/parallel branch on its own row band; gateways get full pitch both sides |
| Rejoins | Each incoming flow on its own side (left / bottom / top); two flows into one side render as one line |
| Loop-backs | Own band below/above; into a **Join script task** if re-entering ahead of a gateway |
| Ends | Rightmost on their band, or a full band below the gateway that terminates; never in another flow's vertical corridor column |
| Insertions | Shift downstream nodes right one pitch; never place into a half-gap |

## Common mistakes (all observed in baseline testing)

| Rationalization | Reality |
|---|---|
| "Put it at the midpoint of the gap — tight but legible" | 120px labels in a 70px half-gap overlap. It reads as one smeared blob. |
| "Moving downstream nodes publishes extra versions — minimize churn" | Coordinate-only saves are cheap. A version that renders overlapped is worse than three that render clean. |
| "A human can slide nodes over in /design later" | The human in /design is the *audience*, not the cleanup crew. Ship it readable. |
| "The loop-back will draw a clean rectangle" (unverified) | You cannot know what a connector does without the lint + screenshot. Elbow routing is real but crowding still breaks it. |
| Reusing one y for everything | Gateways and their branch targets collide; branches need their own bands. |
| "Both branches below the gateway — symmetrical and tidy" | A below-*right* branch wants the gateway's RIGHT side (dominant axis), same as the happy path. The Modeler bumps one flow unpredictably and overlaps the other. One side per flow: below, above, right. |
| "Lining the branch target up under a downstream node looks aligned" | The flow's vertical corridor at the target's column passes *under* that downstream node — the flow renders beneath it and appears to leave the wrong node (observed live: "Parse Results" atop the give-up flow). |
| "The Modeler will route around nodes" | It won't. The router is node-blind (verified) — it draws flows straight underneath nodes. Placement is the only defense. |

## Status

Tested 2026-08-19 against a live Appian 26.6 environment. RED: baseline agent squeezed an XOR into a half-gap (2 overlaps + label collision in the Modeler). GREEN (draft skill) and VERIFY (this version, fresh agent): downstream shifted one pitch, zero lint errors first pass, Modeler-clean screenshots. Script geometry calibrated against the Modeler DOM at zoom 100%; lint scores 0 errors on a clean hand-built 13-node PM and 4 real errors on the RED result.

Flow-readability refinement 2026-08-19: a real PM built with the earlier skill version rendered a gateway branch *underneath* a main-band node (untraceable path) — the earlier lint passed it. The connector routing model was calibrated from the live Modeler rendering (dominant-axis exit sides, node-blind router, one-anchor-per-side bumping) and the lint gained NODE-ON-FLOW / FLOW-OVERLAP / FLOW-CROSS: the failing PM now lints 5 errors, and its corrected layout (branches above/below the gateway in its own column) lints 0 and renders clean.
