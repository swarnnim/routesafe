# RouteSafe

**Verified, expiring hazard alerts that keep two-wheeler riders and pedestrians safe on Indian roads.**

Road Safety Hackathon 2027 (IIT Madras CoERS × PanIIT × Govt of Odisha) — **Theme 2: Protecting Two-Wheeler Riders and Pedestrians**
Team Sam10 — solo: **Swarnnim Agnihotri**, Diploma in Computer Engineering, Pandit Deendayal Energy University (PDEU), 2028

*Route* (रूट) + *Safe*: the safe way home, in your language, before you travel.

## 1. Theme and problem

**Theme 2 — Protecting Two-Wheeler Riders and Pedestrians.** In 2024, two-wheeler occupants (46.2%) and pedestrians (20.6%) together made up more than two-thirds of road deaths in India, and people aged 18–45 accounted for 66.1% of deaths (IIT Madras CoERS, Road Safety Hackathon 2027 page).

The specific problem: traffic police already publish road-closure and diversion notices — night work zones, underpass closures, level-crossing closures — but a prose notice on a news page never reaches *the rider whose route it closes*, in *their language*, *before they ride into it*. A rider meets a closed underpass or a night work zone with no warning, and the diversion is discovered at the barricade. A notice also hides its validity window in prose: a crossing may reopen on 7 December while the diversion in the same notice runs until 21 December. Treating the whole notice as one alert either cries wolf after expiry or goes silent too early — and a two-wheeler rider, unlike a car driver, cannot shrug off a flooded underpass or an unlit diversion.

**Who gets hurt, where, when:** two-wheeler riders and pedestrians in Ahmedabad (demo city), on BRTS corridors, underpasses and level crossings, most dangerously at night (00:00–05:00 work windows) and in rain, when underpasses waterlog. (Waterlogging, unlit stretches and crash-prone stretches are hazard classes the layer classifies; in this demo corpus they are validated on synthetic fixtures only — see §6 — because no real notice in the corpus shows them.)

## 2. Solution overview

RouteSafe turns prose traffic notices into structured, personalised, multilingual hazard alerts that expire exactly when the hazard does:

1. **Structure** — the SarthiAlert engine extracts the validity window (start/end, exact datetimes, recurring daily hours), splits mixed road+rail notices into sub-windows that expire independently, classifies affected places vs. alternative routes, and records the source sentence behind every field (provenance). Confidence is a completeness label (high / medium / low), not an accuracy score.
2. **Classify (new in this entry)** — the hazard layer (`hazards.py`) labels each live road sub-window with the hazard it poses to riders and pedestrians: night work zone, underpass closure, level-crossing closure, waterlogged underpass, unlit stretch, crash-prone stretch, or plain road closure, plus diversion where an alternative is stated. Severity is a documented table, not a guess: night work, waterlogging and unlit stretches are HIGH for two-wheelers; a closure with a stated alternative is MEDIUM; a closure with **no** stated alternative is HIGH, because the rider has nowhere safe to go. A crossing counts as closed only when the notice opens on the crossing and then closes it in the same sentence — a landmark mention ("roads on both sides of Nathalal Zagda Bridge") or an alternative route (LC-24 / LC-26) never labels a crossing closed.
3. **Match** — intersects a rider's or pedestrian's saved places with live sub-window places. Saved places + preferred language are enough: no GPS, no app install. A place that appears only as an *alternative* never triggers an alert.
4. **Deliver (rendered)** — template alerts in **English, Gujarati and Hindi** with localised place and month names, plus a hazard line (type + severity) and short safety guidance in the rider's language. WhatsApp/JSON carry the full source URL; SMS carries a short source code and a compact hazard tag only, because every SMS segment is billed. Low-confidence records never alert; they appear on an operator-review list with the reason.

## 3. How it works

```
prose traffic notice (EN / GU)
        │
        ▼
┌──────────────────┐   window + sub-windows, affected vs alternative
│  1. Structure    │   places, grouped routes, confidence + provenance
│     (sarthi.py)  │   (the team's SarthiAlert engine)
└──────────────────┘
        │
        ▼
┌──────────────────┐   hazard type + severity + road users + guidance
│  2. Classify     │   (hazards.py — new road-safety layer)
│     (hazards.py) │
└──────────────────┘
        │
        ▼
┌──────────────────┐   saved places ∩ live sub-window places
│  3. Match        │   (alternative-only places never alert)
│     (sarthi.py)  │
└──────────────────┘
        │
        ▼
┌──────────────────┐   EN / GU / HI template alerts + hazard line,
│  4. Deliver      │   WhatsApp + JSON (full source URL),
│     (routesafe.py)│  SMS (short source code + hazard tag)
└──────────────────┘
```

Extraction is deterministic rules over a place gazetteer (English + Gujarati aliases) — no LLM call, no paid APIs, no network calls. The prototype ingests local notice text offline; fetched-page/PDF ingest, operator feeds and actual WhatsApp/SMS sending are pilot-phase adapters behind the same parser interface.

## 4. Setup and run

Python 3 standard library only — nothing to install.

```
python3 test_sarthi.py       # 46 checks, expect "46 passed, 0 failed"
python3 test_regressions.py  # 64 checks, expect "64 passed, 0 failed"
python3 test_hazards.py      # 34 checks, expect "34 passed, 0 failed"
python3 routesafe.py         # demo run, writes outputs/alerts.json
```

The demo pins "today" to 7 December 2026 so all three notice windows are live whenever you run it. Change `today` in `routesafe.py` `main()` to test expiry — e.g. 8 Dec 2026: the Gandhinagar crossing rider stops alerting while the Makarba and night-diversion riders still do (sub-window expiry).

## 5. Data and components

| Item | Source / cost |
|---|---|
| Notices (3) | Operative excerpts of real Dec 2026 Ahmedabad reports, sources cited in each file: The Live Ahmedabad (bullet-train night diversions, 2 Dec 2026), GSTV (Makarba underpass, Gujarati, 4 Dec 2026), Urban Acres (train diversions / Adaraj Moti crossing, 3 Dec 2026). Full text at the Source URL in each file. |
| Held-out notice (1) | BRTS RTO Circle stop shift in `notices_heldout/` — never used to build the gazetteer or cue lists; measures honest generalisation. |
| 2024 casualty figures | IIT Madras CoERS Road Safety Hackathon 2027 page (coers.iitm.ac.in/road-safety-hackathon-2027). |
| Software | Python 3 standard library only. **₹0** — no paid APIs, no subscriptions, no credits. |
| Delivery (pilot) | WhatsApp/JSON delivery is free within Meta's free tier at pilot scale (1,000 service conversations/month; billed per conversation beyond that); SMS is billed per segment at the operator's published rate — the demo's segment counts (below) are computed from the code, so a pilot can price a month of alerts exactly. No SMS is sent by this prototype. |

## 6. Results

**Tests: 144/144 passing** (`test_sarthi.py` 46 + `test_regressions.py` 64 + `test_hazards.py` 34), covering window extraction, sub-window expiry, negation and reopening handling, clause-level classification, route grouping, segment modelling, trilingual rendering, SMS segment math, alias matching, daily-hours eligibility, the operator-review queue, hazard classification and severity, localised hazard lines, and the held-out test below.

Demo outcome (pinned 7 Dec 2026): **4 alerts sent, 1 control rider correctly silent.**

| Rider / pedestrian | Notice | Hazard (severity) | SMS |
|---|---|---|---|
| Rider A — Maninagar night-shift nurse on a scooter (Gujarati) | Bullet-train night diversions | night work zone + diversion (**HIGH**) | 294 chars, 5 UCS-2 segments |
| Rider B — Sarkhej → SG Highway office rider (English) | Makarba underpass closure | underpass closure + diversion (**MEDIUM**) | 222 chars, 2 GSM-7 segments |
| Pedestrian C — Makarba school-run parent on foot (Hindi) | Makarba underpass closure | underpass closure + diversion (**MEDIUM**) | 198 chars, 3 UCS-2 segments |
| Rider D — Gandhinagar crossing two-wheeler (English) | Adaraj Moti crossing closure | level-crossing closure (**HIGH**, no alternative stated) | 218 chars, 4 UCS-2 segments |
| Rider E — Bopal → Satellite (control) | — | no overlap: **no alert** | — |

Runtime ≈ 0.02 s for the 3 demo notices.

Three of the six hazard classes — waterlogged underpass, unlit stretch, crash-prone stretch — appear in **no real notice in this corpus**; they are validated on synthetic fixtures only (inline, labelled, in `test_hazards.py`). The demo's real-notice evidence covers night work zones, underpass closures, level-crossing closures and diversions. A pilot must add real notices for the other three classes before claiming them proven.

### Honest limits (where it fails)

- **Held-out generalisation bound:** the fourth notice (`notices_heldout/`, never used to build the gazetteer) parses to **low confidence with no false alert** and is surfaced on the operator-review list with its reasons — unseen places and missing explicit dates degrade honestly instead of guessing. Widening the gazetteer and date patterns is pilot work.
- **Offline prototype:** notices are local text excerpts of real Dec 2026 reports (sources cited in `notices/`). Live page/PDF ingest, operator feeds and actual WhatsApp/SMS sending are pilot-phase adapters, not in this repo. No network code exists anywhere in this repo (a regression test enforces this).
- **Confidence ≠ accuracy:** high/medium/low labels extraction completeness (window, places, alternatives found), not a measured precision score.
- **No-end windows:** a notice stating a start but no end alerts for at most 30 days past the start (provenance-noted, operator-review listed); the stated window itself keeps end=None.
- **Crossing heuristic:** a crossing counts as closed only when the notice opens the sentence on it; a notice that buries the crossing phrase mid-sentence falls back to the less specific `road_closure` label — still an alert, just less specific.
- **Guidance is advice, not infrastructure:** the hazard layer never invents a footpath, a streetlight or a crossing. Gujarati/Hindi guidance is short fixed templates with localised names; native-speaker review is scheduled before any pilot.
- **Rail scope:** rail sub-windows are labelled `rail_diversion` for rail passengers and are out of scope for this Theme-2 rider/pedestrian entry; the demo says so instead of alerting riders about trains.

## 7. Demo and pitch links

- Demo video (≤ 2 min, screen recording of the system working): https://drive.google.com/file/d/1t42JgdoEH2Q3OJbpbLZFLa4hJtmLfC7i/view?usp=sharing
- Pitch deck (≤ 10 slides): [docs/RouteSafe-pitch-deck.pptx](docs/RouteSafe-pitch-deck.pptx)
- Repository ZIP (as submitted on Unstop): https://drive.google.com/drive/folders/1yu0VZRLlRv-GKdKUvqOQ216dMoLN3Mc_?usp=sharing

## 8. Team

Swarnnim Agnihotri (solo) — idea, hazard layer, demo, tests, deck and video. Diploma in Computer Engineering, Pandit Deendayal Energy University (PDEU), graduating 2028.

**Lineage and originality:** the structuring engine (`sarthi.py`, tests, notices) is the team's earlier SarthiAlert prototype, built for the WFEO Hackathon 2027 and **never submitted anywhere**; the road-safety hazard layer (`hazards.py`), the rider/pedestrian demo (`routesafe.py`), the hazard tests and this README are new work written for this hackathon. All datasets, sources and prior work are credited here and in the files.

**AI disclosure:** AI tools assisted drafting and review of this prototype and its submission. Extraction and classification are rule-based; all results above were produced by running this code.

## Files

- `sarthi.py` — structuring engine (extraction, matching, trilingual rendering)
- `hazards.py` — road-safety hazard layer (classification, severity, guidance)
- `routesafe.py` — Theme-2 demo (rider/pedestrian alerts, hazard rendering)
- `test_sarthi.py` — 46 engine checks
- `test_regressions.py` — 64 engine regression checks (cross-check bug pins)
- `test_hazards.py` — 34 hazard-layer checks (incl. synthetic fixtures, labelled inline)
- `notices/` — operative excerpts of three real Dec 2026 notice reports, with sources
- `notices_heldout/` — held-out generalisation test notice
- `outputs/` — verified demo output (`alerts.json`)
- `docs/` — pitch deck
