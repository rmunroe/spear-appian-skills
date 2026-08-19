# SPEAR Appian Skills

Reusable Claude skills for working on Appian applications — platform craft that is not specific to any one app. Companion to the per-app context repos (e.g. `demohub-docs` for DemoHub).

## Skills

| Skill | Status | Purpose |
|---|---|---|
| [`appian-pm-layout`](skills/appian-pm-layout/SKILL.md) | **DRAFT — untested** | Visually sound process-model layout when building headlessly via MCP: placement conventions, a local SVG render/lint script, and the browser verification loop (MCP changes → view → coordinate fixes). See its *Testing plan* section before relying on it. |

## Install (personal skills)

Symlink a skill into the Claude Code personal skills directory:

```bash
ln -s "$(pwd)/skills/appian-pm-layout" ~/.claude/skills/appian-pm-layout
```

(Or package this repo as a plugin later — same layout, `skills/<name>/SKILL.md`.)

## Conventions

- One directory per skill under `skills/`, `SKILL.md` required; heavy reference in `references/`, runnable tooling in `scripts/`.
- Skills carry *procedures and tooling*; one-line environment facts stay in `~/.claude/CLAUDE.md`; app-specific knowledge stays in that app's repo (e.g. `demohub-docs/AGENTS.md`).
- New skills follow the TDD-for-skills discipline: document the baseline failure before writing, verify with a fresh agent after.
