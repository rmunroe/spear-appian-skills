# Appian PM layout conventions (headless placement rules)

Grid and geometry below were measured against the Process Modeler DOM (Appian
26.6, zoom 100%) on 2026-08-19; placement style derives from hand-built
production models that read cleanly. Re-calibrate if a Modeler redesign
changes icon sizes.

## Grid — the Modeler snaps on open (verified)

- The canvas grid is **28px**. The Modeler **silently snaps stored
  coordinates to the nearest multiple of 28 when it opens the model** —
  an off-grid coordinate you compute is NOT where the node will render
  (observed: stored 322 rendered at 336; stored 288 rendered at 280).
- Therefore: **every coordinate you write must be a multiple of 28.**
- Standard column pitch: **140px = 5 cells**. Standard row-band gap:
  **112px = 4 cells** (84 = 3 cells is the tight minimum — see geometry).
- Beware coordinates copied from other references: the generic `appian` skill's
  process-model examples use `[50,200]`, `~200px spacing`, branch bands at
  `y=100/300` — none of which are grid multiples, so the Modeler moves every
  node on open. Its topologies are fine; snap its coordinates to the grid
  (56/196/112/308…) or use this file's values.

## Geometry — coordinate = icon CENTER (verified)

- A node's stored coordinate is the **center of its icon**, not a corner.
- Icon sizes: event (start/end) **28×28**; gateway **34×34**; activity **60×40**.
- The name label renders below the icon: up to **120px wide, 37px tall**,
  horizontally centered on the icon center.
- Effective footprint for collision purposes:
  `x−60 … x+60`, `y−iconH/2 … y+iconH/2+41`.
  Two same-band nodes need **Δx ≥ 112** to avoid label collision (140 to
  breathe); stacked nodes in one column need **Δy ≥ 84** (112 to breathe).

## Flow readability — the corridor model (verified)

The reader follows the **arrows**. Layout exists so every path can be
traced: every arrowhead visible, no flow hidden under a node, no two
flows sharing a line, no crossings. You cannot set connector anchors via
the API — **node placement fully determines routing**, so these rules are
placement rules.

How the Modeler routes a connector (calibrated against live renderings):

- Axis-aligned nodes → a straight line.
- Otherwise one elbow. Exit side = the **dominant axis** toward the
  target (|Δx| ≥ |Δy| exits left/right; else top/bottom). A horizontal
  exit turns at the **target's x**; a vertical exit turns at the
  **source's x**. The arrow lands on the target side facing the last leg.
- One anchor per node side. When two flows want the same side, the
  Modeler bumps one to a free side with an up-and-over dogleg — which
  flow gets bumped is not predictable.
- The router is **node-blind** (verified on a live model): it will draw a
  flow straight underneath a node sitting in its corridor, so the flow
  becomes untraceable and appears to emanate from the wrong node. It
  dodges other *flows* (by bumping); it never dodges *nodes*.
- Near-tie diagonals (|Δx| close to |Δy|) are **unpredictable**: the
  router has been observed taking either L-route and even a **Z-route**
  (three segments with a mid-gap crossbar) that threaded through the
  straight corridor between two aligned nodes, entangling their flow in
  a 3-corner detour. Give any necessary diagonal one clearly dominant
  axis — or better, remove the need for it by aligning the nodes.

**The corridor rule:** for every connection, the L-shaped corridor
(source → elbow corner → target, corner per the rule above) must contain
no other node, and must not share a segment with any other flow's
corridor. If a corridor is dirty, move nodes — add a band or a column.
"The router will figure it out" is false; it can't.

## Placement rules

1. **Main path**: Start at x=112 on one row band; each subsequent node
   +140px; End rightmost on the same band. A clean simple PM is a single
   horizontal line. **Same-direction runs stay exactly aligned** —
   connected aligned nodes render a straight arrow, and every mid-run
   node belongs ON the line (horizontally and vertically alike). Never
   offset a node a band or column while the flow keeps going the same
   way — that "stair-step" doglegs where the process doesn't turn.
   Corners belong only at genuine direction changes, and a direction
   change belongs AT a node.
2. **Decision branches — one side per flow.** Happy/primary path straight
   right on the main band. Second branch **directly below the gateway,
   same column** (a straight drop, no corner). Third branch **directly
   above, same column** (put the main band at y≥224 so there is room).
   Never aim two branches at the same side of the gateway — and remember
   diagonals count by dominant axis: a below-right target with Δx ≥ Δband
   wants the RIGHT side, colliding with the happy path (verified failure:
   the branch rendered underneath a main-band node). Four or more
   outflows: chain a second gateway one pitch right instead of fanning.
   Gateways get a full 140 pitch on each side — their labels are as wide
   as any other node's.
3. **Rejoins mirror fans**: every flow into a node needs its own side
   too — main flow into the left, a lower-band branch into the bottom, an
   upper-band branch into the top. Two flows entering one side render as
   one line. End nodes: same-band predecessor enters left; branch bands
   reach End with a horizontal run on their own band, then a vertical
   drop/rise at End's column into its top or bottom.
4. **Parallel (AND) fans**: one band per branch, gateway at the fan column;
   the joining AND at the first column after the longest branch.
5. **Loop-backs**: never route back along the main band (the connector
   crosses every node on it). Put the loop body on its own band below (or
   above) the main flow; the loop draws a clean rectangle — down/up at the
   source's column, along the loop band, then vertically into the target's
   bottom (so keep the target's bottom side free, and keep the loop band's
   horizontal run clear of nodes). When the loop body IS the main band (a
   sweep / do-while), put the turn at a node: the body's last node sits
   **directly above or below the final body column** — a straight vertical
   hop — and its return flow makes the single corner back along the empty
   band into the re-entry target. Never stair-step the last body node off
   the band mid-run. If the loop must re-enter ahead of a **gateway**,
   insert a no-op **Join script task** (`internal.16`, unattended, no
   inputs/outputs) in front of it — gateways cannot have multiple incoming
   flows; activities can.
6. **Error/failure paths**: a dedicated band below (or above) the main
   flow, flowing right into their own End node — or into the shared End
   via a vertical rise/drop at End's column (rule 3).
7. **End nodes — separate Ends are preferred.** Give each terminal path
   its own End, directly in line with its final node so the last arrow is
   straight. Converging several paths on one shared End invites corner
   routes that steal corridors (observed live: a shared End made the
   router thread a return flow through the straight corridor between two
   aligned nodes — a Z-route — wrecking both flows). Share an End only
   when every arrival is straight or one clean corner over empty canvas,
   and confirm it in the screenshot. Never place an End in a column
   another flow uses as a vertical corridor.
8. **Inserting into an existing model — make room, never squeeze.** Read the
   model's actual pitch first (`listProcessModelNodes`, x-deltas along its
   main path). Then **shift every downstream node right by one pitch**
   (`updateProcessModelNode`, `coordinates` only) and put the new node in
   the opened slot. Placing a node at the midpoint of an occupied gap
   guarantees label collisions (120px labels in a 70px half-gap).
   The extra coordinate-only saves are cheap; do not skip them to
   "minimize published versions" — a version that renders overlapped is
   worse than three versions that render clean, and "a human can slide
   nodes over in /design later" defeats the point of the model being
   readable now.
9. **Labels**: connection labels on gateway outflows ("yes"/"no"/verb);
   node names ~3–4 words (the label box wraps at 120px).

## Insertion write order (no broken published version)

Every MCP save publishes a PM version, so sequence inserts to keep each
version as sound as possible:

1. Shift downstream nodes right one pitch (coordinate-only
   `updateProcessModelNode` — preserves connections; note it takes `nodeId`,
   while `createProcessModelNode` takes `id`).
2. Create the new branch-body node(s) first, each already wired to its
   existing target (e.g. the loop task pointing at its re-entry node).
3. Create the gateway **fully wired in one call** — both connections and the
   `decision` config — now that every target exists. Only fall back to
   "create pointing at End, wire later" when a target genuinely doesn't
   exist yet.
4. Repoint the upstream node at the new structure **last**.

Transient versions where a just-created node has no incoming flow (a
momentary extra "start node") are unavoidable mid-insert; that is
acceptable — what matters is that the final version lints clean and that
you never leave the model in that state.

## Lanes (schema-derived — not yet visually calibrated)

`updateProcessModel` supports swimlanes (`lanes`: label, color, dimension,
isVertical, optional lane-level assignment; replaces ALL lanes when provided).
Nodes reference lanes by **index** into that array, and once a PM has lanes,
`createProcessModelNode` **must** pass a `lane` index — Appian rejects a node
that is in no lane. If you add lanes, treat each lane as its own set of row
bands and re-verify in the Modeler; the pixel geometry above was measured on
a lane-less canvas.

## Stale routes and the nudge (verified 2026-08-25)

Connector routes **persist in the saved model**. A flow's route is only
recomputed when an endpoint node's **coordinates change**; editing a
node's `connections` (even repointing a flow at a brand-new node) does
NOT refresh it. Worse, persisted routes act as obstacles: one stale
insane route corrupts its whole neighborhood — verified live, where a
stale hook made three flows Z-route and two perfectly aligned pairs
rendered doglegged, and a freshly created connection detoured around the
stale route.

The stickiness is at the **anchor-side level** (verified): each
connection's exit/entry sides are assigned when it is first routed —
i.e., at the save that creates or repoints it — using the graph
geometry **at that moment**. A later endpoint move re-routes the line
but bends it to reach the stale anchor sides (observed: a perfectly
aligned pair rendered as a wrap-around into the target's far side; a
flow pierced its target's icon to reach a left anchor assigned when the
source stood one cell off-axis). Consequence: any batch that mixes
creates/rewires with coordinate moves bakes anchors against pre-move
positions — a verify + nudge pass afterward is EXPECTED, not a rare
repair. One nudge of a node refreshes the anchors of all its flows,
including their far-end anchors (verified twice).

**The nudge:** when a screenshot shows routing that contradicts the
geometry (an aligned pair not straight, a flow entering a bizarre side,
a Z or arc where the corridor is free), do not redesign — move a node
+28 on one axis and back (two coordinate-only saves), re-open,
re-screenshot. A nudge re-routes the flows **incident to the moved
node** (both incoming and outgoing — one nudge of a shared endpoint
fixed two stale flows at once), plus neighboring flows that were only
bent around those stale routes. It does NOT reach flows elsewhere:
stale routes survive anywhere both endpoints stay put (verified — after
one cluster was nudged clean, two aligned main-band pairs still
rendered over/under arcs until their shared endpoint was nudged).
So: **check every flow, not just the ones you worked on** — run
`scripts/verify_render.js` in the Modeler tab and compare each flow's
rendered segment chain against the plan (aligned ⇒ one straight run;
diagonal ⇒ one corner at the predicted elbow), then nudge a set of
endpoints that covers every stale flow. Eyeballing the zoomed-out
canvas is not a check: a stale band-dip through a node label was
misread as text decoration twice. A model with a long MCP edit history
can hold stale routes anywhere. Deleting and re-adding a connection is
NOT the cure — connection edits (verified for repointing, where even a
connection to a freshly created node rendered around stale neighbors)
do not reset routing; only endpoint coordinate changes do.

## Routing bumps (observed)

An up-and-over dogleg in a screenshot (a flow exiting a node's top and
arcing over the band) is the Modeler resolving **side contention**: two
flows wanted the same side of that node, and one got bumped. It is a
symptom, not a quirk — the layout has a latent one-side-per-flow
violation (the lint reports it as FLOW-OVERLAP). Fix the placement
(rule 2/3); don't chase the dogleg with coordinate nudges. A rare benign
bump on an otherwise clean model can be left alone if every arrow is
still visible and nothing overlaps.
