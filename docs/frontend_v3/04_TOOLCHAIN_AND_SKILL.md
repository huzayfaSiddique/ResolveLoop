# Frontend development toolchain

Use existing tools first. No MCP server is part of the application runtime. Do not install multiple overlapping browser tools or add unnecessary packages to Django requirements. Tool availability, account limits and local permissions must be verified in the actual Codex environment.

| Tool | Purpose | Status |
|---|---|---|
| Project skill `resolveloop-frontend-v3` | Enforce feature specs, visual gate and real workflow verification | Included |
| Codex built-in browser or Playwright | Navigate actual app, inspect screenshots and test forms | Required capability for visual verification; use available option |
| Figma MCP | Optional design reference and component comparison using synthetic data | Optional |
| Existing frontend design skill | Composition and design critique; ignore framework defaults | Optional |
| Native browser DevTools | Inspect console/network/computed CSS and responsive breakpoints | Useful fallback |
| Three.js | Optional future 3D visualization | Not part of current runtime |

The V3 skill is located at `.agents/skills/resolveloop-frontend-v3/SKILL.md`. It is a custom project instruction file, not a marketplace download. Hidden `.agents` directory may require Ctrl+H in the file manager. Extract package contents into the existing repository, review any same-name files before overwriting. Restart Codex if skill discovery requires it, or tell it to read the file explicitly. Do not overwrite root AGENTS.md.

For tools already configured, check `codex mcp list` from the native terminal if using CLI. Use existing browser capability before installing anything. If missing and authorized, consult official Playwright MCP setup: https://github.com/microsoft/playwright-mcp . For Figma optional remote setup see https://developers.figma.com/docs/figma-mcp-server/remote-server-installation/ . Skill documentation: https://developers.openai.com/codex/skills . These are setup references, not installations performed by this package. Use actual installed version/help rather than assuming current commands. Accessibility reference: https://www.w3.org/TR/WCAG22/ .

If agent cannot bind local port, the user can start Django from native terminal in existing venv (`python manage.py runserver 127.0.0.1:8000`) and use an authorized reachable browser tool. Do not expose server publicly or bypass sandbox. If unreachable, run Django client checks and give exact screenshots/manual flows needed; visual verification remains pending. No upload of private complaint content to Figma or external design service. Use only synthetic data for references and captured evidence.

Recommended workflow: source inspection → render reference concept → implement actual vertical slice → capture actual screenshot → inspect screenshot and compare against reference → correct specific weaknesses → retest real action. A tool's installation alone is not evidence of visual or functional quality.
