#!/usr/bin/env python3
"""RouteSafe hazard-layer tests. Run: python3 test_hazards.py

Pins the hazard classification against the three real December 2026
Ahmedabad notice reports in notices/ (sources cited in each file),
plus synthetic fixtures (clearly labelled, inline only -- never
presented as real notices) for hazard types the real corpus does not
contain, and the held-out notice that must never alert.
"""
from datetime import date
from pathlib import Path

from hazards import classify_hazards, hazard_lines, hazard_tag, worst_severity
from routesafe import SAMPLE_RIDERS, run_demo
from sarthi import build_alert, parse_transport_notice

TODAY = date(2026, 12, 7)
HERE = Path(__file__).resolve().parent
passed = failed = 0


def check(name: str, cond: bool) -> None:
    global passed, failed
    if cond:
        passed += 1
        print(f"  PASS  {name}")
    else:
        failed += 1
        print(f"  FAIL  {name}")


def load(fname: str) -> tuple[dict, str]:
    text = (HERE / "notices" / fname).read_text(encoding="utf-8")
    return parse_transport_notice(text, fname, TODAY), text


n1, t1 = load("01-bullet-train-night-diversions.txt")
h1 = classify_hazards(n1, t1)
check("N1: night work zone + diversion, no false crossing label",
      len(h1) == 1 and h1[0]["hazard_types"] == ["night_work_zone", "diversion"])
check("N1: HIGH severity (night work)", h1[0]["severity"] == "high")
check("N1: threatens riders + pedestrians",
      h1[0]["road_users"] == ["two_wheeler", "pedestrian"])
check("N1: Gujarati guidance present for the first hazard",
      "ટુ-વ્હીલર" in h1[0]["guidance"]["night_work_zone"]["two_wheeler"]["gu"])

n2, t2 = load("02-makarba-underpass-closure.txt")
h2 = classify_hazards(n2, t2)
check("N2: underpass closure + diversion, no false crossing label",
      len(h2) == 1 and h2[0]["hazard_types"] == ["underpass_closure", "diversion"])
check("N2: MEDIUM severity (alternative stated)", h2[0]["severity"] == "medium")
check("N2: guidance is generic (no hardcoded LC-24/LC-26 -- the rendered alert lists the real alternatives)",
      "Use the stated alternative route" in h2[0]["guidance"]["underpass_closure"]["two_wheeler"]["en"]
      and "LC-24" not in h2[0]["guidance"]["underpass_closure"]["two_wheeler"]["en"])

n3, t3 = load("03-train-diversions-gandhinagar.txt")
h3 = classify_hazards(n3, t3)
road3 = [h for h in h3 if h["sub_type"] == "road"][0]
rail3 = [h for h in h3 if h["sub_type"] == "rail"][0]
check("N3 road: level-crossing closure only",
      road3["hazard_types"] == ["level_crossing_closure"])
check("N3 road: HIGH severity (no alternative stated)", road3["severity"] == "high")
check("N3 rail: labelled rail_diversion for rail passengers only",
      rail3["hazard_types"] == ["rail_diversion"]
      and rail3["road_users"] == ["rail passenger"])
check("worst severity across N3 is high", worst_severity(h3) == "high")

# Synthetic fixtures (inline, labelled -- used only to exercise
# classifiers the real corpus does not contain).
SYNTH_BASE = ("Subject: Test\nFrom: Test (reported by Test, 1 Dec 2026)\n"
              "Source: https://example.invalid\n\n")


def synth(body: str) -> tuple[dict, str]:
    text = SYNTH_BASE + body
    return parse_transport_notice(text, "synthetic", TODAY), text


wl, wlt = synth("The Makarba underpass will remain closed to traffic from "
                "December 5, 2026, to December 9, 2026, as it is waterlogged "
                "after overnight rain. "
                "Commuters can travel via Sarkhej.")
hwl = classify_hazards(wl, wlt)
check("Synthetic waterlogged underpass: HIGH",
      hwl and "waterlogged_underpass" in hwl[0]["hazard_types"]
      and hwl[0]["severity"] == "high")
check("Synthetic waterlogged: guidance says never enter flood water",
      "Never ride into a waterlogged underpass" in
      hwl[0]["guidance"]["waterlogged_underpass"]["two_wheeler"]["en"])

ul, ult = synth("The Bopal stretch will remain closed from "
                "December 5, 2026, to December 9, 2026. "
                "The diversion is unlit with no streetlight at night. "
                "Commuters can travel via Satellite.")
hul = classify_hazards(ul, ult)
check("Synthetic unlit stretch: HIGH",
      hul and "unlit_stretch" in hul[0]["hazard_types"]
      and hul[0]["severity"] == "high")

cp, cpt = synth("The SG Highway stretch near Sarkhej will remain closed from "
                "December 5, 2026, to December 9, 2026, after a crash. "
                "It is an accident-prone black spot. "
                "Commuters can travel via Makarba.")
hcp = classify_hazards(cp, cpt)
check("Synthetic crash-prone stretch: MEDIUM",
      hcp and "crash_prone_stretch" in hcp[0]["hazard_types"]
      and hcp[0]["severity"] == "medium")

# No-alternative variants: guidance must never name an alternative
# that was never stated (the Rider D flaw class, in other hazards).
wlna, wlna_t = synth("The Makarba underpass will remain closed to traffic from "
                     "December 5, 2026, to December 9, 2026, as it is waterlogged "
                     "after overnight rain.")
hwlna = classify_hazards(wlna, wlna_t)
lines_wlna = hazard_lines(wlna, hwlna, "en", "two_wheeler")
check("Waterlogged, no alternative: HIGH severity, guidance names no alternative",
      hwlna and hwlna[0]["severity"] == "high"
      and all("alternative" not in ln.lower() for ln in lines_wlna)
      and any("Wait for the official update" in ln for ln in lines_wlna))
lines_wlna_gu = hazard_lines(wlna, hwlna, "gu", "two_wheeler")
check("Waterlogged, no alternative (Gujarati): guidance names no alternative",
      all("વૈકલ્પિક" not in ln for ln in lines_wlna_gu)
      and any("સત્તાવાર અપડેટ" in ln for ln in lines_wlna_gu))
ulna, ulna_t = synth("The Bopal stretch will remain closed from "
                     "December 5, 2026, to December 9, 2026. "
                     "The diversion is unlit with no streetlight at night.")
hulna = classify_hazards(ulna, ulna_t)
lines_ulna = hazard_lines(ulna, hulna, "en", "pedestrian")
check("Unlit, no alternative: guidance names no alternative",
      hulna and all("alternative" not in ln.lower() for ln in lines_ulna)
      and any("Wait for the official update" in ln for ln in lines_ulna))

# Held-out notice: low confidence -> never classified, never alerts.
held_text = (HERE / "notices_heldout" / "04-brts-rto-circle-stop-shifted.txt").read_text(encoding="utf-8")
held = parse_transport_notice(held_text, "heldout", TODAY)
check("Held-out: low confidence -> no hazard classification",
      held["confidence"] == "low" and classify_hazards(held, held_text) == [])
check("Held-out: no alert to any sample rider",
      all(build_alert(held, r, TODAY) is None for r in SAMPLE_RIDERS))

# Demo behaviour.
result = run_demo(TODAY, SAMPLE_RIDERS)
check("Demo sends exactly 4 rider/pedestrian alerts", len(result["alerts"]) == 4)
names = [a["commuter"].split(" —")[0] for a in result["alerts"]]
check("Demo alerts riders A, B, D + pedestrian C (E control gets none)",
      names == ["Rider A", "Rider B", "Pedestrian C", "Rider D"])
check("Every WhatsApp alert carries a hazard line + source URL",
      all(any(tag in a["rendered"]["whatsapp"]
              for tag in ("Hazard:", "જોખમ:", "खतरा:"))
          and a["rendered"]["whatsapp"].count("http") == 1 for a in result["alerts"]))
check("Every SMS carries the compact hazard tag",
      all(any(tag in a["rendered"]["sms"]
              for tag in ("Hazard:", "જોખમ:", "खतरा:")) for a in result["alerts"]))
check("Hazard line is localised: Gujarati for Rider A, Hindi for Pedestrian C",
      "જોખમ:" in result["alerts"][0]["rendered"]["whatsapp"]
      and "Hazard:" not in result["alerts"][0]["rendered"]["whatsapp"]
      and "खतरा:" in result["alerts"][2]["rendered"]["whatsapp"])
check("Diversion guidance surfaces in Rider B's alert",
      "Follow the signed diversion" in result["alerts"][1]["rendered"]["whatsapp"])
check("Rider B guidance no longer hardcodes Makarba alternatives",
      "LC-24" not in result["alerts"][1]["rendered"]["whatsapp"].split("Hazard:")[1]
      and "Use the stated alternative route" in result["alerts"][1]["rendered"]["whatsapp"])
check("Rider D never told to use an alternative that was never stated",
      "stated alternative crossing" not in result["alerts"][3]["rendered"]["whatsapp"]
      and "Wait for the official update" in result["alerts"][3]["rendered"]["whatsapp"])
check("Rider D has no duplicated verify instruction",
      result["alerts"][3]["rendered"]["whatsapp"].count("Verify before travel.") == 0
      and result["alerts"][3]["rendered"]["sms"].count("Verify before travel.") == 0)
segs = {a["commuter"].split(" —")[0]: (a["rendered"]["sms_chars"],
                                        a["rendered"]["sms_encoding"],
                                        a["rendered"]["sms_segments"])
        for a in result["alerts"]}
check("SMS segments A=294 UCS-2/5, B=222 GSM-7/2, C=198 UCS-2/3, D=218 UCS-2/4",
      segs.get("Rider A") == (294, "UCS-2", 5)
      and segs.get("Rider B") == (222, "GSM-7", 2)
      and segs.get("Pedestrian C") == (198, "UCS-2", 3)
      and segs.get("Rider D") == (218, "UCS-2", 4))
d_rider = SAMPLE_RIDERS[3]
check("Rider D NOT alerted on 8 Dec (crossing window expired)",
      build_alert(n3, d_rider, date(2026, 12, 8)) is None)
check("Rider A still alerted on 8 Dec (night-diversion window live)",
      build_alert(n1, SAMPLE_RIDERS[0], date(2026, 12, 8)) is not None)
check("Hazard tag skips rail-only entries for riders",
      hazard_tag(h3, "two_wheeler").startswith("Hazard: level crossing closure"))
check("Hazard lines skip rail-only entries for riders",
      all("rail" not in ln.lower() or "rail passenger" not in ln.lower()
          for ln in hazard_lines(n3, h3, "en", "two_wheeler")))

print(f"\n{passed} passed, {failed} failed, {passed + failed} total")
raise SystemExit(1 if failed else 0)
