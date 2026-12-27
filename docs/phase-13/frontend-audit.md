# Frontend Audit — Phase 13

- Active pages: `/` (Terminal), `/bot` (Alpha AI — cleaned in `744cb16` with `bot_clean.css`, single-row hero, `More ▾` menu, Brain strip, collapsed Blueprint), `/ai-lab`, `/market`, `/risk`, `/data-health`, `/adaptive`, `/signals`, `/execution`, `/strategy`.
- Sidebar `RESEARCH` section is collapsible with `localStorage` persistence.
- `LIVE` mode toggle in `base.html` is locked to `PAPER` with explicit warning toast.
- Remaining cleanup opportunities: `bot.html` still has a large inline `<script>` (~4k lines) that can be split into static JS modules in a future pass without changing runtime behavior.
