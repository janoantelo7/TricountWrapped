# TricountWrapped

A Python CLI that fetches shared expenses from a public **Tricount**, computes yearly (or all-time) analytics with exact decimal precision, and generates a **100% self-contained interactive HTML report** in the style of *Spotify Wrapped*, designed mobile-first for both phones and desktops.

<p align="center">
  <img src="assets/demo.gif" alt="TricountWrapped 2026-op-art theme demo generated with --mock" width="320" />
</p>

> Preview generated locally with `uv run build_wrapped.py --mock` using the bundled `2026-op-art` (*Editorial Op-Art & Retro Receipt*) theme. Story copy in the generated report is in Spanish.

---

## What's Inside the Wrapped

The output is a single offline HTML file with zero external dependencies or network requests, presenting **11 interactive stories** (with Spanish story copy) choreographed with vendored offline **GSAP 3** (`SplitText`, `DrawSVG`, `CustomEase`) and a **100% offline procedural Web Audio API soundtrack** (synthesized locally with zero audio files or `<audio>` tags, adapting energy and cues across stories and supporting `?mute=1` on launch):

1. **Cover** — Tricount title, selected period, and participants.
2. **The First Expense (*El primer ticket*)** — Archival proof slip with a live typewriter reveal of the very first expense of the period (verbatim description, date, weekday, amount, payer, category, and split).
3. **The Big Total** — Total amount spent with an animated counter, expense count, average ticket, and a relatable fun comparison.
4. **The Great Rivalry** — Payer comparison by expense count, total amount, average ticket, and inline net balance chip per participant, revealed after a brief suspense beat.
5. **The Biggest Splurge** — Top 3 epic individual expenses revealed after a suspense card.
6. **The Micro-Transaction** — Spotlights the smallest single expense of the period with a hand-drawn ink circle.
7. **Top Categories** — Top 5 Tricount expense categories ranked by frequency (using custom categories when set and excluding generic `OTHER` unless it is the only category), showing both expense count and total spent.
8. **Monthly Rhythm & Habits** — Interactive monthly SVG bar chart, peak/quietest months, weekday breakdown, and longest consecutive spending streak.
9. **Daily Consistency (*Constancia diaria*)** — 12 Monday-first mini-calendars with quantile spend heat levels, active-day and record-streak KPIs, streak highlighting, and interactive day-tap details.
10. **Financial Personality (*Personalidad financiera*)** — 4-letter financial personality code (`{E,C}{F,D}{R,P}{G,M}`), archetype title and tagline, and 4 bipolar percentage trait bars adapting cleanly for solo, couple, and group Tricounts.
11. **Thermal Receipt Summary, Web Share & PNG Export** — Group/couple archetype, key period highlights, net balance summary, and one-click native **Web Share API** (`Compartir` directly to WhatsApp, Instagram, or the OS share sheet on mobile) with automatic desktop **Clipboard PNG copy** (`Copiar`) and local PNG download fallback powered by HTML Canvas.

### Player Controls
- **Touch / Mouse**: tap the left 30% to go back, the right 70% to advance, and press-and-hold to pause (freezing both the progress bar and active GSAP timeline while showing the `EN PAUSA` indicator).
- **Desktop Polish**: reactive ambient backdrop behind the 9:16 story frame that adapts to each slide's palette, external side navigation arrows (`←` / `→`) flanking the frame, and a subtle keyboard shortcuts footer legend.
- **Keyboard**: `←` (previous), `→` (next), `Space` or `P` (pause / resume with the `EN PAUSA` indicator), `C` (toggle chapters drawer), `Home` / `End` (jump to first / last slide), and `M` (mute / unmute audio).
- **Web Share & PNG Export**: native **Web Share API** (`Compartir` directly to WhatsApp, Instagram, or the OS share sheet on mobile), automatic desktop **Clipboard PNG copy** (`Copiar`), and local PNG download fallback on the summary card.
- **Procedural Soundtrack**: synthesized 100% offline via the Web Audio API; unlocks on first interaction, toggles via the header **sound button** or `M`, and starts muted when opened with `?mute=1` (or `?mute`, `?sound=0`, `?audio=0`).

---

## Requirements

- **Python 3.11+**
- **[`uv`](https://docs.astral.sh/uv/)** for dependency management and running scripts.

Sync project dependencies (`requests`, `cryptography`, and `Jinja2`):

```bash
uv sync
```

---

## Quick Start

### 1. Preview with Mock Data (No API Required)

Generate a complete Wrapped using deterministic sample couple expenses:

```bash
# Default 2026 theme (Editorial Op-Art & Retro Receipt — 11 stories)
uv run build_wrapped.py --mock

# List all available annual themes
uv run build_wrapped.py --list-themes
```

Open the generated `output/tricount_wrapped.html` file in any browser.

### 2. Build from a Public Tricount

Pass your shared Tricount URL (or its public identifier key) and target year:

```bash
# Fetch by public URL for a specific year
uv run build_wrapped.py --url "https://tricount.com/<YOUR_KEY>" --year 2026

# Fetch by public key across the entire history
uv run build_wrapped.py --key "<YOUR_KEY>" --year all
```

### 3. Rebuild from a Previously Downloaded JSON

Once `data/raw_tricount.json` is saved locally, you can rebuild the report without hitting the API again (for example, after tweaking aliases or changing the period):

```bash
uv run build_wrapped.py --input data/raw_tricount.json --year 2026 --aliases aliases.json
```

---

## CLI Options (`build_wrapped.py`)

| Option | Default | Description |
| :--- | :--- | :--- |
| `-V`, `--version` | — | Print the project version and exit. |
| `--url <URL>` | — | Public Tricount share URL to fetch before building the report. Mutually exclusive with `--key` and `--mock`. |
| `--key <KEY>` | — | Public Tricount identifier key to fetch before building the report. Mutually exclusive with `--url` and `--mock`. |
| `--input <PATH>` | `data/raw_tricount.json` | Path to save or read the raw Tricount JSON file. |
| `--year <YEAR \| all>` | Current year | Target year (e.g., `2026`) or `all` for full history. |
| `--aliases <PATH>` | — | Optional path to an aliases JSON file for normalizing custom expense categories. |
| `--mock` | `False` | Generate deterministic mock shared expenses without calling the API or reading `--input`. |
| `--mock-participants <N>` | `2` | Number of participants to generate in `--mock` mode (e.g., `3` for a group demo). |
| `--output <PATH>` | `output/tricount_wrapped.html` | Output path for the self-contained HTML report. |
| `--theme <THEME_ID>` | `2026-op-art` | Theme ID under `templates/themes/` to render the Wrapped story. |
| `--list-themes` | `False` | List available themes under `templates/themes/` and exit without loading Tricount data. |

---

## Standalone Fetcher & Anonymized Schema Inspector (`src/fetch_tricount.py`)

You can download raw Tricount data independently or inspect its JSON schema without exposing any private financial information:

```bash
# Download raw JSON (automatically follows pagination)
uv run src/fetch_tricount.py "https://tricount.com/<YOUR_KEY>" -o data/raw_tricount.json

# Inspect the schema in anonymized mode (no descriptions, participant names, or amounts)
uv run src/fetch_tricount.py --inspect-only
```

Additional flags include `--inspect` (fetch and print the anonymized schema), `--timeout <SECONDS>`, and `--user-agent <UA>` (also configurable via the `TRICOUNT_USER_AGENT` environment variable).

---

## Custom Category Normalization (`aliases.json`)

Standard Tricount categories (`FOOD_AND_DRINK`, `GROCERIES`, `TRAVEL`, etc.) are automatically translated to Spanish and prioritized below custom categories (`category_custom`). To merge differently worded custom category names under a single label in **Top Categories**, copy [`aliases.example.json`](aliases.example.json) to `aliases.json` and customize it:

```json
{
  "exact": {
    "compra mercadona": "mercadona",
    "cafe manana": "cafe"
  },
  "contains": {
    "mercadona": "mercadona",
    "uber eats": "comida a domicilio",
    "glovo": "comida a domicilio"
  }
}
```

- Normalization is case-insensitive, strips accents, and collapses redundant whitespace.
- `exact` matches are evaluated before `contains` substring rules.
- `aliases.json` is listed in `.gitignore` to keep your personal merchants and categories private.

---

## Financial Integrity Rules

- **Exact monetary arithmetic**: all calculations use `decimal.Decimal` — never `float`.
- **Real expense date**: all time-based metrics use `RegistryEntry.date`, never the app creation timestamp (`created`).
- **Strict filtering**: reimbursements/settlements (`BALANCE`, `REIMBURSEMENT`, `SETTLEMENT`), incomes (`INCOME`), and non-active/deleted entries (`status != "ACTIVE"`) are excluded from expense analytics.
- **Sign convention**: automatically accounts for Tricount's negative sign convention on standard outflow expenses.

---

## Privacy

- All data fetching, analysis, and rendering happen **100% locally**.
- The generated HTML embeds all CSS, JavaScript, and report data inline — no third-party CDNs, external requests, or trackers.
- Sensitive paths (`data/`, `output/`, and `aliases.json`) are excluded in `.gitignore` so personal financial records are never committed.

---

## Project Structure

```text
TricountWrapped/
├── build_wrapped.py            # Single CLI entry point
├── assets/
│   └── demo.gif                # README preview generated from --mock
├── src/
│   ├── __init__.py             # Single-source runtime version
│   ├── fetch_tricount.py       # Anonymous bunq/Tricount session client & schema inspector
│   ├── models.py               # Domain models and Tricount JSON parser
│   ├── analytics.py            # Metrics engine, alias normalization, streaks, and archetypes
│   ├── mock_data.py            # Deterministic mock shared expenses generator
│   └── renderer.py             # Theme discovery & Jinja2 self-contained HTML renderer
├── templates/
│   ├── shell.html              # Theme-agnostic story shell & progress bar
│   ├── shell.css               # Shared player chrome, responsive layout & .tw-* pattern primitives
│   ├── player.js               # Shared TricountPlayer (navigation, pause/resume, Web Audio, declarative [data-count]/[data-w] & ctx.patterns)
│   ├── themes/
│   │   └── 2026-op-art/        # Editorial Op-Art & Retro Receipt theme (default, 11 slides: typewriter opener, 12 mini-calendars, 4-letter personality)
│   └── vendor/                 # Vendored offline GSAP 3 UMD bundle (SplitText, DrawSVG, CustomEase)
├── tests/
│   ├── test_fetch_tricount.py  # Fetcher, pagination, and anonymized inspector tests
│   └── test_wrapped.py         # Financial invariants, offline security, and theme contract tests
├── aliases.example.json        # Sample concept alias configuration
├── pyproject.toml              # Project configuration and dependencies (uv)
└── requirements.txt            # Synchronized dependency list
```

---

## Running Tests

Run the unit and integration test suite with `uv`:

```bash
uv run python -m unittest discover -s tests -v
```

## License

Distributed under the MIT License. See [LICENSE](LICENSE) for more information.
