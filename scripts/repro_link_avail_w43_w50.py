"""Reproduce Link Availability W43-W50 Java with/without vendor filter."""

from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.engine import _resolve_vendors_from_question
from src.link_avail import (
    JAVA_CIRCLES,
    HOURS_PER_WEEK,
    _FILTER_SKIP_FOR_BAND,
    apply_chart_filters,
    compute_weekly_series,
    downtime_hours,
    get_mfd_inventory,
    link_inventory_count,
    reset_mfd_inventory_cache,
)


def main() -> None:
    from src.load import load_excel

    reset_mfd_inventory_cache()
    frame = load_excel(ROOT / "Master_Tracker_Analysis.xlsx")
    mfd = get_mfd_inventory()
    print("MFD loaded:", mfd is not None, f"({len(mfd)} rows)" if mfd is not None else "")

    weeks = [f"W{w:02d}" for w in range(43, 51)]
    year = 2026
    base_year = [{"column": "Year", "op": "eq", "value": year}]
    resolved = _resolve_vendors_from_question(frame, "vendor Famika Mandau Sentratel")
    print("Resolved vendors:", resolved)
    vendor_filters = base_year + [{"column": "Vendor", "op": "in", "value": resolved}]
    no_vendor = base_year

    def report(label: str, filters: list[dict]) -> None:
        res = compute_weekly_series(frame, weeks, "java", filters)
        if isinstance(res, str):
            print(label, "ERROR:", res)
            return
        pcts, link_count, link_source = res
        circles = JAVA_CIRCLES
        print(f"\n=== {label} ===")
        print(f"Link count ({link_source}): {link_count}")
        print(f"{'Week':<6} {'Avail%':>8} {'Downtime_h':>12} {'link_hours':>12}")
        for week, pct in zip(weeks, pcts):
            scoped = apply_chart_filters(frame, filters, skip_columns=_FILTER_SKIP_FOR_BAND)
            scoped = scoped[scoped["Circle"].isin(circles) & (scoped["Week"] == week)]
            dt = float(downtime_hours(scoped["Downtime"]).sum(skipna=True))
            lh = link_count * HOURS_PER_WEEK
            print(f"{week:<6} {pct:>8.2f} {dt:>12.2f} {lh:>12.0f}")
        avg = sum(pcts) / len(pcts)
        print(f"Avg: {avg:.2f}%")

    report("WITH vendor Famika Mandau Sentratel", vendor_filters)
    report("WITHOUT vendor filter (all Java)", no_vendor)

    link_count_v, src_v = link_inventory_count(frame, JAVA_CIRCLES, year, vendor_filters)
    link_count_all, src_all = link_inventory_count(frame, JAVA_CIRCLES, year, no_vendor)
    print(f"\nGlobal link_count vendor-filtered: {link_count_v} ({src_v})")
    print(f"Global link_count all Java: {link_count_all} ({src_all})")

    for circle in ("JAYA", "JAVA"):
        sc = apply_chart_filters(frame, vendor_filters, skip_columns=_FILTER_SKIP_FOR_BAND)
        sc = sc[(sc["Circle"] == circle) & (sc["Year"] == year)]
        wscoped = sc[sc["Week"].isin(weeks)]
        dt = float(downtime_hours(wscoped["Downtime"]).sum(skipna=True))
        nseg = int(sc["IFT_Segment_ID"].nunique()) if "IFT_Segment_ID" in sc.columns else 0
        print(
            f"Circle {circle} vendor-filter W43-50 downtime: {dt:.2f}h, "
            f"distinct segments (year): {nseg}"
        )


if __name__ == "__main__":
    main()