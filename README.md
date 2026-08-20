# SPEAR Appian Skills

**tl;dr - Skills not in Appian's official skills repo that makes working with Appian Dev MCP better.**

Skills:

1. [`appian-pm-layout`](skills/appian-pm-layout/SKILL.md) - Generates local SVG files to validate Process Model layout, then checks the final layout visually using playwright, otherwise it guesses at what the canvas looks like, which is usually a mess.

2. More to come...

*SPEAR Team is the team I run inside Appian's Solutions Consulting group. We like to build useful, reusable things for people.*

---

Reusable [Claude Code](https://claude.com/claude-code) skills for building **Appian** applications — platform craft that is not specific to any one app.

Skills are folders of instructions, reference material, and runnable tooling that Claude loads on demand when a matching task comes up. The skills here target **headless Appian development** through the [Appian Dev MCP (DevMCP) plugin](https://docs.appian.com/suite/help/26.4/devmcp.html), where Claude builds design objects via API calls instead of the /design UI.

## Skills

### appian-pm-layout

[skills/appian-pm-layout/SKILL.md](skills/appian-pm-layout/SKILL.md)

Visually sound process-model canvas layout when building headlessly via MCP: measured placement conventions (28px grid, icon-center anchor, real node footprints), a calibrated SVG lint/render script, and a verification loop (pre-flight lint → MCP changes → lint → Process Modeler screenshot → coordinate fixes).

#### Why?

The MCP API accepts *any* node coordinates and nothing server-side ever checks them — a process model whose nodes overlap into an unreadable blob still reports "contains no errors" in the Process Modeler. Without guidance, agents reliably produce squeezed gateways, colliding labels, and connectors through nodes. This skill was built test-first: a baseline agent's layout failures were captured in the real Process Modeler, the conventions were written against them, and fresh agents were re-tested until the output rendered clean on the first pass.

## Prerequisites

| Requirement | Why | Install |
|---|---|---|
| **Claude Code** | Runs the skills | [claude.com/claude-code](https://claude.com/claude-code) |
| **[uv](https://docs.astral.sh/uv/)** | Runs the Appian Dev MCP server and the lint script; manages Python for you | `curl -LsSf https://astral.sh/uv/install.sh \| sh` (or `brew install uv`) |
| **Appian Dev MCP server** | Gives Claude the `createProcessModel` / `createProcessModelNode` / `listProcessModelNodes` / `updateProcessModelNode` tool family | [DevMCP setup docs](https://docs.appian.com/suite/help/26.4/devmcp.html) — download the MCP server bundle for your site's DevMCP plugin, then register it (below) |
| **Node.js** *(optional)* | Only needed for the Playwright MCP browser-verification step | [nodejs.org](https://nodejs.org) or `brew install node` |

### Dependency resolution

There is none to speak of — by design:

- The lint/render script (`render_pm.py`) is **Python-stdlib-only**: no `pip install`, no venv, no `requirements.txt`. Run it with `uv run` (which will even fetch a managed Python if your machine has none) or plain `python3`.
- The Appian Dev MCP server ships with its own `pyproject.toml`/lockfile; `uv run --directory <server-dir>` resolves and caches its environment automatically on first launch — nothing to activate or maintain.
- Playwright MCP resolves itself through `npx` on first use.

### Register the Appian Dev MCP server

After downloading/unpacking the DevMCP server bundle (see the docs above), register it with Claude Code — SSO-protected sites use browser auth:

```bash
claude mcp add appian \
  -e LCP_URL=https://<your-site>.appiancloud.com \
  -e LCP_AUTH_METHOD=browser \
  -e "LCP_SIGNIN_PATH=/suite/?signin=<your-idp>" \
  -e LCP_API_PATH=/suite/plugins/servlet/stateless/lcp-api \
  -- uv run --directory /path/to/lcp-mcp-server python -m lcp_mcp_server
```

Check the DevMCP docs for the auth options that match your site (API-key sites don't need the signin path). Verify with `claude mcp list` — the `appian` entry should show **✔ Connected**. If it shows `CONNECTION_CLOSED`, the `--directory` path is usually wrong or the bundle moved.

### Browser verification (optional but recommended)

The skill's ground-truth step screenshots the real Process Modeler. Either of these works:

```bash
# Playwright MCP (needs Node.js; rides a signed-in browser session — you handle any SSO/2FA)
claude mcp add playwright -- npx @playwright/mcp@latest
```

…or the [Claude in Chrome](https://claude.com/chrome) extension, which rides your existing Chrome session. Without either, you still get the full local lint loop; the screenshot step just becomes a manual glance in the Modeler.

## Installation

### Option A — personal skills (all your projects)

```bash
git clone https://github.com/rmunroe/spear-appian-skills.git
ln -s "$(pwd)/spear-appian-skills/skills/appian-pm-layout" ~/.claude/skills/appian-pm-layout
```

A symlink keeps the skill updatable with `git pull`. If you prefer a frozen copy, `cp -R` the skill folder instead of symlinking.

### Option B — project skills (one repo, shared with your team)

Copy the skill into the project's `.claude/skills/` directory and commit it:

```bash
cp -R spear-appian-skills/skills/appian-pm-layout <your-project>/.claude/skills/
```

Everyone who opens that project in Claude Code gets the skill automatically.

### Verify

Start a new Claude Code session and ask:

> What does the appian-pm-layout skill do?

Claude should describe the skill. From then on it loads automatically whenever you ask Claude to create or modify Appian process models through MCP.

## Usage

You don't invoke the skill directly — just ask for process-model work and Claude applies it:

> Add an approval decision to the Submit Order process model: after the validation task, an XOR on `pv!isApproved`; rejected requests go to a rework task that loops back to validation.

Claude will plan coordinates on the 28px grid, lint the plan *before* publishing anything (every MCP save publishes a new PM version), apply the changes in an order that never leaves a broken published version, re-lint the real server state, and — if browser tooling is available — screenshot the Process Modeler to confirm the layout renders clean.

### Running the lint script standalone

The layout linter also works on its own, e.g. to audit an existing model. Feed it the JSON output of the `listProcessModelNodes` MCP tool:

```bash
uv run skills/appian-pm-layout/scripts/render_pm.py nodes.json layout.svg
# stdlib-only, so plain python3 works too:
python3 skills/appian-pm-layout/scripts/render_pm.py nodes.json layout.svg
```

- Writes an SVG approximation of the Modeler canvas (icon shapes, labels, elbow connectors).
- Prints findings and exits non-zero on errors: node overlaps, off-grid coordinates (the Modeler silently moves those), nodes sitting on flow corridors (the Modeler's router is node-blind and draws flows straight underneath nodes), flows that overlap or cross each other, gateways with multiple incoming flows, and orphan nodes (which Appian treats as extra start nodes — they *run* on every process start).
- `INFO` lines (e.g. tighter-than-standard spacing) never fail the run.

## Calibration note

The geometry constants (28px grid, icon sizes, 120px label footprint) were measured against the Process Modeler DOM on **Appian 26.6 at 100% zoom**. If a future Appian release restyles the Modeler canvas, re-run the calibration described in the skill and adjust the constants at the top of `render_pm.py`.

## Repository conventions

- One directory per skill under `skills/`; `SKILL.md` is required. Heavy reference material goes in `references/`, runnable tooling in `scripts/`.
- Skills carry *procedures and tooling* that transfer across apps; app-specific knowledge belongs in that app's own repo, and per-machine environment facts in your own `~/.claude/CLAUDE.md`.
- New skills follow a TDD-for-skills discipline: capture the baseline failure with a fresh agent *before* writing the skill, then verify with another fresh agent that the skill changes the behavior. A skill that was never watched failing is documentation, not a fix.

## Contributing

Issues and PRs welcome. For a new skill, include in the PR description: the baseline failure you observed (verbatim where possible), what the skill changed, and how you re-verified with a fresh agent.

## License

[MIT](LICENSE)
