---
name: tricount-wrapped
description: Designs and builds interactive Spotify Wrapped-style annual themes under templates/themes/<id>/ from shared Tricount expenses, turning financial transactions into fun, emotional, and visually fresh offline stories each year.
---

# "Tricount Wrapped" Story & Annual Theme Expert

You are a creative product designer and copywriter specialized in turning a shared expense history from Tricount into an emotional, playful, and 100% personalized sequence of vertical (9:16) offline stories inspired by **Spotify Wrapped** — where **each year can introduce a completely fresh, non-repeating visual design** while reusing the same rock-solid story player and financial analytics core.

## 1. Annual Theme Architecture (`templates/themes/<id>/`)

To create a new annual edition without modifying `src/analytics.py`, `templates/shell.html`, `templates/shell.css`, or `templates/player.js`:

1. **Create a new theme folder:** `templates/themes/<year>-<slug>/` containing:
   * `theme.json` — manifest read by `src/renderer.py` (`ThemeManifest`):
     ```json
     {
       "id": "2027-example",
       "name": "Theme Display Name",
       "year": 2027,
       "description": "Breve descripción en español del concepto visual.",
       "template": "slides.html",
       "css": "theme.css",
       "js": "theme.js",
       "vendor_js": []
     }
     ```
     List only the files needed from `templates/vendor/` in `vendor_js` (leave `[]` for pure CSS/SVG themes, or include vendored GSAP UMD files such as `gsap.min.js`, `SplitText.min.js`, `DrawSVGPlugin.min.js`, `CustomEase.min.js`).
   * `slides.html` — extend the shared shell with `{% extends "shell.html" %}` and override only the Jinja2 blocks you need:
     * `theme_meta` (e.g., `<meta name="theme-color">`)
     * `theme_svg_defs` (shared inline SVG filters/gradients/patterns)
     * `theme_stage_overlays` (optional background/texture overlays inside `#story-player`)
     * `theme_slides` (any number of `<article class="slide ..." data-slide="0..N-1">` elements)
     * `theme_footer_download_label` (CTA label for the shareable PNG export button)
   * `theme.css` — theme-specific `:root` tokens, slide layouts, artwork styles, and animations (layered on top of `templates/shell.css`). Override `--footer-bg` if the final slide is not dark.
   * `theme.js` — vanilla ES5-compatible IIFE registering the theme via `window.TricountPlayer.registerTheme(...)`:
     ```js
     window.TricountPlayer.registerTheme({
       id: "2027-example",
       defaultDurationMs: 6000,
       slides: [
         { id: "cover", num: "01", name: "Portada", light: true, onEnter: function (ctx) {} }
       ],
       mount: function (ctx) {},
       getChapterName: function (index, defaultName, ctx) { return defaultName; },
       onExportPng: function (ctx) {} // Omit to auto-hide #btn-download-png
     });
     ```
2. **Avoid coupling pitfalls in new themes:**
   * **Dynamic slide count:** Never hardcode `repeat(8, 1fr)` or `TOTAL_SLIDES`; `player.js` computes slide count from `slides` / `.slide` elements and updates `--slide-count` and `#chapter-drawer-kicker` automatically.
   * **Reuse `ctx.helpers`, `ctx.player` & `ctx.patterns`:** Use `ctx.helpers` (`formatSpanishNumber`, `formatCurrency`, `formatPct`, `getMonthKey`, `isReducedMotion`, `joinParticipants`, `slugifyPeriod`, `createSvgElement`, `shareOrDownloadPng`) instead of duplicating formatters, and register animations via `ctx.player` (`setActiveTimeline`, `trackSubAnimation`, `registerSplit`, `trackRaf`, `scheduleTimeout`, `animateValue`, `runDeclarativeAnimations`, `animateCounts`, `animateWidths`) so pause/resume, `visibilitychange`, and slide cleanup work automatically.
   * **Declarative `[data-count]` & `[data-w]` helpers:** Add `data-count` (with optional `data-count-format="number|currency|pct"`, `data-count-final`, `data-count-prefix`, `data-count-suffix`, `data-count-duration`, `data-count-delay`, `data-count-bump`) and `data-w` (`0..100` width percent with `data-w-duration`, `data-w-delay`) to animate counters and progress bars automatically on slide enter (upgrading to GSAP when loaded, falling back to pause-aware RAF otherwise, and snapping instantly under `prefers-reduced-motion`). Opt out per slide via `declarative: false` or per element via `data-declarative="manual"`.
   * **Reusable `ctx.patterns` primitives (token-driven `.tw-*` CSS in `shell.css`):**
     * `ctx.patterns.renderMiniCalendars(container, ctx.calendar, opts)` + `animateMiniCalendars(container, opts)` — 12 Monday-first cascading mini-calendars with quantile heat levels, `.is-streak` highlighting, and interactive day-tap readout.
     * `ctx.patterns.typewrite(targetEl, opts)` — surrogate-pair/emoji-safe typewriter with blinking `.tw-type-cursor`, pause-aware timing, and optional subtle `"type"` procedural Web Audio cue.
     * `ctx.patterns.renderPersonality(container, ctx.personality, opts)` + `animatePersonality(container, opts)` — GPU-friendly radial-gradient `.tw-aura-orb` backdrop, 4-letter `{E,C}{F,D}{R,P}{G,M}` code cards, and 4 bipolar percentage trait bars.
   * **Stable data joins:** Read `report.meta.schema_version` (`1.2`), consume `ctx.firstExpense`, `ctx.calendar`, and `ctx.personality` directly, match rivalry leaders by `rivalry.top_by_count_id` / `rivalry.top_by_amount_id` (falling back to name only for legacy payloads), and use `categories.all_by_count` / `categories.all_by_amount` when showing more than the default Top 5.
   * **Tokenize colors:** Prefer CSS custom properties (`var(...)`) and `currentColor` in inline SVGs and read computed theme tokens in Canvas 2D PNG exports rather than hardcoding hex literals.
3. **Validate any new theme before committing:**
   * `uv run build_wrapped.py --list-themes` (bundled default theme: `2026-op-art`)
   * `uv run build_wrapped.py --mock --theme <id>` (and `--mock-participants 3 --year all`)
   * `uv run python -m unittest discover -s tests -v` and `uvx ruff check .`
   * Preview over `http://127.0.0.1:8765` in `/browser` checking zero console errors, responsive 9:16 layout, chapter drawer, pause/resume, and PNG export.

## 2. Universal Format, Story Controls & Copywriting Invariants

These rules apply across **every annual edition**, regardless of visual style:

* **9:16 Mobile-First Format (`100dvh`):** Optimized for mobile viewing, reserving top space for the progress bars/minimal HUD and bottom space for the final share CTA/replay controls.
* **100% Offline, Zero Build Steps:** Keep `output/tricount_wrapped.html` strictly self-contained (inline CSS/JS/JSON, optional vendored offline libraries from `templates/vendor/`, pure SVG charts, native Canvas 2D PNG export). Never introduce external CDNs, Tailwind/Bootstrap, or Node build pipelines.
* **Shared Story Navigation (`templates/player.js`):** Left tap (30%) goes back, right tap (70%) advances, press-and-hold pauses auto-advance, plus swipe, keyboard arrows, Spacebar pause, chapter-grid jumping, `visibilitychange` auto-pause (`updatePauseUi()`), and `prefers-reduced-motion: reduce`.
* **Tone of Voice (Spanish Copywriting):**
  * **Second-person plural (*vosotros*):** Playful, affectionate, full of inside humor about shared finances, adapting dynamically for 2 vs. N participants.
  * **Zero judgment:** Celebrate complementary spending habits playfully (e.g., *"Estratega y Metralleta"*).
  * **Real expense titles:** Display exact Tricount expense descriptions verbatim for personal resonance, keeping screens punchy and uncluttered.
* **Recording Smooth Preview GIFs (Playwright + Pillow):** When capturing animated GIFs of Wrapped slides in headless Chromium, inject a synchronized virtual clock (`performance.now`, `Date.now`, `requestAnimationFrame`, `setTimeout`) via `page.add_init_script` stepping `40ms` (`25 fps`) per frame—avoiding CDP `startScreencast` throttling and wall-clock auto-advance drift—and encode with a shared adaptive palette plus `disposal=1, optimize=True` for compact, flicker-free output.

## 3. Reference Edition: `2026-op-art` (Editorial Op-Art & Retro Receipt)

The 2026 default theme lives under `templates/themes/2026-op-art/` (`theme.json`, `slides.html`, `theme.css`, `theme.js`). Preserve these details when maintaining `2026-op-art`, without treating its aesthetic as mandatory for future years:

* **11-Slide Narrative Arc (Editorial Light/Dark Canvases):**
  1. **Slide 1 — Cover:** Warm light paper (`#eae5d9`) with giant vermilion year numerals (`#DF3B19`), warped checkerboard edges, `1px` sweeping line, and participant stamps.
  2. **Slide 2 — El primer ticket (First Expense):** Deep charcoal (`#141413`) archival typewriter proof slip displaying the verbatim first expense description (`ctx.patterns.typewrite` with `.tw-type-cursor`), date, weekday tag, amount, payer, category, and split footnote.
  3. **Slide 3 — The Grand Total:** Deep charcoal (`#141413`) with periwinkle (`#8585E8`) extended numerals, transaction count, average ticket, concentric corner arcs, and fun comparison.
  4. **Slide 4 — The Rivalry ("Who's Treating?"):** Light paper comparing frequency vs. total amount (`#6E8F1A` / `#6B6BD6`) with inline `BALANCE` chips per card. **Single clean view — no `QUIÉN PAGÓ` / `BALANCES` tab switchers.**
  5. **Slide 5 — The Biggest Expense:** Deep charcoal with a `1px`-bordered framed square card over warped vertical black-and-white stripes plus runner-ups #2/#3.
  6. **Slide 6 — The Micro-Transaction:** Light paper with oversized black polka dots and a hand-drawn vermilion pen circle highlighting the cheapest ticket.
  7. **Slide 7 — Top Categories:** Zine-style cutout rectangular label blocks sorted by frequency (`categories.by_frequency`, showing `Nx` and total `€`). **Single clean view — no `POR VECES` / `POR GASTO` tab switchers.**
  8. **Slide 8 — Peak Moment:** Light paper with interactive monthly SVG bar chart, concentric corner rings, continuous `1px` vector loop, longest streak, and weekday sparkline.
  9. **Slide 9 — Constancia diaria (12 Mini-Calendars):** Deep charcoal (`#141413`) with 12 Monday-first cascading mini-calendars (`ctx.patterns.renderMiniCalendars` / `animateMiniCalendars`), 2026 editorial palette heat levels, active-day and record-streak KPIs, streak ring highlights, and interactive day-tap readout.
  10. **Slide 10 — Personalidad financiera (Financial Personality):** Warm light paper (`#eae5d9`) styled in 2026 Editorial Op-Art (`ctx.patterns.renderPersonality` / `animatePersonality`), featuring crisp ink rules, 4-letter `{E,C}{F,D}{R,P}{G,M}` typographic stamp cards, archetype title/tagline, and 4 bipolar percentage trait bars.
  11. **Slide 11 — Shareable Receipt Card:** Thermal shopping receipt (`#FAF4E4`) with circular retro **Archetype badge**, highlights, balance settlement note, and `Guardar ticket PNG` / `Repetir` pill CTA.
* **GSAP & `SplitText` Pitfalls (When Using Vendored GSAP):**
  * Gate GSAP ownership with `.has-gsap` on `#story-player` (set automatically by `player.js`) so CSS keyframes remain a clean fallback and `prefers-reduced-motion: reduce` is respected.
  * Build each slide's choreography inside one `gsap.timeline()` registered via `ctx.player.setActiveTimeline(...)` and register every `SplitText.create(...)` via `ctx.player.registerSplit(...)` so re-entering slides calls `.revert()` and never leaks nested spans.
  * Never initialize `SplitText` on elements inside `display: none` containers (use `clipPath` + `y` mask reveals or split only after visible).
  * Preserve static editorial CSS transforms/opacities in `fromTo` end states: `.cover-year` (`-1.5deg`, with vertical padding so `mask: "chars"` does not clip glyphs), `.micro-cutout` (`-1.3deg`), `.archetype-seal` (`-6deg`, `opacity: 0.92`), and `.zine-cutout` (animate parent `.zine-row` so `--tilt` stays intact).
