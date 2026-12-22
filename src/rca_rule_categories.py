"""Rule-based RCA category hints from chronology text (indikatif, first-match ordered)."""

from __future__ import annotations

import re
from collections import Counter

from src.rca_text_preprocess import clean_chronology

# (Kategori_Utama, Sub_Kategori, patterns) — first match wins; galian / third-party before joint/splice.
DETAILED_RCA_RULES: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    # --- Fiber Cut (sub-types first) ---
    (
        "Fiber Cut",
        "Third Party / Galian",
        (
            r"\bgalian\b",
            r"\bexcavation\b",
            r"\bthird\s+party\b",
            r"\bpihak\s+ketiga\b",
            r"\bkerja\s+(?:galian|penggalian)\b",
            r"\bterkena\s+galian\b",
            r"\bbackhoe\b",
            r"\bbor\b",
        ),
    ),
    (
        "Fiber Cut",
        "Force Majeure",
        (
            r"\bforce\s+majeure\b",
            r"\bbencana\b",
            r"\bbanjir\b",
            r"\bgempa\b",
            r"\blongsor\b",
            r"\bpetir\b",
            r"\bstorm\b",
            r"\bbadai\b",
            r"\bcuaca\s+ekstrem\b",
        ),
    ),
    (
        "Fiber Cut",
        "Vandalisme",
        (
            r"\bvandal\b",
            r"\bvandalisme\b",
            r"\bsabotase\b",
            r"\bpencurian\s+kabel\b",
            r"\bcable\s+theft\b",
        ),
    ),
    (
        "Fiber Cut",
        "Animal",
        (
            r"\b(?:rodent|tikus)\s+bite\b",
            r"\bgigit(?:an)?\s+(?:tikus|hewan)\b",
            r"\banimal\b",
            r"\bserangan\s+hewan\b",
        ),
    ),
    (
        "Fiber Cut",
        "Technical / Material",
        (
            r"\bfo\s+cut\b",
            r"\bfiber\s+cut\b",
            r"\bkabel\s+(?:putus|terpotong|robek)\b",
            r"\bcable\s+cut\b",
            r"\bputus\s+(?:kabel|fiber|fo)\b",
            r"\bduct\s+(?:robek|rusak|terbuka)\b",
            r"\bbackbone\s+(?:cut|putus)\b",
            r"\bextra\s+joint\b",
            r"\bsplice\s+fail\b",
            r"\bjoint\s+(?:fail|rusak)\b",
            r"\bmacro\s+bend\b",
            r"\bmaterial\s+defect\b",
        ),
    ),
    # --- Optical ---
    (
        "Optical",
        "Degradasi / LOS",
        (
            r"\battenuation\b",
            r"\bredaman\b",
            r"\bloss\s+of\s+signal\b",
            r"\blos\b",
            r"\breflectance\b",
            r"\bber\s+tinggi\b",
        ),
    ),
    (
        "Optical",
        "Splice / Connector",
        (
            r"\boptical\b",
            r"\botdr\b",
            r"\bsplice\b",
            r"\bsplicing\b",
            r"\bpigtail\b",
            r"\bconnector\b",
            r"\bdirty\s+fiber\b",
            r"\bkotor\s+(?:fiber|konektor)\b",
        ),
    ),
    # --- Transmission ---
    (
        "Transmission",
        "DWDM / SDH",
        (
            r"\bdwdm\b",
            r"\bsd[hw]\b",
            r"\bwdm\b",
            r"\botn\b",
            r"\bwavelength\b",
            r"\blambda\b",
            r"\bamplifier\b",
            r"\braman\b",
            r"\bedfa\b",
        ),
    ),
    (
        "Transmission",
        "Channel / Transport",
        (
            r"\btransport\b",
            r"\bchannel\s+(?:down|fail|los)\b",
            r"\bmux\b",
        ),
    ),
    # --- Power ---
    (
        "Power",
        "Outage / Genset",
        (
            r"\bpower\s+(?:fail|outage|down|off)\b",
            r"\bpower\s+down\b",
            r"\blistrik\s+(?:padam|mati|gangguan)\b",
            r"\bpln\s+(?:padam|gangguan)\b",
            r"\bgenset\b",
            r"\bgenerator\b",
            r"\bpemadaman\b",
        ),
    ),
    (
        "Power",
        "Rectifier / UPS",
        (
            r"\bups\b",
            r"\brectifier\b",
            r"\bbattery\b",
            r"\bac\s+fail\b",
        ),
    ),
    # --- Capacity ---
    (
        "Capacity",
        "Congestion",
        (
            r"\bcapacity\b",
            r"\bkapasitas\b",
            r"\bcongestion\b",
            r"\bcongest\b",
            r"\bover(?:load|utilization)\b",
            r"\bbandwidth\b",
            r"\butilization\b",
            r"\btraffic\s+spike\b",
            r"\bpenumpukan\s+traffic\b",
        ),
    ),
    # --- Logical (layer-3 / routing) ---
    (
        "Logical",
        "Routing / Protocol",
        (
            r"\blogical\b",
            r"\brouting\b",
            r"\broute\s+(?:flap|down|missing)\b",
            r"\bbgp\b",
            r"\bospf\b",
            r"\bisis\b",
            r"\bpeer(?:ing)?\s+(?:down|fail)\b",
            r"\bpath\s+(?:fail|loss)\b",
            r"\bblackhole\b",
        ),
    ),
)

_UNCATEGORIZED: tuple[str, str] = ("Uncategorized", "Data Kosong")
_OTHER_MANUAL: tuple[str, str] = ("Other", "Butuh Validasi Manual")

_COMPILED_DETAILED: tuple[tuple[str, str, tuple[re.Pattern[str], ...]], ...] = tuple(
    (main, sub, tuple(re.compile(p) for p in patterns))
    for main, sub, patterns in DETAILED_RCA_RULES
)

def _build_coarse_rca_rules() -> tuple[tuple[str, tuple[str, ...]], ...]:
    seen: set[str] = set()
    out: list[tuple[str, tuple[str, ...]]] = []
    for main, _sub, patterns in DETAILED_RCA_RULES:
        if main in seen:
            continue
        seen.add(main)
        merged: list[str] = []
        for m, _s, pats in DETAILED_RCA_RULES:
            if m == main:
                merged.extend(pats)
        out.append((main, tuple(merged)))
    return tuple(out)


RCA_RULES: tuple[tuple[str, tuple[str, ...]], ...] = _build_coarse_rca_rules()


def _rule_order_keys() -> list[tuple[str, str]]:
    keys: list[tuple[str, str]] = []
    seen: set[tuple[str, str]] = set()
    for main, sub, _ in DETAILED_RCA_RULES:
        key = (main, sub)
        if key not in seen:
            keys.append(key)
            seen.add(key)
    keys.append(_OTHER_MANUAL)
    keys.append(_UNCATEGORIZED)
    return keys


_RULE_ORDER: list[tuple[str, str]] = _rule_order_keys()


def map_detailed_rca(text: str) -> tuple[str, str]:
    """Return (Kategori_Utama, Sub_Kategori); empty text → Data Kosong; no match → validasi manual."""
    cleaned = clean_chronology(text)
    if not cleaned:
        return _UNCATEGORIZED
    for main, sub, patterns in _COMPILED_DETAILED:
        for pat in patterns:
            if pat.search(cleaned):
                return (main, sub)
    return _OTHER_MANUAL


def map_rca_category(text: str) -> str:
    """Coarse main category for backward-compatible filters."""
    main, _sub = map_detailed_rca(text)
    if main == "Uncategorized":
        return "Other"
    return main


def summarize_detail(
    narratives: list[str],
) -> tuple[tuple[str, str, int, float], ...]:
    """Group by (main, sub): count and % of narratives; rows ordered by rule priority then count."""
    if not narratives:
        return ()
    pairs: list[tuple[str, str]] = [map_detailed_rca(t) for t in narratives]
    counts: Counter[tuple[str, str]] = Counter(pairs)
    total = len(pairs)
    rows: list[tuple[str, str, int, float]] = []
    for key, n in counts.items():
        pct = round(100.0 * n / total, 1)
        rows.append((key[0], key[1], n, pct))

    def _sort_key(r: tuple[str, str, int, float]) -> tuple[int, int, str, str]:
        pair = (r[0], r[1])
        try:
            rule_idx = _RULE_ORDER.index(pair)
        except ValueError:
            rule_idx = len(_RULE_ORDER)
        return (-r[2], rule_idx, r[0], r[1])

    rows.sort(key=_sort_key)
    return tuple(rows)


def summarize_categories(narratives: list[str]) -> tuple[tuple[str, int, float], ...]:
    """Aggregate detailed mapping to main category only."""
    detail = summarize_detail(narratives)
    if not detail:
        return ()
    main_counts: Counter[str] = Counter()
    for main, _sub, n, _pct in detail:
        main_counts[main] += n
    total = sum(main_counts.values())
    mains_order: list[str] = []
    for main, _sub in _RULE_ORDER:
        if main not in mains_order:
            mains_order.append(main)
    rows: list[tuple[str, int, float]] = []
    for main in mains_order:
        n = main_counts.get(main, 0)
        if n == 0:
            continue
        rows.append((main, n, round(100.0 * n / total, 1)))
    rows.sort(key=lambda r: -r[1])
    return tuple(rows)