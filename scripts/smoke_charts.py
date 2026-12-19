"""Smoke checks for week-range charts and default calendar-year scoping."""

from __future__ import annotations

import re
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.chart_response import ChartResponse
from src.charts import try_chart_answer
from src.engine import answer as local_answer
from src.load import load_excel
from src.query import run_query
from src.engine import _filters
from src.year_scope import apply_default_year_filters, question_has_explicit_year
from src.mttr_sa_nsa import (
    MTTR_DURATION_YLABEL,
    _mean_mttr_hours,
    _mttr_chart_filters,
    hours_to_hmm_label,
    mean_mttr_duration_hours,
    mttr_mean_chart_label,
)

_HMM_TICK = re.compile(r"^\d+:\d{2}$")
_MTTR_BAR_LABEL = re.compile(r"^(\d+:\d{2}|\d+\s+menit)$")
_MTTR_TEXT_HMM = re.compile(r":\s*(\d+:\d{2}|\d+\s+menit)")
_PCT_BAR_LABEL = re.compile(r"^\d+\.\d{2}%$")


def _assert_link_avail_pct_bar_labels(chart: ChartResponse) -> None:
    """Link availability bar data labels end with % (two decimals)."""
    ax = chart.figure.axes[0]
    bar_labels = [t.get_text().strip() for t in ax.texts if t.get_text().strip()]
    assert bar_labels, "expected bar labels on link availability chart"
    for label in bar_labels:
        assert label.endswith("%"), (label, bar_labels)
        assert _PCT_BAR_LABEL.match(label), (label, bar_labels)


def _assert_mttr_sa_nsa_grouped(chart: ChartResponse) -> None:
    """SA & NSA chart uses grouped bars (each bar starts at y=0), not stacked."""
    ax = chart.figure.axes[0]
    rects = [p for p in ax.patches if p.get_height() > 0]
    assert len(rects) >= 2, "expected multiple bars on MTTR SA & NSA chart"
    for rect in rects:
        assert rect.get_y() == 0.0, (
            f"bar bottom {rect.get_y()} — expected grouped, not stacked"
        )


def _assert_mttr_chart_hmm(chart: ChartResponse) -> None:
    """Chart summary, Y-axis, and bar labels use [h]:mm], not decimal hours."""
    assert re.search(r"\d+:\d{2}", chart.summary), chart.summary
    assert not re.search(r"\d+\.\d+\s*(jam|hours|h)\b", chart.summary, re.I), chart.summary
    ax = chart.figure.axes[0]
    assert ax.get_ylabel() == MTTR_DURATION_YLABEL, ax.get_ylabel()
    for tick in ax.get_yticklabels():
        text = tick.get_text().strip()
        if not text:
            continue
        assert _HMM_TICK.match(text), (text, ax.get_yticklabels())
    bar_labels = [t.get_text().strip() for t in ax.texts if t.get_text().strip()]
    for label in bar_labels:
        assert _MTTR_BAR_LABEL.match(label), (label, bar_labels)


def _mttr_duration_from_text(text: str) -> str:
    m = _MTTR_TEXT_HMM.search(text)
    assert m, text
    return m.group(1)


def _mttr_bar_label_at_week(chart: ChartResponse, week_label: str) -> str:
    ax = chart.figure.axes[0]
    ticks = [t.get_text() for t in ax.get_xticklabels()]
    bar_labels = [t.get_text().strip() for t in ax.texts if t.get_text().strip()]
    try:
        idx = ticks.index(week_label)
    except ValueError as exc:
        raise AssertionError((week_label, ticks)) from exc
    if len(bar_labels) == len(ticks):
        return bar_labels[idx]
    # Grouped SA & NSA: NSA bars are second half of texts (interleaved in plot order: all SA then all NSA)
    half = len(ticks)
    assert len(bar_labels) >= half * 2, (len(bar_labels), half)
    return bar_labels[half + idx]


def main() -> None:
    workbook = ROOT / "Master_Tracker_Analysis.xlsx"
    if not workbook.exists():
        print(f"SKIP: {workbook} not found")
        return

    frame = load_excel(workbook)
    cy = date.today().year

    ticket_cmds = [
        "grafik trend tiket W36 sampai W49",
        "ticket trend w36-w49",
    ]
    for question in ticket_cmds:
        assert not question_has_explicit_year(question)
        result = try_chart_answer(frame, question)
        assert isinstance(result, ChartResponse), question
        assert f"Tahun {cy}" in result.summary, result.summary
        assert result.figure is not None
        w49_expected = int(
            run_query(
                frame,
                {
                    "filters": [
                        {"column": "Week", "op": "eq", "value": "W49"},
                        {"column": "Year", "op": "eq", "value": cy},
                    ],
                    "agg": {"fn": "count"},
                },
            )["records"][0]["Ticket_Count"]
        )
        assert 250 <= w49_expected <= 350, w49_expected
        print(f"OK ticket trend: {question[:45]}")

    comp_cmds = [
        "grafik MTTR compliance W36 sampai W49 tahun 2026",
        "compliance trend w36 w49",
    ]
    for question in comp_cmds:
        result = try_chart_answer(frame, question)
        assert isinstance(result, ChartResponse), question
        if "2026" not in question.lower():
            assert f"Tahun {cy}" in result.summary, result.summary
        print(f"OK compliance chart: {question[:45]}")

    explicit_2025 = try_chart_answer(frame, "grafik trend tiket W36-W49 tahun 2025")
    assert isinstance(explicit_2025, ChartResponse)
    assert "Tahun 2025" in explicit_2025.summary
    assert f"Tahun {cy}" not in explicit_2025.summary
    print("OK explicit year 2025 ticket trend chart")

    via_engine = local_answer(frame, "Grafik trend tiket W36 sampai W49")
    assert isinstance(via_engine, ChartResponse)
    print("OK engine dispatches chart")

    link_cmds = [
        "Grafik trend link availability W36 sampai W49 Java",
        "Grafik trend link availability W36 sampai W49 Non Java",
        "grafik trend link availability w36-w49 java tahun 2025",
    ]
    for question in link_cmds:
        result = try_chart_answer(frame, question)
        assert isinstance(result, ChartResponse), (question, result)
        assert result.figure is not None
        _assert_link_avail_pct_bar_labels(result)
        if "2025" in question.lower():
            assert "Tahun 2025" in result.summary
        elif "non java" not in question.lower():
            if "tahun 2025" not in question.lower():
                assert f"Tahun {cy}" in result.summary or "2025" in question
        print(f"OK link availability: {question[:50]}")

    link_2025 = try_chart_answer(
        frame, "Grafik trend link availability W36 sampai W49 Java tahun 2025"
    )
    assert isinstance(link_2025, ChartResponse)
    assert "Tahun 2025" in link_2025.summary
    assert "JAVA" in link_2025.summary or "Java" in link_2025.summary
    _assert_link_avail_pct_bar_labels(link_2025)
    print("OK link availability explicit 2025 Java")

    no_cross_year = local_answer(frame, "ticket trend w36-w49")
    assert isinstance(no_cross_year, ChartResponse)
    scoped_total = int(
        run_query(
            frame,
            {
                "filters": [
                    {"column": "Year", "op": "eq", "value": cy},
                    {"column": "Week", "op": "eq", "value": "W49"},
                ],
                "agg": {"fn": "count"},
            },
        )["records"][0]["Ticket_Count"]
    )
    all_years_w49 = int(
        run_query(
            frame,
            {"filters": [{"column": "Week", "op": "eq", "value": "W49"}], "agg": {"fn": "count"}},
        )["records"][0]["Ticket_Count"]
    )
    assert scoped_total < all_years_w49
    print(f"OK default year only (W49 {cy}={scoped_total} < all-years W49={all_years_w49})")

    mttr_cmds = [
        "Grafik MTTR SA W40 - W49 untuk vendor Famika Mandau dan Sentratel",
        "Grafik MTTR NSA W40 - W49 untuk vendor Famika Mandau dan Sentratel",
        "Grafik MTTR SA & NSA W40 - W49 untuk vendor Famika Mandau dan Sentratel",
    ]
    for question in mttr_cmds:
        result = try_chart_answer(frame, question)
        assert isinstance(result, ChartResponse), (question, result)
        assert result.figure is not None
        assert f"Tahun {cy}" in result.summary
        assert "NSA_SA=" not in result.summary
        _assert_mttr_chart_hmm(result)
        if "SA & NSA" in question:
            _assert_mttr_sa_nsa_grouped(result)
        print(f"OK MTTR duration chart: {result.summary[:95]}…")

    grouped_q = (
        "Grafik MTTR SA & NSA W40 - W50 untuk vendor Famika Mandau dan Sentratel"
    )
    grouped = try_chart_answer(frame, grouped_q)
    assert isinstance(grouped, ChartResponse), grouped
    assert "NSA_SA=" not in grouped.summary
    _assert_mttr_chart_hmm(grouped)
    _assert_mttr_sa_nsa_grouped(grouped)
    print(f"OK MTTR grouped summary: {grouped.summary[:95]}…")
    base_filters, _ = apply_default_year_filters(
        frame, grouped_q, _filters(frame, grouped_q, include_single_week=False)
    )
    chart_filters = _mttr_chart_filters(base_filters)
    sa_w40, _ = _mean_mttr_hours(frame, "W40", chart_filters, column="MTTR_SA_Hours")
    nsa_w40, _ = _mean_mttr_hours(frame, "W40", chart_filters, column="MTTR_Hours")
    sa_w43, _ = _mean_mttr_hours(frame, "W43", chart_filters, column="MTTR_SA_Hours")
    nsa_w43, _ = _mean_mttr_hours(frame, "W43", chart_filters, column="MTTR_Hours")
    assert sa_w40 > 0, sa_w40
    assert nsa_w40 > 0, nsa_w40
    print(
        f"OK MTTR grouped W40-W50 "
        f"(W40 SA={hours_to_hmm_label(sa_w40)} NSA={hours_to_hmm_label(nsa_w40)}; "
        f"W43 SA={hours_to_hmm_label(sa_w43)} NSA={hours_to_hmm_label(nsa_w43)})"
    )

    from src.engine import answer as engine_answer

    nsa_q = "berapa MTTR NSA di W43?"
    nsa_text = engine_answer(frame, nsa_q)
    assert isinstance(nsa_text, str), nsa_text
    assert "NSA_SA=" not in nsa_text
    assert "MTTR NSA" in nsa_text
    assert "acuan 8:00" in nsa_text
    assert " jam" not in nsa_text
    assert re.search(r":\d{2}", nsa_text), nsa_text
    assert "dari 330 tiket" in nsa_text or "dari 329 tiket" in nsa_text, nsa_text
    print(f"OK MTTR NSA text: {nsa_text}")

    sa_q = "berapa MTTR SA di W43?"
    sa_text = engine_answer(frame, sa_q)
    assert isinstance(sa_text, str), sa_text
    assert "NSA_SA=" not in sa_text
    assert "MTTR SA" in sa_text
    assert "acuan 4:00" in sa_text
    assert " jam" not in sa_text
    assert "dari 1 tiket" in sa_text, sa_text
    assert re.search(r"3:4[0-9]", sa_text), sa_text
    assert "329 tiket" not in sa_text and "330 tiket" not in sa_text, sa_text
    print(f"OK MTTR SA text: {sa_text}")

    nsa_hmm_text = _mttr_duration_from_text(nsa_text)
    nsa_week_chart = try_chart_answer(frame, "Grafik MTTR NSA W40 - W49")
    assert isinstance(nsa_week_chart, ChartResponse), nsa_week_chart
    assert _mttr_bar_label_at_week(nsa_week_chart, "W43") == nsa_hmm_text, (
        _mttr_bar_label_at_week(nsa_week_chart, "W43"),
        nsa_hmm_text,
        nsa_text,
    )
    print(f"OK MTTR NSA W43 text matches bar label: {nsa_hmm_text}")

    nov_text = local_answer(frame, "berapa MTTR NSA di November?")
    assert isinstance(nov_text, str), nov_text
    nov_hmm = _mttr_duration_from_text(nov_text)
    nov_chart = try_chart_answer(frame, "Grafik MTTR NSA Jul - Nov")
    assert isinstance(nov_chart, ChartResponse), nov_chart
    nov_ticks = [t.get_text() for t in nov_chart.figure.axes[0].get_xticklabels()]
    nov_bar_labels = [
        t.get_text().strip()
        for t in nov_chart.figure.axes[0].texts
        if t.get_text().strip()
    ]
    nov_idx = nov_ticks.index("Nov")
    assert nov_bar_labels[nov_idx] == nov_hmm, (nov_bar_labels[nov_idx], nov_hmm, nov_text)
    print(f"OK MTTR NSA November text matches bar label: {nov_hmm}")

    vendor_nsa_q = (
        "berapa MTTR NSA di W43 untuk vendor Famika Mandau dan Sentratel?"
    )
    vendor_text = local_answer(frame, vendor_nsa_q)
    vendor_hmm = _mttr_duration_from_text(vendor_text)
    vendor_chart = try_chart_answer(
        frame,
        "Grafik MTTR NSA W40 - W49 untuk vendor Famika Mandau dan Sentratel",
    )
    assert isinstance(vendor_chart, ChartResponse), vendor_chart
    assert _mttr_bar_label_at_week(vendor_chart, "W43") == vendor_hmm, (
        _mttr_bar_label_at_week(vendor_chart, "W43"),
        vendor_hmm,
        vendor_text,
    )
    chart_filters_only = _mttr_chart_filters(
        apply_default_year_filters(
            frame,
            vendor_nsa_q.lower(),
            _filters(frame, vendor_nsa_q.lower()),
        )[0]
    )
    v_hours, _ = mean_mttr_duration_hours(
        frame, chart_filters_only, "MTTR_Hours", period_bucket="W43"
    )
    assert mttr_mean_chart_label(v_hours or 0) == vendor_hmm
    print(f"OK MTTR NSA vendor W43 text matches bar: {vendor_hmm}")

    link_vendor = try_chart_answer(
        frame,
        "Grafik trend link availability W36 - W49 Java vendor Famika Mandau Sentratel",
    )
    assert isinstance(link_vendor, ChartResponse)
    _assert_link_avail_pct_bar_labels(link_vendor)
    assert "Famika" in link_vendor.summary and "Sentratel" in link_vendor.summary
    mfd_path = ROOT / "IFT_MFD_Inventory.xlsx"
    if mfd_path.is_file():
        assert "inventory MFD" in link_vendor.summary
    print("OK link availability multi-vendor Java")

    link_vendor_nj = try_chart_answer(
        frame,
        "Grafik trend link availability W36 - W49 Non Java vendor Famika Mandau Sentratel",
    )
    assert isinstance(link_vendor_nj, ChartResponse)
    _assert_link_avail_pct_bar_labels(link_vendor_nj)
    assert "Vendor:" in link_vendor_nj.summary
    print("OK link availability multi-vendor Non Java")

    month_mttr_q = (
        "Grafik MTTR SA & NSA Jul - Nov untuk vendor Famika Mandau dan Sentratel"
    )
    month_mttr = try_chart_answer(frame, month_mttr_q)
    assert isinstance(month_mttr, ChartResponse), month_mttr
    assert "Bulan Jul - Nov" in month_mttr.summary
    assert month_mttr.figure.axes[0].get_xlabel() == "Month"
    month_ticks = [t.get_text() for t in month_mttr.figure.axes[0].get_xticklabels()]
    assert month_ticks == ["Jul", "Aug", "Sep", "Oct", "Nov"], month_ticks
    assert len(month_ticks) == 5
    assert "data minggu W26 - W48" in month_mttr.summary or "minggu W26 - W48" in month_mttr.summary
    _assert_mttr_chart_hmm(month_mttr)
    _assert_mttr_sa_nsa_grouped(month_mttr)
    print(f"OK MTTR Jul-Nov month axis (5 bars): {month_mttr.summary[:100]}…")

    ticket_month = try_chart_answer(frame, "Grafik trend tiket Jul - Nov")
    assert isinstance(ticket_month, ChartResponse)
    assert "Ticket trend Jul - Nov" in ticket_month.summary
    assert ticket_month.figure.axes[0].get_xlabel() == "Month"
    print("OK ticket trend Jul-Nov month axis")

    comp_month = try_chart_answer(frame, "Grafik MTTR compliance Jul - Nov")
    assert isinstance(comp_month, ChartResponse)
    assert "compliance trend Jul - Nov" in comp_month.summary
    assert comp_month.figure.axes[0].get_xlabel() == "Month"
    print("OK compliance trend Jul-Nov month axis")

    link_month = try_chart_answer(
        frame, "Grafik trend link availability Jul - Nov Java"
    )
    assert isinstance(link_month, ChartResponse)
    _assert_link_avail_pct_bar_labels(link_month)
    assert link_month.figure.axes[0].get_xlabel() == "Month"
    link_ticks = [t.get_text() for t in link_month.figure.axes[0].get_xticklabels()]
    assert link_ticks == ["Jul", "Aug", "Sep", "Oct", "Nov"], link_ticks
    assert "data minggu" in link_month.summary.lower() or "minggu W" in link_month.summary
    print("OK link availability Jul-Nov month axis")

    months_jul_nov = ["Jul", "Aug", "Sep", "Oct", "Nov"]
    month_scope = [
        {"column": "Year", "op": "eq", "value": cy},
        {"column": "Month", "op": "in", "value": months_jul_nov},
    ]
    vendors_fms = ["Famika", "Mandau", "Sentratel"]

    c4_q = "Berapa MTTR compliance Jul - Nov"
    c4_text = local_answer(frame, c4_q)
    assert isinstance(c4_text, str), c4_text
    assert "Bulan Jul - Nov" in c4_text, c4_text
    assert "Bulan Jul:" not in c4_text, c4_text
    c4_total = int(
        run_query(frame, {"filters": month_scope, "agg": {"fn": "count"}})["records"][0][
            "Ticket_Count"
        ]
    )
    c4_meet = int(
        run_query(
            frame,
            {
                "filters": month_scope
                + [{"column": "SLA_Status", "op": "eq", "value": "Meet SLA"}],
                "agg": {"fn": "count"},
            },
        )["records"][0]["Ticket_Count"]
    )
    c4_pct = round(c4_meet / c4_total * 100, 1)
    assert f"{c4_pct}%" in c4_text and f"{c4_meet}/{c4_total}" in c4_text, c4_text
    assert (
        f"Kepatuhan MTTR agregat rentang: {c4_pct}%" in comp_month.summary
        and f"Meet SLA {c4_meet}/{c4_total}" in comp_month.summary
    ), comp_month.summary
    assert "Rata-rata aritmetik % per bulan" in comp_month.summary, comp_month.summary
    print(f"OK C4 month-range compliance text + chart aggregate: {c4_text}")

    f3_q = "Berapa jumlah tiket Jul - Nov untuk Famika Mandau dan Sentratel"
    f3_text = local_answer(frame, f3_q)
    assert isinstance(f3_text, str), f3_text
    assert "Bulan Jul - Nov" in f3_text, f3_text
    f3_total = int(
        run_query(
            frame,
            {
                "filters": month_scope
                + [{"column": "Vendor", "op": "in", "value": vendors_fms}],
                "agg": {"fn": "count"},
            },
        )["records"][0]["Ticket_Count"]
    )
    assert f"total: {f3_total}" in f3_text, f3_text
    nov_text = local_answer(frame, "Berapa jumlah tiket November")
    assert isinstance(nov_text, str), nov_text
    assert "Bulan Nov" in nov_text and "Jul - Nov" not in nov_text, nov_text
    print(f"OK F3 month-range ticket count + November single month")

    print("smoke_charts: all passed")


if __name__ == "__main__":
    main()