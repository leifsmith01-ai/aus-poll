"""Tests for scripts/build_vic_2026_baseline.py (2026 VIC baseline from VEC results)."""

import importlib.util
import json
from pathlib import Path

REPO_ROOT = Path(__file__).parent.parent
_spec = importlib.util.spec_from_file_location(
    "build_vic_2026_baseline", REPO_ROOT / "scripts" / "build_vic_2026_baseline.py")
b = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(b)


def seat(name, fp, tcp=None, elected=None, tcp_state=None):
    s = {"name": name, "fp": [{"party": p, "votes": v} for p, v in fp], "enrolment": 100,
         "countedPct": 100.0, "elected": elected, "tcpState": tcp_state or ("published" if tcp else "none")}
    if tcp:
        s["tcp"] = {"pair": list(tcp), "votes": dict(tcp), "names": {p: p.lower() for p in tcp}}
    return s


def test_settled_seat_record():
    rec, problems = b.seat_record(seat("A", [("ALP", 40), ("LP", 35), ("GRN", 15), ("ON", 10)],
                                       {"ALP": 55, "LP": 45}, elected="ALP"))
    assert problems == []
    assert rec["winner"]["party"] == "ALP" and rec["margin"] == 5.0           # 55 - 50
    assert rec["tcp"] == [{"party": "ALP", "pct": 55.0}, {"party": "LP", "pct": 45.0}]
    assert rec["fp"] == {"alp": 40.0, "coal": 35.0, "grn": 15.0, "ind": 0.0, "on": 10.0, "other": 0.0}


def test_unsettled_seats_are_flagged():
    _, p = b.seat_record(seat("B", [("LP", 50), ("GRN", 50)], tcp_state="three_cp"))
    assert any("3-candidate" in x for x in p) and "no 2CP count" not in p
    _, p = b.seat_record(seat("C", [("LP", 50), ("GRN", 50)], tcp_state="withheld"))
    assert any("removed" in x for x in p)
    _, p = b.seat_record(seat("D", [("LP", 60), ("ALP", 40)], {"LP": 60, "ALP": 40}))
    assert p == ["not yet declared"]
    _, p = b.seat_record(seat("E", [("LP", 60), ("ALP", 40)], {"LP": 60, "ALP": 40}, elected="ALP"))
    assert any("declared ALP" in x for x in p)


def test_refuses_to_write_until_every_seat_is_settled(tmp_path):
    seats = [seat(f"S{i}", [("ALP", 60), ("NP", 40)], {"ALP": 60, "NP": 40}, elected="ALP") for i in range(87)]
    snap = tmp_path / "snap.json"
    out = tmp_path / "out.json"
    snap.write_text(json.dumps({"seats": seats + [seat("Z", [("LP", 1)], tcp_state="three_cp")]}))
    assert b.main([str(snap), "--out", str(out)]) == 2 and not out.exists()
    assert b.main([str(snap), "--out", str(out), "--allow-provisional"]) == 0
    assert json.loads(out.read_text())["final"] is False
    snap.write_text(json.dumps({"seats": seats + [seat("Z", [("LP", 60), ("ALP", 40)], {"LP": 60, "ALP": 40}, elected="LP")]}))
    assert b.main([str(snap), "--out", str(out)]) == 0
    d = json.loads(out.read_text())
    assert d["final"] is True and d["seat_tally"] == {"ALP": 87, "LP": 1}
    assert d["statewide_fp"]["coal"] > 0


def test_distributed_but_undeclared_seat_stays_provisional():
    s = {"name": "X", "tcpState": "final", "elected": None,
         "fp": [{"party": "LP", "votes": 60}, {"party": "ALP", "votes": 40}],
         "tcp": {"pair": ["LP", "ALP"], "names": {"LP": "A", "ALP": "B"},
                 "votes": {"LP": 55, "ALP": 45}, "pct": {"LP": 55.0, "ALP": 45.0}}}
    rec, p = b.seat_record(s)
    assert rec["winner"]["party"] == "LP"
    assert any("not yet declared" in x for x in p)
