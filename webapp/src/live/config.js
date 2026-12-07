// ── Live Results — configuration ─────────────────────────────────────────────
// Declares the active live election, its data sources, the prior-election baseline, and
// the projection/confidence parameters. Adding a future election = add an entry here +
// (if its feed isn't already in contract shape) an adapter.

const BASE = import.meta.env.BASE_URL || "/";

// Party -> group mapping for live jurisdictions (kept independent of App.jsx's PARTY map
// so the live modules stay self-contained / testable).
const GROUP_OF = {
  ALP: "alp",
  LP: "coalition", LNP: "coalition", NP: "coalition", CLP: "coalition",
  GRN: "greens",
  IND: "ind", CA: "ind", TEAL: "ind",
  ON: "one_nation",
};
// Party codes can carry a "#n" suffix when two candidates in a seat share a code
// (e.g. two independents: "IND", "IND#2") — the suffix only disambiguates.
export function baseParty(party) {
  return String(party || "").split("#")[0];
}
export function groupOf(party) {
  return GROUP_OF[baseParty(party)] || "other";
}

const COALITION_PARTIES = new Set(["LP", "LNP", "NP", "CLP"]);

// Victorian preference-flow assumptions for the FP->2PP fallback (used only before the VEC
// publishes a 2CP). Greens flow strongly to ALP; minors split roughly evenly.
const VIC_PREF_FLOWS = { grn_alp: 0.80, on_alp: 0.30, other_alp: 0.50, ind_alp: 0.50 };

export const LIVE_CFG = {
  prefFlows: VIC_PREF_FLOWS,
  coalitionParties: COALITION_PARTIES,
  groupOf,
  majority: 45,
  totalSeats: 88,
  calledMargin: 8,
  likelyMargin: 4,
  // Below this share of expected votes a seat is never labelled better than "In doubt".
  minCountedForLikely: 0.1,
  // A polled feed whose own timestamp is older than this is flagged as stale.
  staleAfterMs: 20 * 60_000,
};

// Registered feed sources. `url` is the same-origin (sample/proxy) or EC endpoint to fetch;
// `adapter` selects the raw->contract transform; `pollMs` 0 disables auto-polling.
export const LIVE_SOURCES = {
  sample_vic_2026: {
    id: "sample_vic_2026",
    jurisdiction: "vic",
    label: "Sample (VIC 2026)",
    url: `${BASE}live/sample-vic-2026.json`,
    adapter: "passthrough",
    pollMs: 0,
    baselineUrl: `${BASE}live/baseline-vic-2026.json`,
  },
  vec_vic_2026: {
    id: "vec_vic_2026",
    jurisdiction: "vic",
    label: "VEC Live",
    // Direct-to-VEC (only works if the endpoint serves CORS headers) —
    // confirmed on election night; see webapp/src/live/adapters/vec.js.
    url: `${BASE}live/sample-vic-2026.json`,
    adapter: "vec",
    pollMs: 90_000,
    baselineUrl: `${BASE}live/baseline-vic-2026.json`,
  },
  vec_proxy_2026: {
    id: "vec_proxy_2026",
    jurisdiction: "vic",
    label: "VEC results website",
    // The Live Feed Proxy workflow (.github/workflows/live-feed.yml) scrapes the
    // public VEC results website (scripts/fetch_live_vec_web.py; CC BY 4.0) — or
    // reads the VEC data feed via scripts/fetch_live_vec.py — and force-pushes the
    // snapshot to the live-feed branch. raw.githubusercontent.com serves it
    // with CORS: * — the primary election-night path (no CORS dependency on
    // the VEC). NOTE: raw.githubusercontent.com caches for ~5 minutes and
    // ignores query strings (verified Nov 2026), so this path can lag the
    // proxy by up to 5 minutes; the page shows the feed's own timestamp.
    url: "https://raw.githubusercontent.com/leifsmith01-ai/aus-poll/live-feed/live/vec-latest.json",
    adapter: "vec",
    pollMs: 90_000,
    baselineUrl: `${BASE}live/baseline-vic-2026.json`,
  },
};

// The election the Live tab tracks. `enabled` controls whether the tab is shown at all.
export const LIVE_CONFIG = {
  active: {
    id: "vic_2026",
    jurisdiction: "vic",
    label: "Live: VIC 2026",
    chamber: "Legislative Assembly",
    date: "28 November 2026",
    // Before liveFrom the tab shows the sample (labelled test data); from liveFrom it reads
    // the live proxy automatically — no redeploy or URL parameter needed on the night.
    sourceId: "sample_vic_2026",
    liveSourceId: "vec_proxy_2026",
    liveFrom: "2026-11-28T06:30:00Z",   // 5:30pm AEDT, half an hour before polls close
    baselineElectionId: "vic_2022",
    majority: 45,
    totalSeats: 88,
    // Off since the count finished (Dec 2026). Set back to true to show the tab again —
    // it still reads the last snapshot on the live-feed branch.
    enabled: false,
    cfg: LIVE_CFG,
  },
  sources: LIVE_SOURCES,
};

// Sample snapshots for the dev-only count-progression selector (0 -> 100 %).
export const SAMPLE_SNAPSHOTS = [
  { label: "0%", url: `${BASE}live/sample-vic-2026-000.json` },
  { label: "35%", url: `${BASE}live/sample-vic-2026-035.json` },
  { label: "80%", url: `${BASE}live/sample-vic-2026-080.json` },
  { label: "100%", url: `${BASE}live/sample-vic-2026-100.json` },
];
