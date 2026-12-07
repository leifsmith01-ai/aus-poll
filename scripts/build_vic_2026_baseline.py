"""Build the 2026 Victorian baseline from the VEC results website.

Reads a results snapshot written by scripts/fetch_live_vec_web.py (the scraper the Live
tab used) and writes data/vic_2026_baseline.json: for every district, the winner, the
final two and their 2CP split, the margin, and first preferences grouped the way the
Victoria model groups them (alp, coal, grn, ind, on, other); plus statewide primaries.

It refuses to write while any seat is unsettled: no declared winner, no 2CP count, or a
3-candidate count (the VEC's sign that the winner depends on its full distribution of
preferences). Pass --allow-provisional to write anyway, with those seats flagged.

Typical use, once the VEC has declared every district:

    python scripts/fetch_live_vec_web.py --out work/vic2026.json
    python scripts/build_vic_2026_baseline.py work/vic2026.json

Source: Victorian Electoral Commission results website, © Victorian Electoral
Commission, CC BY 4.0.
"""

import argparse
import json
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT / "scripts"))
import fetch_live_vec as core  # noqa: E402  (party codes and groups shared with the scraper)

DEFAULT_OUT = REPO_ROOT / "data" / "vic_2026_baseline.json"

# core.group_of() -> the Victoria model's primary-vote keys (VIC_SEAT_FP_2022 et al.).
MODEL_KEY = {"alp": "alp", "coalition": "coal", "greens": "grn", "one_nation": "on", "ind": "ind"}


def base_party(code: str) -> str:
    """Seat-local codes are unique per seat (IND, IND#2, ...); drop the suffix."""
    return str(code).split("#")[0]


def grouped_fp(fp_rows: list) -> tuple[dict, int]:
    """First preferences -> ({model key: % of formal}, formal votes)."""
    formal = sum(r.get("votes") or 0 for r in fp_rows)
    out = {k: 0.0 for k in ("alp", "coal", "grn", "ind", "on", "other")}
    if formal <= 0:
        return out, 0
    for r in fp_rows:
        key = MODEL_KEY.get(core.group_of(r["party"]), "other")
        out[key] += 100.0 * (r.get("votes") or 0) / formal
    return {k: round(v, 1) for k, v in out.items()}, formal


def seat_record(s: dict) -> tuple[dict, list[str]]:
    """One district -> (record, problems that make it unsettled)."""
    problems = []
    fp, formal = grouped_fp(s.get("fp") or [])
    t = s.get("tcp") or {}
    pair = t.get("pair") or []
    votes = t.get("votes") or {}
    rec = {"name": s["name"], "fp": fp, "formal": formal,
           "enrolment": s.get("enrolment"), "countedPct": s.get("countedPct")}

    if s.get("tcpState") == "three_cp":
        problems.append("3-candidate count (awaiting the VEC's distribution of preferences)")
    elif s.get("tcpState") == "withheld":
        problems.append("2CP removed by the VEC (final two unclear until the distribution of preferences)")
    if len(pair) == 2 and all(votes.get(p) is not None for p in pair):
        a, b = pair
        tot = votes[a] + votes[b]
        win, lose = (a, b) if votes[a] >= votes[b] else (b, a)
        pct_win = 100.0 * votes[win] / tot if tot else 50.0
        rec.update({
            "winner": {"party": base_party(win), "name": (t.get("names") or {}).get(win)},
            "tcp": [{"party": base_party(win), "pct": round(pct_win, 2)},
                    {"party": base_party(lose), "pct": round(100.0 - pct_win, 2)}],
            "margin": round(2 * pct_win - 100.0, 2),     # gap between the final two, as _VS uses
        })
    elif not problems:
        problems.append("no 2CP count")

    # A declared member overrides the indicative 2CP; flag any disagreement.
    if s.get("elected"):
        elected = base_party(s["elected"])
        if rec.get("winner") and rec["winner"]["party"] != elected:
            problems.append(f"declared {elected} but the 2CP leader is {rec['winner']['party']}")
        rec["declared"] = elected
    else:
        problems.append("not yet declared")
    return rec, problems


def build(snapshot: dict) -> tuple[dict, dict]:
    seats, unsettled, state_fp = [], {}, {}
    for s in sorted(snapshot.get("seats") or [], key=lambda x: x["name"]):
        rec, problems = seat_record(s)
        if problems:
            rec["provisional"] = problems
            unsettled[s["name"]] = problems
        seats.append(rec)
        for r in s.get("fp") or []:
            key = MODEL_KEY.get(core.group_of(r["party"]), "other")
            state_fp[key] = state_fp.get(key, 0) + (r.get("votes") or 0)
    total = sum(state_fp.values()) or 1
    tally = {}
    for rec in seats:
        party = rec.get("declared") or (rec.get("winner") or {}).get("party")
        if party:
            tally[party] = tally.get(party, 0) + 1
    out = {
        "election": "vic_2026",
        "date": "28 November 2026",
        "source": "Victorian Electoral Commission results website, © Victorian Electoral Commission, CC BY 4.0",
        "asAt": (snapshot.get("meta") or {}).get("asAt"),
        "final": not unsettled,
        "statewide_fp": {k: round(100.0 * state_fp.get(k, 0) / total, 1)
                         for k in ("alp", "coal", "grn", "ind", "on", "other")},
        "seat_tally": dict(sorted(tally.items(), key=lambda kv: -kv[1])),
        "seats": seats,
    }
    return out, unsettled


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("snapshot", help="results JSON written by scripts/fetch_live_vec_web.py")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--allow-provisional", action="store_true",
                    help="write even if some seats are not settled (they are flagged)")
    args = ap.parse_args(argv)

    snapshot = json.loads(Path(args.snapshot).read_text(encoding="utf-8"))
    n = len(snapshot.get("seats") or [])
    if n != 88:
        print(f"expected 88 districts, the snapshot has {n}", file=sys.stderr)
        return 1
    out, unsettled = build(snapshot)
    print(f"statewide primaries: {out['statewide_fp']}")
    print(f"seats: {out['seat_tally']}")
    if unsettled:
        print(f"{len(unsettled)} district(s) not settled:", file=sys.stderr)
        for name, problems in unsettled.items():
            print(f"  {name}: {'; '.join(problems)}", file=sys.stderr)
        if not args.allow_provisional:
            print("Not written. Re-run once the VEC has declared every district, or pass "
                  "--allow-provisional.", file=sys.stderr)
            return 2
    Path(args.out).write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8")
    print(f"wrote {args.out} ({'final' if out['final'] else 'PROVISIONAL'})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
