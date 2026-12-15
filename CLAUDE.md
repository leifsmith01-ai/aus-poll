# CLAUDE.md — aus-poll Codebase Guide

This file is a reference for AI assistants working on the **aus-poll** repository. It covers project structure, development workflows, domain knowledge, and conventions you need to contribute effectively.

---

## Project Overview

**aus-poll** is an open-source, seat-by-seat Australian federal (and state) election modelling dashboard.

- **Purpose:** Interactive election night wall — live polling tracker, swing model, scenario builder
- **Live demo:** https://leifsmith01-ai.github.io/aus-poll/
- **Tech stack:**
  - Backend/pipeline: Python 3.x + SQLite
  - Frontend: React 18 + Vite (no backend at runtime — all data is baked in as JSON)
  - Deployment: GitHub Pages (frontend) + optional Vercel

---

## Repository Structure

```
aus-poll/
├── webapp/                        # Vite + React frontend dashboard
│   ├── src/
│   │   ├── App.jsx                # Main dashboard (10,000+ lines) — all modelling logic lives here
│   │   ├── main.jsx               # React entry point
│   │   └── data/
│   │       └── demographics.js    # ABS demographic overlays (Census SA1/SA2 data)
│   ├── index.html
│   ├── vite.config.js             # Base path = "/" for GitHub Pages
│   └── package.json               # react, react-dom, recharts, vite
├── pipeline/
│   ├── config.py                  # Election event IDs, file templates, party/seat constants
│   ├── download.py                # Downloads AEC CSV files from results.aec.gov.au
│   ├── parse.py                   # Parses AEC CSVs into Python dicts
│   ├── database.py                # SQLite schema initialisation, bulk loaders, query helpers
│   ├── export.py                  # Generates JSON files for the frontend (1,070 lines)
│   ├── backtest.py                # Model accuracy backtesting vs. 2022 actuals
│   ├── poll_aggregator.py         # Polling data aggregation (house effects, trend smoothing)
│   ├── state_download.py          # State/territory election downloads (NSW, QLD, WA, etc.)
│   ├── state_parse.py             # State election CSV parsing (1,095 lines)
│   ├── vec_download.py            # Victorian Electoral Commission downloads
│   ├── vec_parse.py               # VEC Excel file parsing (605 lines)
│   ├── fetch_demographics.py      # ABS Census data fetching
│   └── __init__.py
├── scripts/
│   ├── compute_calibration.py     # Generates data/calibration_report.txt
│   ├── update_s25_from_exports.py # Updates dashboard constants from export data
│   └── copy_data_to_frontend.py   # Copies JSON exports into webapp/src/data/
├── tests/
│   └── test_parse.py              # Unit tests for CSV parsing functions
├── data/
│   ├── polls/
│   │   ├── aggregated.json        # BludgerTrack-style poll aggregation with house effects
│   │   ├── bludgertrack.json      # Historical polling tracker data
│   │   ├── vic_polls.json         # Victorian state polling (auto-scraped)
│   │   └── {nsw,qld,wa,sa}_polls.json  # Other state polls (scraped once a Wikipedia page exists)
│   ├── calibration_report.txt     # Model accuracy report (2PP predictions vs. actuals)
│   ├── raw/                       # Downloaded AEC/VEC files (gitignored, except VEC Excels via LFS)
│   │   └── vic/202211/            # Victorian 2022 Excel files — stored in Git LFS
│   └── processed/                 # Intermediate files (gitignored)
├── main.py                        # Pipeline orchestrator (587 lines)
├── requirements.txt               # Python dependencies
├── schema.sql                     # Federal election SQLite schema
├── vec_schema.sql                 # Victorian election schema (incl. LC region tables)
├── state_schema_template.sql      # Parameterised template for the 7 non-VIC state schemas
│                                  #   (rendered by pipeline.database.build_state_schema_sql)
├── vercel.json                    # Vercel deployment config
├── PLAN.md                        # Detailed development roadmap (9,000+ lines)
├── README.md
└── .gitattributes                 # Git LFS config for VEC Excel files
```

**What is gitignored:**
- `data/raw/` (downloaded AEC CSVs — large, reproducible)
- `data/processed/` (intermediate pipeline outputs)
- `data/exports/` (large national JSON exports — generated locally)
- `data/elections.db` (SQLite database — generated locally)

**What is committed:**
- `data/polls/` (poll aggregation JSON files — manually curated)
- `data/calibration_report.txt`
- `data/raw/vic/202211/` Excel files via Git LFS

---

## Development Setup

### Python (pipeline)

```bash
python -m venv venv
source venv/bin/activate        # Windows: venv\Scripts\activate
pip install -r requirements.txt
```

Key dependencies: `requests`, `pandas`, `openpyxl`, `geopandas`, `shapely`, `fastapi`, `pytest`

### Node.js (frontend)

```bash
cd webapp
npm install
npm run dev        # Dev server at http://localhost:5173/
npm run build      # Outputs to webapp/dist/
```

---

## Running the Pipeline

The pipeline runs in four stages: **download → parse → load DB → export JSON**.

```bash
# Full pipeline for a single year
python main.py --year 2022

# Multiple years at once
python main.py --year 2019 2022

# Skip download (use existing files in data/raw/)
python main.py --year 2022 --skip-download

# Only regenerate JSON exports (database already populated)
python main.py --year 2022 --export-only

# Force re-download even if files exist
python main.py --year 2022 --force-download

# List locally available files
python main.py --list-files

# Verbose logging
python main.py --year 2022 -v
```

### State/territory elections

State elections use YYYYMM election IDs (e.g., `202211` = November 2022).

```bash
# Victorian state election
python main.py --state vic --year 202211

# NSW 2023
python main.py --state nsw --year 202303

# QLD 2024
python main.py --state qld --year 202410

# WA 2025
python main.py --state wa --year 202503
```

Supported `--state` values: `vic`, `nsw`, `qld`, `wa`, `sa`, `tas`, `act`, `nt`

---

## Testing

```bash
python -m pytest tests/ -v        # pipeline (parsing, schemas, scraper, VEC)
cd webapp && npm test             # baseline-alignment suite (vitest)
```

The vitest suite (`webapp/src/__tests__/baseline-alignment.test.jsx`) asserts
that every model at zero swing reproduces the actual election result — no seat
flips and the documented tallies hold (federal 2025 ALP 94, VIC 2022 ALP 56 /
Coalition 28, NSW 2023 ALP 45, QLD 2024 LNP 52, WA 2025 ALP 46).
The Victoria model's baseline is the **2026** result (`webapp/src/data/vic_2026_results.js`,
built by `scripts/build_vic_2026_baseline.py` from a VEC website scrape; seats marked
`provisional` were not yet declared by the VEC when it was built, even if their
distribution of preferences was published). The 2022 model
(`VIC_SEATS_2022`, `VIC_BASELINE_2022`) is kept for the poll-consistency/ON suites, the Live
tab's polls benchmark and the Legislative Council projection. Refresh the 2026 data with
`python scripts/fetch_live_vec_web.py --out X` then
`python scripts/build_vic_2026_baseline.py X --allow-provisional --js webapp/src/data/vic_2026_results.js`. Run it after
ANY change to the model functions, calibration constants, seat data, or
`state_seat_fp.js`; the Pages deploy workflow runs it as a gate.

Zero-swing alignment alone cannot catch a model that is right at the baseline and
drifts as the scenario moves, so `vic-poll-consistency.test.jsx` pins the VIC model
to external ground truth: the pollsters' own published 2PP, computed by them from
the same primaries the model is handed. It asserts no systematic lean over every
poll in `vic_polls.json` (and separately over the high-One-Nation subset), that the
seat engine's internal 2PP matches the dashboard's headline card, and that "Apply
latest polls" lands within 2.5pp of the recency-weighted published figure. If a
preference-flow or sourcing change puts a thumb on the scale, this suite fails
where the baseline suite would not. `vic-on-scenarios.test.jsx` and
`state-on-scenarios.test.jsx` cover ON-surge behaviour per jurisdiction.

`seat-distribution.test.jsx` covers the uncertainty engines. `computeSeatDistribution()`
is a seeded Monte Carlo, so the suite pins structural properties rather than values:
determinism across calls, party counts partitioning the chamber, ordered percentiles,
the point projection falling inside each party's 90% interval, ranges widening with σ,
and each seat's confidence band matching the group the seat table projects. It also
asserts the simulation agrees with the analytic `computeUncertainty()` on Labor at every
σ the slider offers — the guard that keeps the two engines from drifting apart. Run it
after any change to `resolveSeatContest()`, the σ constants, or either engine.

Tests are in `tests/test_parse.py` and cover the AEC CSV parsing functions using synthetic data:
- `_iter_aec_csv` — skips AEC metadata header rows
- `parse_candidates` — candidate list parsing
- `parse_polling_places` — booth lat/lon parsing
- `parse_first_preferences` — FP votes by booth × candidate
- `parse_tcp` — two-candidate preferred parsing

Always run tests before committing changes to `pipeline/parse.py`.

---

## Key Files Reference

| File | Lines | Role |
|------|-------|------|
| `webapp/src/App.jsx` | ~10,000 | Entire React dashboard; all modelling constants and seat computation |
| `pipeline/config.py` | ~600 | Election event IDs, file templates, party abbreviations, seat constants |
| `pipeline/database.py` | ~1,165 | SQLite schema init, bulk loaders, query helpers |
| `pipeline/export.py` | ~1,070 | JSON generation for frontend consumption |
| `pipeline/state_parse.py` | ~1,095 | State election CSV parsing |
| `pipeline/poll_aggregator.py` | ~695 | Polling aggregation, house effects, preference flows |
| `pipeline/backtest.py` | ~582 | Model accuracy testing |
| `pipeline/vec_parse.py` | ~605 | VEC Excel parsing |
| `main.py` | ~587 | Pipeline orchestrator with argparse CLI |
| `PLAN.md` | ~9,000 | Detailed roadmap for primary-vote-based methodology upgrade |

---

## Configuration: `pipeline/config.py`

### Election event IDs

AEC assigns an integer event ID to each election used in all filenames and URLs:

| Year | Event ID | Date |
|------|----------|------|
| 2025 | 31496 | 3 May 2025 |
| 2022 | 27966 | 21 May 2022 |
| 2019 | 24310 | 18 May 2019 |
| 2016 | 20499 | 2 July 2016 |

### Adding a new election

Add an entry to `ELECTIONS` in `pipeline/config.py`:

```python
ELECTIONS[2028] = {
    "event_id": 34000,           # replace with actual AEC event ID
    "name": "2028 Australian Federal Election",
    "date": "2028-05-XX",
    "results_base_url": "https://results.aec.gov.au/34000/Website/Downloads",
}
```

Then run `python main.py --year 2028`.

### 2025 file format changes

The 2025 AEC results split first-preference files per state. The `config.py` handles this via `file_overrides`:

```python
"file_overrides": {
    "first_preferences": [
        "HouseStateFirstPrefsByPollingPlaceDownload-31496-NSW.csv",
        # ... one per state/territory
    ],
    "division_first_prefs": "HouseFirstPrefsByCandidateByVoteTypeDownload-31496.csv",
    "division_tcp":         "HouseTcpByCandidateByVoteTypeDownload-31496.csv",
    "enrolment":            "GeneralEnrolmentByDivisionDownload-31496.csv",
}
```

When a `file_overrides` key is a list, the pipeline downloads all files and merges them before parsing.

---

## Database Schemas

### Federal elections (`schema.sql`)

Tables: `elections`, `states`, `divisions`, `candidates`, `polling_places`, `first_preferences`, `tcp`, `dop`

- `first_preferences` is booth-level: `(election_id, division_id, polling_place_id, candidate_id, vote_type, votes)`
- `tcp` (two-candidate preferred): booth × candidate
- `dop` (distribution of preferences): count-by-count preference flows per division

### State-specific schemas (`state_schema_template.sql`)

The seven non-VIC state/territory schemas (NSW, QLD, WA, SA, TAS, ACT, NT) are rendered from the single parameterised template `state_schema_template.sql` by `pipeline.database.build_state_schema_sql(state_ab)` (the former per-state `nsw_schema.sql` etc. files have been deleted). Tables are prefixed by the state code: `nsw_elections`, `nsw_districts`, `nsw_candidates`, etc.

Template conditional blocks (`-- @if <flag>` … `-- @endif`) select per-state variations: `preferential` vs `hare_clark` (TAS/ACT), NT's optional-preferential `exhausted_votes` columns, booth-level tables, and Legislative Council (`lc`) upper-house tables for the bicameral states NSW/WA/SA (`{p}_lc_elections`, `{p}_lc_groups`, `{p}_lc_group_votes`, `{p}_lc_members_elected`). `tests/test_state_schema.py` verifies rendering for all 7 states.

State election IDs use YYYYMM format (e.g., `202303` for March 2023 NSW election). This avoids collision with federal event IDs.

### Victorian schema (`vec_schema.sql`)

Covers both chambers:
- Lower house: 88 electorates
- Upper house (Legislative Council): 8 regions × 5 members — `vic_lc_regions`, `vic_lc_groups`, `vic_lc_group_votes`, `vic_lc_members_elected`
- VEC tables: `vic_elections`, `vic_districts`, `vic_candidates`

---

## Frontend Architecture (`webapp/src/App.jsx`)

The entire dashboard is a single React component file (~10,000 lines). There is no backend at runtime — all election data is embedded as JavaScript constants or loaded from `webapp/src/data/`.

### Key sections in App.jsx

| Approx. lines | Section |
|---------------|---------|
| 1–320 | Imports, style constants (`STYLES` object — must be module scope), party colour maps |
| 320–800 | Election data constants: `SEAT_FP_2022`, `SEAT_FP_2025`, `ON_FP_2022`, `ON_FP_2025`, teal seat lists |
| 800–1,469 | Polling data (`POLLING_DATA`), preference flow constants, `computeModelledSeats()` |
| 1,469–2,567 | Seat-level computation: swing calculations, 2PP projections, uncertainty bands |
| 2,567–3,500 | Dashboard UI: seat table, polling chart, scenario controls |
| 3,500+ | State election views, map components, helper hooks |

### Important: `STYLES` must be at module scope

A previous bug caused a white screen when `STYLES` was defined inside the component. **Always keep `STYLES` at module (top-level) scope**, not inside a function or component.

### Modelling conventions in App.jsx

- **Primary-vote-based 2PP:** The model uses per-seat first-preference baselines rather than uniform national swing (UNS). See `PLAN.md` for the full methodology.
- **`computeModelledSeats()`:** Central function that takes polling inputs and returns projected 2PP for every seat.
- **Teal seats:** 6 identified — Warringah, Wentworth, Bradfield, Mackellar, Kooyong, Goldstein. Handled separately with teal-specific preference flows.
- **`ON_FP_2022` / `ON_FP_2025`:** Per-seat One Nation first preference constants for regional strongholds (e.g., Hunter 16.4%, Hinkler 13.8%).
- **NaN propagation guard:** Seats where `hasTeal && hasAlp` used to produce NaN. Always guard against NaN in 2PP calculations, especially in independent/ALP race branches.

### Model tab layout

The Model tab is the landing page (`activeTab` defaults to `"model"`). The federal,
Victorian and generic state views share module-scope presentation components:
`CompositionPanel` (projected bar, thin last-result strip, per-party change cards),
`SeatChangesPanel` (every changed seat as a chip, grouped by gaining party, dot = party
losing it), `SeatRangePanel`, and `Collapsible` (wraps the analytic Labor cross-check
and the σ / elasticity controls as "Uncertainty settings", folded by default).
`HeroBanner` follows the model on screen: federal by default, Victoria's own counts
when the Victorian model is selected, and hidden for the other state models.

### Uncertainty: two engines, one contest resolver

`resolveSeatContest(seat, useElasticity)` is the single place that decides which race a
seat actually is: the deciding axis, the two contending groups, the per-seat σ
components, and `alpSide` (+1 Labor is the projected winner, −1 Labor is the challenger,
0 Labor is not a contender). Both uncertainty engines consume it, which is what keeps
them consistent:

- **`computeUncertainty()`** — analytic, Labor-only. A 50×50 grid over national swing ×
  correlated preference-flow shift, plus a within-state covariance term. Drives the
  "Seat-count uncertainty" panel and the seat table's ALP% column.
- **`computeSeatDistribution()`** — seeded Monte Carlo (mulberry32, 2,000 draws) over the
  same error components, tallying the winning *group* per seat per draw. Produces
  per-party seat ranges, per-seat probabilities across all groups, the
  Safe/Likely/Lean/Toss-up bands (`SEAT_BANDS`, `IN_PLAY_P`), and P(majority)/P(hung)
  from one joint set of draws. Drives `SeatRangePanel`, the `TallyBar`/`GroupDeltaCards`
  ranges, `HeroBanner`, the seat tables' Confidence column and "In play" filter, and
  `SeatOutcomeOdds` in the expanded seat rows.

The seed is fixed deliberately: the simulation must be a pure function of its inputs, or
an unchanged scenario would show different ranges on every React render.

Before `resolveSeatContest()` existed, `computeUncertainty()` read every non-classic seat
as "winner vs Labor", giving Labor ~50% in teal-vs-Liberal seats such as Bradfield and
Goldstein and running about 2.6 seats high on the federal projection. The 2025 baseline
now reports Labor at ~91.7 seats, not ~94.4; a **median below the seat table's point count
is expected**, not a bug — a party holding a stack of marginals wins fewer of them than it
holds once the seats are allowed to move.

---

## Election Domain Knowledge

### Australian electoral system

- **House of Representatives:** 151 seats, preferential voting, single-member electorates (divisions)
- **Two-candidate preferred (2PP):** Each seat is counted as ALP vs. Coalition (or occasionally ALP vs. Independent/Teal)
- **First preferences (FP):** Primary votes before preference distribution
- **Distribution of preferences (DOP):** Count-by-count elimination of minor candidates

### Key preference flow constants (`DEFAULT_PREF_FLOWS`, 2025 AEC DOP)

These are the 2025 defaults actually used in `poll_aggregator.py` / `PREF_FLOWS_2025`:

| Group | →ALP flow (2025) |
|-------|------------------|
| Greens (GRN) | ~81.0% |
| Teal independents | ~62.0% |
| One Nation (ON) | ~25.5% (74.5% to Coalition) |
| Other minor | ~50% |

**Sourcing an ON rise (`extraCoalCutFor`, `MODEL_PARAMS.onFromCoalShare`):** a rising
ON primary has to come from somewhere. When only the ON slider moves, the model
charges `onFromCoalShare` of the rise to the Coalition — otherwise ON's ~75%
back-flow inflates Coalition 2PP. It must charge only the part the entered primaries
leave **unsourced**: when the primaries come from a poll, the Coalition and the
minor-party residual are already reported, and cutting again double-counts the surge
and moves ex-Coalition vote into the residual "other" pool, which preferences ~43% to
ALP against ON's ~25%. On the Aug 2026 VIC polling that unconditional cut was worth
+4.3pp of ALP 2PP and 15 seats. Any change here must keep
`vic-poll-consistency.test.jsx` green.

**Per-seat ON dispersion (`MODEL_PARAMS.onDispersionFloor`):** the seat-level ON priors
were measured where ON polled 1–5%, so their spread (16x across VIC districts) is
mostly candidate-availability and rounding noise. `logitShiftOnFp`'s `kappa` shrinks
that displacement as the statewide ON vote grows; without it a 22% statewide ON
projected 42% in a single district and threw most of the chamber into ON finals.

**One Nation → ALP has shifted every election** (AEC DOP; Antony Green): 2016 ~49.6%,
2019 34.7%, 2022 35.7%, 2025 25.5% (the highest-ever flow to the Coalition). A rising ON
primary therefore favours the Coalition, not Labor. The 2026 Farrer by-election (ON won
the seat on strong Coalition→ON preferences) is additional validation — note that an
ON-vs-Independent final is not yet modelled (only ON-vs-ALP and ON-vs-Coalition).

### AEC data files (per election)

| File key | AEC filename pattern | Description |
|----------|---------------------|-------------|
| `candidates` | `HouseCandidatesDownload-{id}.csv` | All candidates, parties, elected status |
| `polling_places` | `GeneralPollingPlacesDownload-{id}.csv` | All booths with lat/lon |
| `first_preferences` | `HouseFirstPrefsByPollingPlaceDownload-{id}.csv` | FP votes by booth × candidate |
| `tcp` | `HouseTcpByCandidateByPollingPlaceDownload-{id}.csv` | TCP votes by booth × candidate |
| `dop` | `HouseDopByDivisionDownload-{id}.csv` | Full preference distribution by division |
| `division_first_prefs` | `HouseDivisionFirstPrefsByStateByVoteTypeDownload-{id}.csv` | Division-level FP by vote type |
| `division_tcp` | `HouseTcpByCandidateByDivisionDownload-{id}.csv` | Division-level TCP totals |

### AEC CSV format quirk

AEC CSVs have multi-line metadata headers before the actual column headers. `pipeline/parse.py`'s `_iter_aec_csv()` handles stripping these. Any new parser must use this helper or replicate its logic.

---

## Polling Data

Poll data lives in `data/polls/`:

- **`aggregated.json`:** BludgerTrack-style aggregated poll with house effects applied for each pollster (Newspoll, RedBridge, DemosAU, etc.)
- **`bludgertrack.json`:** Historical polling tracker with ALP 2PP estimates over time
- **`vic_polls.json`:** Victorian state polling
- **`nsw_polls.json` / `qld_polls.json` / `wa_polls.json` / `sa_polls.json`:** Other state polls. Same schema as `vic_polls.json` but with state-specific Coalition keys (`lp`+`np` NSW, `lnp` QLD, `lp`+`nat` WA, `lp` SA). `pipeline/poll_scraper.py`'s `STATE_SCRAPER_REGISTRY` scrapes each state's Wikipedia polling page, soft-skipping states whose next-election page doesn't exist yet. The frontend Polls tab has a jurisdiction switcher (Federal/VIC/NSW/QLD/WA/SA) rendering these files directly (`POLLS_TAB_JURISDICTIONS` in App.jsx).

### Seat-level betting odds (`data/polls/vic_seat_odds.csv`)

Australian bookmakers (Sportsbet, TAB) refuse connections from outside Australia, so
district markets cannot be fetched by the scheduled job or from a cloud session — do
not try to work around the location block. Seat prices are entered by hand in
`data/polls/vic_seat_odds.csv` (one row per runner per bookmaker; the file's header
comments document the columns). `pipeline/betting_odds.py`'s `load_seat_odds()` removes
each bookmaker's overround, averages across bookmakers, checks district names against
`config.VIC_DISTRICTS`, and `attach_vic_seat_odds()` writes the result to
`state_elections.vic.seats` in `betting_odds.json` whichever source supplied the
headline markets. The frontend reads it as `VIC_SEAT_MARKETS`: the Market column and
`SeatMarketOdds` block in the Victorian seat table, and the "Victoria — seat betting"
panel on the Markets tab. Smarkets lists only the statewide "Winning Party" market.

### House effects in `poll_aggregator.py`

`poll_aggregator.py` applies per-pollster house effect corrections and trend-smoothing before producing the aggregated poll estimate. When modifying or extending polling logic:

1. Check `data/polls/aggregated.json` for the expected output schema
2. House effects are defined as constants at the top of `poll_aggregator.py`
3. Preference flows (GRN→ALP, ON→ALP, etc.) are also defined there

---

## Handling Redistributions

Electoral boundaries change between elections. The pipeline handles this by versioning boundaries:

- Each election's data uses that election's division IDs and boundaries
- When a redistribution occurs, new `electoral_boundaries` rows are inserted with the new boundary version
- The frontend selects boundaries by `(election_id, boundary_version)`

Do not assume division IDs are stable across elections — always join through election-specific boundary tables.

---

## Git Workflow

- **Branch strategy:** Feature branches, merged via PRs
- **PR references:** Commit messages reference PR numbers (e.g., `Merge pull request #50`)
- **Commit style:** Imperative, descriptive subject lines. Examples:
  - `Fix NaN propagation in hasTeal && hasAlp seat branch`
  - `Review and improve Victorian election model — methodology + technical fixes`
  - `Fix independent seats falsely showing as changed at 2025 baseline`
- **Tests:** Always run `python -m pytest tests/ -v` before submitting a PR

---

## Deployment

### GitHub Pages (primary)

`.github/workflows/deploy-pages.yml` builds and publishes the site on every push
to `main` (including the data auto-commits, which intentionally do NOT carry
`[skip ci]`). The Pages build runs `npx vite build --base=/aus-poll/`;
`vite.config.js` keeps `base: '/'` for Vercel. The workflow also runs the
baseline-alignment test suite (`npm test`) before deploying.

One-time repo setting: Settings → Pages → Source = "GitHub Actions".

The frontend is fully static — no API calls at runtime. All election data is embedded.

### Scheduled data automation

| Workflow | Schedule | Updates |
|----------|----------|---------|
| `update-polls.yml` | Mon 02:00 UTC | Wikipedia poll scrape → `bludgertrack.json` + all `{st}_polls.json` (states without a Wikipedia page yet soft-skip), federal + per-state aggregation, webapp copies (incl. bludgertrack — the Polls tab renders from it — plus leaders + state polls) |
| `fetch-odds.yml` | Daily 01:00 UTC | `betting_odds.json` — cascade Betfair → Smarkets (keyless, primary live source) → The Odds API → manual (fails red if a fetch errored; The Odds API carries no AU election markets) |
| `update-model-constants.yml` | Monthly (1st) | `SEAT_RESIDUAL_MAP`/`SEAT_DEMO_MULT` injected into App.jsx |
| `update-economics.yml` | Monthly (2nd) | ABS/RBA indicators → `economics.json` |
| `data-health.yml` | Tue 03:00 UTC | Freshness assertions — a red run means a data workflow silently stopped (stale VIC polls are a hard failure until the Nov 2026 election) |
| `generate-state-fp.yml` | manual only | `webapp/src/data/state_seat_fp.js` (run after a state election is loaded) |
| `live-feed.yml` | manual only (the 2026 schedule was removed after the count; the Live tab is off via `LIVE_CONFIG.active.enabled`) | Election-night proxy, logic in `scripts/live_feed_loop.sh`; the Live tab switches to it by itself at `LIVE_CONFIG.active.liveFrom`. Election-night proxy for the Live tab's `vec_proxy_2026` source; force-pushes snapshots to the `live-feed` branch. Mode `website` (default) scrapes the public VEC results website with `scripts/fetch_live_vec_web.py` (CC BY 4.0 — credit "© Victorian Electoral Commission"); `rehearsal-2022` replays the real 2022 site as a night in progress; `rehearsal-feed` / `feed-url` use the restricted data feed via `scripts/fetch_live_vec.py`. See `webapp/src/live/README.md` |

**Live tab model (`webapp/src/live/`):** projections are booth-matched (tonight's booths
vs the same booths in 2022, from `data/live/vic_2022_booths.json` — rebuild with
`scripts/build_live_booth_baseline.py`; `baseline-vic-2026.json` comes from
`scripts/generate_live_sample.py` using the official 2022 2CP file), the 2CP comes from tonight's observed preference
flows, and uncounted Labor-v-Coalition seats move by the swing seen so far. The tab's
"Count so far vs the polls" panel compares against `computeVicPollsModel()`, which must
stay independent of the live count. A declared member (website "Elected member" / feed `Elected`) overrides the indicative
2CP. Tests: `tests/test_fetch_live_vec.py`, `tests/test_fetch_live_vec_web.py`,
`webapp/src/__tests__/live-engine.test.js`, `node webapp/scripts/live-check.mjs`.

Conventions for these workflows: `data/polls/` is the source of truth and webapp
copies are derived; commit steps stage first then use `git diff --cached --quiet`
(plain `git diff` misses newly created files); all share the `data-autocommit`
concurrency group; the DB cache path is `data/aec_elections.db` (matches
`config.DB_PATH` — not `data/elections.db`).

### Vercel (alternative)

`vercel.json` configures:
- Build: `npm install && npm run build` (run from `webapp/`)
- Output: `dist`
- Rewrites: `/*` → `/index.html` (SPA routing)

The Vercel project's dashboard sets **Root Directory = `webapp`**, and Vercel
runs the root `vercel.json`'s commands *inside* that directory. Its
`buildCommand`/`outputDirectory` must therefore stay relative to `webapp/` —
do not prefix them with `webapp/` or `cd webapp` (that fails with ENOENT, as
there is no `webapp/webapp`).

---

## Model Accuracy

`data/calibration_report.txt` contains per-seat 2PP prediction errors from backtesting (`scripts/compute_calibration.py`).

The headline "±0.05% error" on ALP/Coalition seats is the **in-sample fitted residual** (the per-seat calibration offsets are fitted to the 2025 result, so near-zero error at zero swing is by construction). The honest predictive-skill figure is the **leave-one-out MAE of ~1.4pp** reported by `compute_calibration.py`. The model skips non-ALP/Coalition races (e.g., Greens vs. Teal contests).

To regenerate:
```bash
python scripts/compute_calibration.py
```

---

## PLAN.md Reference

`PLAN.md` (~9,000 lines) contains the detailed specification for the **primary-vote-based methodology upgrade** — replacing uniform national swing with per-seat first-preference baselines. Key sections:

- **Rationale:** Why primary-vote approach is more accurate than UNS
- **`SEAT_FP_2025` & `SEAT_FP_2022` constants:** Per-seat primary baselines to embed in App.jsx
- **`getSeatFpBaseline()` helper:** Looks up baseline by seat name and year
- **`computeModelledSeats()` changes:** Unified primary-based computation flow
- **Uncertainty bands:** Should be centred on modelled 2PP, not historical 2PP
- **Seat override UI:** Shows historical context when user adjusts individual seats
- **App.jsx line references:** Changes keyed to specific line numbers (~320, ~1469, ~2567, etc.)

When implementing changes from PLAN.md, locate the referenced sections in App.jsx and follow the specified approach precisely.
