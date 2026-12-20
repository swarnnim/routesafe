#!/usr/bin/env python3
"""RouteSafe hazard layer (Road Safety Hackathon 2027, Theme 2).

New road-safety work built on the team's SarthiAlert engine (sarthi.py):
SarthiAlert structures a prose notice into validity windows, affected
places and alternative routes. This module adds the road-safety layer
on top of that structured record:

1. Hazard classification -- each live road sub-window is labelled with
   the hazard it poses to two-wheeler riders and pedestrians
   (night work zone, underpass closure, level-crossing closure,
   waterlogged underpass, unlit stretch, crash-prone stretch, ...).
2. Severity -- a deterministic table (documented below), never a
   measured precision score: night work, waterlogging and unlit
   stretches are HIGH for two-wheelers; a closure with a stated
   alternative is MEDIUM; a closure with NO stated alternative is
   HIGH, because the rider has nowhere safe to go.
3. Guidance -- short safety advice per hazard, in English, Gujarati
   and Hindi. Guidance is advice (slow down, use the alternative,
   never enter flood water), never an infrastructure claim: this
   module never invents a footpath, a light or a crossing.

Low-confidence notices are never classified for alerting: they go to
the operator-review queue (see sarthi.operator_review_queue) exactly
as in SarthiAlert. Rail sub-windows are labelled rail_diversion for
rail passengers; this Theme-2 entry does not alert riders about rail
diversions, and says so instead of pretending otherwise.

Deterministic rules only. No network, no paid APIs, no LLM calls.
"""

from sarthi import parse_transport_notice

# ---------------------------------------------------------------------------
# Hazard cues (matched against the lower-cased notice body text).
# ---------------------------------------------------------------------------

_WORK_CUES = ("work", "project", "construction", "resurfacing", "repair",
              "કામગીરી", "કામ")
_WATER_CUES = ("waterlog", "water-logged", "flooded", "flood water",
               "પાણી ભરાય", "પાણી ભરેલ")
_UNLIT_CUES = ("unlit", "no streetlight", "streetlight not working",
               "street light not working", "poor visibility", "dark stretch")
_CRASH_CUES = ("accident-prone", "crash-prone", "black spot",
               "accident prone", "crash prone")
_CROSSING_CUES = ("railway crossing", "level crossing", "railway gate",
                  "રેલવે ફાટક", "ફાટક")
# A crossing counts as closed only when the crossing phrase opens the
# sentence (subject position -- notices state the closed thing first:
# "Railway crossing number 7 ... will remain closed") and a closure
# cue follows within _CROSSING_WINDOW chars. A bare mention is not a
# closure: "roads on both sides of Nathalal Zagda Bridge will remain
# closed" names Maninagar Railway Crossing as a landmark mid-sentence,
# and LC-24 / LC-26 are named as alternative routes -- neither closes
# the crossing itself. Known limit: a notice that buries the crossing
# phrase mid-sentence will miss the label and fall back to
# road_closure (still an alert, just less specific).
_CLOSURE_NEAR_CUES = ("will remain closed", "remain closed", "closed to",
                      "closure", "closed", "બંધ રહેશે", "બંધ")
_CROSSING_SUBJECT_CHARS = 30
_CROSSING_WINDOW = 80


def _crossing_closed(low: str) -> bool:
    """True when some sentence opens on a railway/level crossing and
    then closes it."""
    import re
    for sent in re.split(r"[.\n;]+", low):
        sent = sent.strip()
        for cue in _CROSSING_CUES:
            idx = sent.find(cue)
            while idx != -1:
                if idx <= _CROSSING_SUBJECT_CHARS:
                    tail = sent[idx + len(cue):idx + len(cue) + _CROSSING_WINDOW]
                    if any(c in tail for c in _CLOSURE_NEAR_CUES):
                        return True
                idx = sent.find(cue, idx + 1)
    return False

# Severity table -- the single source of truth. classify_hazards takes
# the worst (highest) base severity across a sub-window's hazard types,
# then raises to HIGH when no alternative route is stated, because the
# rider has nowhere safe to go. HIGH is reserved for hazards that can
# kill a rider who meets them unprepared, or for a hazard with no safe
# way around.
SEVERITY = {
    "night_work_zone": "high",
    "waterlogged_underpass": "high",
    "unlit_stretch": "high",
    "underpass_closure": "medium",
    "level_crossing_closure": "medium",
    "road_closure": "medium",
    "crash_prone_stretch": "medium",
    "diversion": "medium",
    "rail_diversion": "medium",
}

# Short safety guidance per hazard, per road user, per language.
# Advice only -- never a claim about infrastructure that exists.
GUIDANCE = {
    "night_work_zone": {
        "two_wheeler": {
            "en": "Two-wheelers: slow down, keep headlights on dip, use the stated alternative after dark.",
            "gu": "ટુ-વ્હીલર: ધીમે ચલાવો, હેડલાઇટ ચાલુ રાખો, અંધારામાં વૈકલ્પિક રૂટ વાપરો.",
            "hi": "दोपहिया: धीमे चलें, हेडलाइट जलाए रखें, अंधेरे में वैकल्पिक रूट लें।",
        },
        "pedestrian": {
            "en": "Do not walk through the work zone after dark; use the lit alternative route.",
            "gu": "અંધારામાં જ્યાં કામ ચાલે છે ત્યાં ચાલીને ન જાઓ; પ્રકાશવાળો વૈકલ્પિક રૂટ વાપરો.",
            "hi": "अंधेरे में कार्य क्षेत्र से पैदल न जाएं; रोशनी वाला वैकल्पिक रूट लें।",
        },
    },
    "underpass_closure": {
        "two_wheeler": {
            "en": "Use the stated alternative route; do not enter the closed underpass.",
            "gu": "આપેલો વૈકલ્પિક રૂટ વાપરો; બંધ અંડરપાસમાં ન જાઓ.",
            "hi": "बताया गया वैकल्पिक रूट लें; बंद अंडरपास में न जाएं।",
        },
        "pedestrian": {
            "en": "Do not walk through the closed underpass; cross at the marked crossing on the alternative route.",
            "gu": "બંધ અંડરપાસમાંથી ચાલીને ન જાઓ; વૈકલ્પિક રૂટ પરના ચિહ્નિત ક્રોસિંગથી પસાર થાઓ.",
            "hi": "बंद अंडरपास से पैदल न जाएं; वैकल्पिक रूट पर निर्धारित क्रॉसिंग से पार करें।",
        },
    },
    "level_crossing_closure": {
        "two_wheeler": {
            "en": "Do not cross closed gates; use the stated alternative crossing.",
            "gu": "બંધ ફાટક ઓળંગશો નહીં; આપેલો વૈકલ્પિક ક્રોસિંગ વાપરો.",
            "hi": "बंद फाटक पार न करें; बताया गया वैकल्पिक क्रॉसिंग लें।",
        },
        "pedestrian": {
            "en": "Do not cross closed gates on foot; use the stated alternative crossing.",
            "gu": "બંધ ફાટક પગપાળા ઓળંગશો નહીં; આપેલો વૈકલ્પિક ક્રોસિંગ વાપરો.",
            "hi": "बंद फाटक पैदल पार न करें; बताया गया वैकल्पिक क्रॉसिंग लें।",
        },
    },
    "road_closure": {
        "two_wheeler": {
            "en": "Use the stated alternative route; do not enter the closed stretch.",
            "gu": "આપેલો વૈકલ્પિક રૂટ વાપરો; બંધ રસ્તા પર ન જાઓ.",
            "hi": "बताया गया वैकल्पिक रूट लें; बंद रास्ते पर न जाएं।",
        },
        "pedestrian": {
            "en": "Do not walk the closed stretch; use the alternative route.",
            "gu": "બંધ રસ્તા પર ચાલશો નહીં; વૈકલ્પિક રૂટ વાપરો.",
            "hi": "बंद रास्ते पर पैदल न चलें; वैकल्पिक रूट लें।",
        },
    },
    "waterlogged_underpass": {
        "two_wheeler": {
            "en": "Never ride into a waterlogged underpass — the depth is not visible. Turn back and use the alternative.",
            "gu": "પાણી ભરેલા અંડરપાસમાં ક્યારેય ન જાઓ — ઊંડાઈ દેખાતી નથી. પાછા વળો અને વૈકલ્પિક રૂટ વાપરો.",
            "hi": "पानी भरे अंडरपास में कभी न जाएं — गहराई दिखती नहीं। वापस लौटें और वैकल्पिक रूट लें।",
        },
        "pedestrian": {
            "en": "Do not wade through a waterlogged underpass; use the alternative route.",
            "gu": "પાણી ભરેલા અંડરપાસમાંથી ચાલીને ન જાઓ; વૈકલ્પિક રૂટ વાપરો.",
            "hi": "पानी भरे अंडरपास से पैदल न जाएं; वैकल्पिक रूट लें।",
        },
    },
    "unlit_stretch": {
        "two_wheeler": {
            "en": "Slow down, keep lights on, and avoid the stretch after dark if you can.",
            "gu": "ધીમે ચલાવો, લાઇટ ચાલુ રાખો, શક્ય હોય તો અંધારામાં આ રસ્તો ટાળો.",
            "hi": "धीमे चलें, लाइट जलाए रखें, हो सके तो अंधेरे में इस रास्ते से बचें।",
        },
        "pedestrian": {
            "en": "Avoid the unlit stretch after dark; wear light-coloured clothing and use the lit alternative.",
            "gu": "અંધારામાં અપ્રકાશિત રસ્તો ટાળો; હળવા રંગના કપડાં પહેરો અને પ્રકાશવાળો વૈકલ્પિક રૂટ વાપરો.",
            "hi": "अंधेरे में बिना रोशनी वाले रास्ते से बचें; हल्के रंग के कपड़े पहनें और रोशनी वाला वैकल्पिक रूट लें।",
        },
    },
    "crash_prone_stretch": {
        "two_wheeler": {
            "en": "Slow down, no overtaking on this stretch, keep to the left.",
            "gu": "ધીમે ચલાવો, આ રસ્તા પર ઓવરટેક ન કરો, ડાબી બાજુ રહો.",
            "hi": "धीमे चलें, इस रास्ते पर ओवरटेक न करें, बाईं ओर रहें।",
        },
        "pedestrian": {
            "en": "Cross only at the marked crossing; do not walk on the carriageway here.",
            "gu": "ફક્ત ચિહ્નિત ક્રોસિંગથી જ પસાર થાઓ; અહીં રસ્તા પર ચાલશો નહીં.",
            "hi": "केवल चिह्नित क्रॉसिंग से पार करें; यहां सड़क पर पैदल न चलें।",
        },
    },
    "diversion": {
        "two_wheeler": {
            "en": "Follow the signed diversion and allow extra time.",
            "gu": "સાઇનવાળા ડાયવર્ઝનને અનુસરો અને વધારાનો સમય રાખો.",
            "hi": "बोर्ड वाले डायवर्ज़न का पालन करें और अतिरिक्त समय रखें।",
        },
        "pedestrian": {
            "en": "Follow the signed diversion and allow extra time.",
            "gu": "સાઇનવાળા ડાયવર્ઝનને અનુસરો અને વધારાનો સમય રાખો.",
            "hi": "बोर्ड वाले डायवर्ज़न का पालन करें और अतिरिक्त समय रखें।",
        },
    },
}

# Guidance used when NO alternative route is stated. The normal
# guidance for these hazards tells the rider to use "the stated
# alternative" -- that instruction is impossible when none was stated,
# so the no-alternative variant never mentions one. Road-user-neutral:
# the same words work for a rider and for a pedestrian.
NO_ALT_GUIDANCE = {
    "night_work_zone": {
        "en": "Avoid the work zone after dark; wait for the official update before travelling.",
        "gu": "અંધારામાં જ્યાં કામ ચાલે છે ત્યાં જવાનું ટાળો; મુસાફરી પહેલા સત્તાવાર અપડેટની રાહ જુઓ.",
        "hi": "अंधेरे में कार्य क्षेत्र से बचें; यात्रा से पहले आधिकारिक अपडेट का इंतज़ार करें।",
    },
    "underpass_closure": {
        "en": "Do not enter the closed underpass. Wait for the official update before travelling.",
        "gu": "બંધ અંડરપાસમાં ન જાઓ. મુસાફરી પહેલા સત્તાવાર અપડેટની રાહ જુઓ.",
        "hi": "बंद अंडरपास में न जाएं। यात्रा से पहले आधिकारिक अपडेट का इंतज़ार करें।",
    },
    "level_crossing_closure": {
        "en": "Do not cross closed gates. Wait for the official update before travelling.",
        "gu": "બંધ ફાટક ઓળંગશો નહીં. મુસાફરી પહેલા સત્તાવાર અપડેટની રાહ જુઓ.",
        "hi": "बंद फाटक पार न करें। यात्रा से पहले आधिकारिक अपडेट का इंतज़ार करें।",
    },
    "waterlogged_underpass": {
        "en": "Never enter a waterlogged underpass — the depth is not visible. Turn back and wait for the official update before travelling.",
        "gu": "પાણી ભરેલા અંડરપાસમાં ક્યારેય ન જાઓ — ઊંડાઈ દેખાતી નથી. પાછા વળો અને મુસાફરી પહેલા સત્તાવાર અપડેટની રાહ જુઓ.",
        "hi": "पानी भरे अंडरपास में कभी न जाएं — गहराई दिखती नहीं। वापस लौटें और यात्रा से पहले आधिकारिक अपडेट का इंतज़ार करें।",
    },
    "unlit_stretch": {
        "en": "Avoid the unlit stretch after dark. Wait for the official update before travelling.",
        "gu": "અંધારામાં આ અપ્રકાશિત રસ્તો ટાળો; મુસાફરી પહેલા સત્તાવાર અપડેટની રાહ જુઓ.",
        "hi": "अंधेरे में इस बिना रोशनी वाले रास्ते से बचें; यात्रा से पहले आधिकारिक अपडेट का इंतज़ार करें।",
    },
    "road_closure": {
        "en": "Do not enter the closed stretch. Wait for the official update before travelling.",
        "gu": "બંધ રસ્તા પર ન જાઓ. મુસાફરી પહેલા સત્તાવાર અપડેટની રાહ જુઓ.",
        "hi": "बंद रास्ते पर न जाएं। यात्रा से पहले आधिकारिक अपडेट का इंतज़ार करें।",
    },
}

# Localised hazard line: type name, severity and road user, per language.
# The alert must read in the rider's language, not half in English.
HAZARD_LABELS = {
    "night_work_zone": {"en": "night work zone", "gu": "રાત્રે કામગીરી ઝોન", "hi": "रात में कार्य क्षेत्र"},
    "underpass_closure": {"en": "underpass closure", "gu": "અંડરપાસ બંધ", "hi": "अंडरपास बंद"},
    "level_crossing_closure": {"en": "level crossing closure", "gu": "રેલવે ફાટક બંધ", "hi": "रेलवे फाटक बंद"},
    "waterlogged_underpass": {"en": "waterlogged underpass", "gu": "પાણી ભરેલો અંડરપાસ", "hi": "पानी भरा अंडरपास"},
    "unlit_stretch": {"en": "unlit stretch", "gu": "અપ્રકાશિત રસ્તો", "hi": "बिना रोशनी वाला रास्ता"},
    "crash_prone_stretch": {"en": "crash-prone stretch", "gu": "અકસ્માતપ્રવણ રસ્તો", "hi": "दुर्घटना-प्रवण रास्ता"},
    "road_closure": {"en": "road closure", "gu": "રસ્તો બંધ", "hi": "रास्ता बंद"},
    "diversion": {"en": "diversion", "gu": "ડાયવર્ઝન", "hi": "डायवर्ज़न"},
    "rail_diversion": {"en": "rail diversion", "gu": "રેલ ડાયવર્ઝન", "hi": "रेल डायवर्ज़न"},
}
_SEVERITY_WORD = {
    "high": {"en": "HIGH", "gu": "ઉચ્ચ", "hi": "उच्च"},
    "medium": {"en": "MEDIUM", "gu": "મધ્યમ", "hi": "मध्यम"},
    "low": {"en": "LOW", "gu": "નિમ્ન", "hi": "निम्न"},
}
_USER_WORD = {
    "two_wheeler": {"en": "two wheeler", "gu": "ટુ-વ્હીલર", "hi": "दोपहिया"},
    "pedestrian": {"en": "pedestrian", "gu": "રાહદારી", "hi": "पैदल यात्री"},
}
_HAZARD_LINE = {
    "en": "Hazard: {label} — {sev} severity for {user}.",
    "gu": "જોખમ: {label} — {user} માટે {sev} તીવ્રતા.",
    "hi": "खतरा: {label} — {user} के लिए {sev} गंभीरता।",
}

# Hazard types that close or block the route: with no stated
# alternative, the rider has nowhere safe to go, so severity is HIGH.
_CLOSURE_TYPES = {"road_closure", "underpass_closure",
                  "level_crossing_closure", "night_work_zone",
                  "waterlogged_underpass"}

_SEVERITY_RANK = {"low": 0, "medium": 1, "high": 2}


def worst_severity(hazards: list[dict]) -> str:
    """Highest severity across a hazard list (\"low\" when empty)."""
    worst = "low"
    for h in hazards:
        if _SEVERITY_RANK[h["severity"]] > _SEVERITY_RANK[worst]:
            worst = h["severity"]
    return worst


def _is_night_hours(daily_hours: str | None) -> bool:
    """True when the recurring daily window runs at night (22:00-05:00)."""
    if not daily_hours:
        return False
    try:
        start = daily_hours.split("-")[0]
        hour = int(start.split(":")[0])
    except (ValueError, IndexError):
        return False
    return hour >= 22 or hour < 5


def classify_hazards(notice: dict, text: str) -> list[dict]:
    """Hazard entries, one per sub-window of a parsed notice.

    Low-confidence notices return []: they are never classified for
    alerting and stay on the operator-review queue. Each entry carries
    the hazard types, the severity, which road users it threatens, the
    guidance in three languages, and the reason for the label, so a
    reviewer can audit every label back to the notice text.
    """
    if notice.get("confidence") == "low":
        return []
    low = text.lower()
    has_alt = bool(notice.get("alternative_routes"))
    hazards: list[dict] = []
    for sub in notice["sub_windows"]:
        types: list[str] = []
        users: list[str] = []
        reasons: list[str] = []
        if sub["type"] == "rail":
            hazards.append({
                "sub_type": "rail", "places": sub["places"],
                "hazard_types": ["rail_diversion"], "severity": SEVERITY["rail_diversion"],
                "road_users": ["rail passenger"],
                "guidance": {}, "reasons": [
                    "rail diversion: affects rail passengers, out of scope for this Theme-2 rider/pedestrian entry"],
            })
            continue
        # --- road sub-window: detect hazard types from the notice text
        if any(cue in low for cue in _WATER_CUES) and any(
                "underpass" in p.lower() for p in sub["places"]):
            types.append("waterlogged_underpass")
            reasons.append("waterlogging cue + underpass place")
        if any(cue in low for cue in _UNLIT_CUES):
            types.append("unlit_stretch")
            reasons.append("unlit / poor-visibility cue")
        if any(cue in low for cue in _CRASH_CUES):
            types.append("crash_prone_stretch")
            reasons.append("accident-prone / black-spot cue")
        if any("underpass" in p.lower() for p in sub["places"]):
            types.append("underpass_closure")
            reasons.append("underpass among affected places")
        if _crossing_closed(low):
            types.append("level_crossing_closure")
            reasons.append("railway-crossing closure cue in the same sentence")
        night = _is_night_hours(notice["window"].get("daily_hours"))
        if night and any(cue in low for cue in _WORK_CUES):
            types.append("night_work_zone")
            reasons.append(f"night daily hours {notice['window']['daily_hours']} + work cue")
        if not types:
            types.append("road_closure")
            reasons.append("road sub-window with closure, no specific hazard cue")
        if has_alt:
            types.append("diversion")
            reasons.append("stated alternative route")
        # --- severity: worst base severity across the hazard types in
        # the SEVERITY table, raised to HIGH when the hazard closes or
        # blocks the route and no alternative route is stated (the rider
        # has nowhere safe to go). A hazard that only warns (unlit,
        # crash-prone) is not raised: the rider still rides the stretch,
        # just more carefully.
        severity = "low"
        for t in types:
            if _SEVERITY_RANK[SEVERITY[t]] > _SEVERITY_RANK[severity]:
                severity = SEVERITY[t]
        if not has_alt and any(t in _CLOSURE_TYPES for t in types):
            severity = "high"
            reasons.append("no alternative route stated for the road hazard")
        users = ["two_wheeler", "pedestrian"]
        guidance = {h: GUIDANCE[h] for h in types if h in GUIDANCE}
        hazards.append({
            "sub_type": sub["type"], "places": sub["places"],
            "hazard_types": types, "severity": severity,
            "road_users": users, "guidance": guidance, "reasons": reasons,
        })
    return hazards


def hazard_lines(notice: dict, hazards: list[dict], lang: str,
                 road_user: str) -> list[str]:
    """Hazard block (WhatsApp) for one road user, in their language.

    Only hazards that threaten this road user are shown. Rail-only
    entries are skipped: this entry alerts riders and pedestrians.
    Guidance is shown for every listed hazard type. When the notice
    states no alternative route, the guidance for that hazard switches
    to the no-alternative variant -- the alert never tells a rider to
    use an alternative that was never stated.
    """
    lang = lang if lang in ("en", "gu", "hi") else "en"
    has_alt = bool(notice.get("alternative_routes"))
    lines: list[str] = []
    for h in hazards:
        if road_user not in h["road_users"]:
            continue
        label = ", ".join(
            HAZARD_LABELS[t].get(lang, t) for t in h["hazard_types"])
        lines.append(_HAZARD_LINE[lang].format(
            label=label, sev=_SEVERITY_WORD[h["severity"]][lang],
            user=_USER_WORD[road_user][lang]))
        for t in h["hazard_types"]:
            if t in NO_ALT_GUIDANCE and not has_alt:
                lines.append(NO_ALT_GUIDANCE[t][lang])
                continue
            guide = h["guidance"].get(t, {}).get(road_user, {})
            text = guide.get(lang) or guide.get("en")
            if text:
                lines.append(text)
    return lines


def hazard_tag(hazards: list[dict], road_user: str, lang: str = "en") -> str:
    """One compact hazard tag for the SMS version (segments cost money):
    worst hazard type + severity, no guidance, in the rider's language.
    WhatsApp carries the full guidance; SMS carries the warning that
    matters most."""
    lang = lang if lang in ("en", "gu", "hi") else "en"
    worst = "low"
    worst_type = None
    for h in hazards:
        if road_user not in h["road_users"]:
            continue
        if _SEVERITY_RANK[h["severity"]] > _SEVERITY_RANK[worst]:
            worst = h["severity"]
            worst_type = h["hazard_types"][0]
    if worst_type is None:
        return ""
    label = HAZARD_LABELS[worst_type].get(lang, worst_type)
    if lang == "en":
        return f"Hazard: {label} {worst.upper()}."
    if lang == "gu":
        return f"જોખમ: {label} {_SEVERITY_WORD[worst][lang]}."
    return f"खतरा: {label} {_SEVERITY_WORD[worst][lang]}."
