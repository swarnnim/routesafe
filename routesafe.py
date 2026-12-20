#!/usr/bin/env python3
"""RouteSafe demo — Road Safety Hackathon 2027, Theme 2.

Verified, expiring hazard alerts for two-wheeler riders and
pedestrians, built on the SarthiAlert engine (sarthi.py) plus the
road-safety hazard layer (hazards.py).

Run:  python3 routesafe.py          # demo, writes outputs/alerts.json
Test: python3 test_hazards.py      # hazard-layer checks
      python3 test_sarthi.py       # engine checks (46)
      python3 test_regressions.py  # engine regression checks (64)

The demo pins "today" to 7 December 2026 so all three notice windows
are live whenever a reviewer runs it. Change `today` in main() to test
expiry -- e.g. 8 Dec 2026: the Gandhinagar crossing rider stops
alerting (road window expired) while the Makarba and night-diversion
riders still do.
"""

import json
from datetime import date
from pathlib import Path

from hazards import classify_hazards, hazard_lines, hazard_tag
from sarthi import (TEMPLATES, build_alert, operator_review_queue,
                    parse_transport_notice, render_alert, sms_segment_info)

HERE = Path(__file__).resolve().parent

# Sample riders and pedestrians (demo personas, not real people).
# `kind` is the road user the hazard layer checks: two_wheeler or
# pedestrian. A rail-only commuter is deliberately absent: this
# Theme-2 entry alerts riders and pedestrians, not rail passengers.
SAMPLE_RIDERS = [
    {"name": "Rider A — Maninagar night-shift nurse on a scooter (sample)",
     "routes": ["Maninagar", "Ghodasar"], "lang": "gu", "kind": "two_wheeler"},
    {"name": "Rider B — Sarkhej to SG Highway office rider (sample)",
     "routes": ["Sarkhej", "SG Highway", "Makarba"], "lang": "en", "kind": "two_wheeler"},
    {"name": "Pedestrian C — Makarba school-run parent on foot (sample)",
     "routes": ["Makarba", "Sarkhej"], "lang": "hi", "kind": "pedestrian"},
    {"name": "Rider D — Gandhinagar crossing two-wheeler (sample)",
     "routes": ["Gandhinagar"], "lang": "en", "kind": "two_wheeler"},
    {"name": "Rider E — Bopal to Satellite (sample, no overlap)",
     "routes": ["Bopal", "Satellite"], "lang": "en", "kind": "two_wheeler"},
]


def run_demo(today: date, riders: list[dict]) -> dict:
    """Parse the notices, classify hazards, alert matching riders."""
    notices = []
    for f in sorted((HERE / "notices").glob("*.txt")):
        text = f.read_text(encoding="utf-8")
        notice = parse_transport_notice(text, f.name, today)
        notice["hazards"] = classify_hazards(notice, text)
        notices.append(notice)
    out = {"today": today.isoformat(), "notices": notices, "alerts": [],
           "operator_review": operator_review_queue(notices)}
    for rider in riders:
        for notice in notices:
            alert = build_alert(notice, rider, today)
            if not alert:
                continue
            rendered = render_alert(notice, alert, rider.get("lang", "en"))
            # The base render ends with "Verify before travel." -- but
            # when the notice states no alternative route, the line
            # above it already says to check the official source, so
            # the second verify instruction is dropped (it would
            # repeat the same instruction twice in one alert).
            lang = rider.get("lang", "en")
            tpl = TEMPLATES.get(lang, TEMPLATES["en"])
            if tpl["no_alt"] in rendered["whatsapp"]:
                verify = tpl["verify"]
                rendered["whatsapp"] = "\n".join(
                    ln for ln in rendered["whatsapp"].split("\n")
                    if ln.strip() != verify)
                rendered["sms"] = rendered["sms"].replace(" " + verify, "")
            # Hazard block on WhatsApp (full guidance); compact tag on
            # SMS, because every SMS segment is billed.
            extra = hazard_lines(notice, notice["hazards"],
                                 rider.get("lang", "en"), rider["kind"])
            rendered["whatsapp"] = rendered["whatsapp"] + "\n" + "\n".join(extra)
            tag = hazard_tag(notice["hazards"], rider["kind"], rider.get("lang", "en"))
            if tag:
                rendered["sms"] = rendered["sms"] + " " + tag
                enc, segs = sms_segment_info(rendered["sms"])
                rendered["sms_chars"] = len(rendered["sms"])
                rendered["sms_encoding"] = enc
                rendered["sms_segments"] = segs
            alert["hazards"] = notice["hazards"]
            alert["rendered"] = rendered
            out["alerts"].append(alert)
    return out


def main() -> int:
    import time as _time
    t0 = _time.perf_counter()
    today = date(2026, 12, 7)
    result = run_demo(today, SAMPLE_RIDERS)
    for n in result["notices"]:
        print(f"\n== {n['title']}")
        print(f"   kind={n['kind']} confidence={n['confidence']} window={n['window']}")
        for h in n["hazards"]:
            print(f"   hazard [{h['sub_type']}]: {h['hazard_types']} "
                  f"severity={h['severity']} users={h['road_users']}")
            print(f"      why: {'; '.join(h['reasons'])}")
    print(f"\n-- Alerts for {today.isoformat()} ({len(result['alerts'])} sent; "
          f"no-match riders get none) --")
    for a in result["alerts"]:
        print(f"\n[{a['commuter']}] matched={a['matched_places']}")
        print(a["rendered"]["whatsapp"])
        print(f"   (SMS {a['rendered']['sms_chars']} chars, "
              f"{a['rendered']['sms_segments']} {a['rendered']['sms_encoding']} segments)")
    print(f"\n-- Operator review ({len(result['operator_review'])} notice(s) need a human look) --")
    for entry in result["operator_review"]:
        print(f"   {entry['title']}: {'; '.join(entry['reasons'])}")
    out_path = HERE / "outputs" / "alerts.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\nWrote {out_path}")
    print(f"Elapsed: {_time.perf_counter() - t0:.3f}s for {len(result['notices'])} notices")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
