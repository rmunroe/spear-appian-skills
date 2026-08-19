# Appian PM layout conventions (headless placement rules)

Derived from hand-built models in the Appian DemoHub app (ysanne-era PMs read cleanly in the Modeler; these are their observed regularities). Calibrate against your own app's models when they differ.

## Grid

- The Modeler snaps to a ~28px grid. Observed node x-positions: 112, 252, 392, 476, 532, 616, 756, 896… — i.e. a **column pitch of ~140px** (sometimes 84/112 for tight pairs like XOR→short node).
- Observed y row bands: **84, 112, 168, 196, 252, 336, 420, 448, 532** — bands ~56–84px apart.

## Placement rules

1. **Main path**: Start at x≈112 on one row band; each subsequent node +140px x; End rightmost on the same band. A clean simple PM is a single horizontal line.
2. **Decision branches**: keep the "happy"/primary branch on the main band; secondary branches one band below (+84…140px y); a third branch one band above. Rejoin down-flow at a column to the right.
3. **Parallel (AND) fans**: one band per branch, gateway at the fan column; the joining AND at the first column after the longest branch.
4. **Loop-backs**: never route back along the main band (the connector will cross every node). Put the loop body on the main band, and either (a) place the loop-back connector target — the **Join script task** — *before* the gateway on the main band, or (b) route the return leg on a band above (like the upload PMs' `Wait 5 seconds` at y=84 above the main 168 band).
   - Remember the platform rule: **gateways cannot have multiple incoming flows** — the Join no-op script task (`internal.16`) in front of the gateway is both the semantic and the visual fix.
5. **Error/failure paths**: a dedicated band below the main flow, flowing right into their own End node (see the upload PMs' failure End at y=336 under a main band of 168).
6. **End nodes**: one per outcome; rightmost on their band, or directly below the gateway that terminates (never on top of it — leave a full band).
7. **Inserting into an existing model**: read the model's actual pitch first (`listProcessModelNodes`, look at the x-deltas of its main path). Insert at the model's own pitch by **shifting downstream nodes right one pitch** (`updateProcessModelNode` coordinates), not by squeezing into the half-gap. Match its band structure for any new branch.
8. **Labels**: connection labels on gateway outflows ("yes"/"no"/verb); node names short enough to render under the icon (~3–4 words).

## Sizing assumptions

Node icons render ~76px wide with the name label beneath; treat a node as occupying a **~110×70 box anchored at its coordinate** for collision purposes (calibrate — see the render script header).
