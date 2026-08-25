// Appian Process Modeler render verifier (measured on 26.6).
//
// The layout linter (render_pm.py) checks the PLANNED geometry from the
// node dump. It cannot see STALE PERSISTED ROUTES — the Modeler stores
// each connector's route in the model and only recomputes it when an
// endpoint node's coordinates change, so a model with MCP edit history
// can render dips/arcs/side-entries that the coordinates say should be
// straight lines. This script reads what is ACTUALLY rendered.
//
// Run it in the Modeler tab (model open, fully loaded) via Playwright's
// browser_evaluate or Claude-in-Chrome's javascript_tool.
//
// Output JSON:
//   nodes: [{name, cx, labelTop}]   icon center x = label box center;
//          icon center y = labelTop - 4 - iconH/2 (event 14, gateway 17,
//          activity 20)
//   segs:  [[x1,y1,x2,y2], ...]     every rendered connector segment in
//          absolute screen px. Chains stop ~10-14px short of the icons
//          (arrowhead + icon edge).
//
// PASS RULE — normalize (screen = model + constant offset; derive the
// offset from any one node: offset = its screen center - its stored
// coordinates), then check EVERY flow's chain:
//   - axis-aligned endpoints  -> the chain must be ONE straight run
//   - diagonal endpoints      -> one corner, at the elbow the linter
//                                predicts (horizontal exit turns at the
//                                target's x, vertical at the source's x)
//   - anything else (a dip below the band, an arc above it, entry on an
//     unexpected side) = stale route. Fix: nudge one endpoint node of
//     that flow (+28 and back, two coordinate-only saves), re-open,
//     re-run this script. A shared endpoint covers all its flows.
() => {
  const nodes = [...document.querySelectorAll('span.modelerNode')].map(n => {
    const lbl = n.querySelector('textarea.modelerNodeLabel, .modelerNodeLabel');
    const r = (lbl || n).getBoundingClientRect();
    return {
      name: ((lbl && (lbl.value || lbl.textContent)) || '').trim(),
      cx: Math.round(r.left + r.width / 2),
      labelTop: Math.round(r.top),
    };
  });
  const segs = [];
  document.querySelectorAll('svg').forEach(svg => {
    const l = svg.querySelector('line'); // each segment svg draws its line twice; read one
    if (!l) return;
    const r = svg.getBoundingClientRect();
    const x1 = Math.round(r.left + parseFloat(l.getAttribute('x1')));
    const y1 = Math.round(r.top + parseFloat(l.getAttribute('y1')));
    const x2 = Math.round(r.left + parseFloat(l.getAttribute('x2')));
    const y2 = Math.round(r.top + parseFloat(l.getAttribute('y2')));
    if (x1 !== x2 || y1 !== y2) segs.push([x1, y1, x2, y2]);
  });
  return JSON.stringify({nodes, segs});
}
