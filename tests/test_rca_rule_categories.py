"""Rule-based RCA category mapping from chronology text."""

from __future__ import annotations

from src.rca_rule_categories import (
    map_detailed_rca,
    map_rca_category,
    summarize_categories,
    summarize_detail,
)


def test_fo_cut_maps_fiber_cut_technical() -> None:
    main, sub = map_detailed_rca(
        "Gangguan FO cut di segment backbone dengan narasi panjang"
    )
    assert main == "Fiber Cut"
    assert sub == "Technical / Material"
    assert map_rca_category("Insiden fiber cut kabel terpotong area duct") == "Fiber Cut"


def test_dwdm_maps_transmission() -> None:
    main, sub = map_detailed_rca("Alarm DWDM channel degradation pada transport link")
    assert main == "Transmission"
    assert sub == "DWDM / SDH"


def test_galian_before_extra_joint() -> None:
    text = (
        "Insiden galian pihak ketiga mengenai kabel dan ditemukan extra joint rusak "
        "pada duct dengan narasi cukup panjang"
    )
    assert map_detailed_rca(text) == ("Fiber Cut", "Third Party / Galian")


def test_empty_narrative_uncategorized() -> None:
    assert map_detailed_rca("   ") == ("Uncategorized", "Data Kosong")
    assert (
        map_detailed_rca("human error closure wrong port detail insiden")
        == ("Other", "Butuh Validasi Manual")
    )


def test_summarize_detail_tuple_rows() -> None:
    texts = [
        "fiber cut backbone",
        "fo cut site a",
        "dwdm alarm channel",
        "power outage genset fail",
        "galian third party",
    ]
    rows = summarize_detail(texts)
    assert rows
    assert all(len(r) == 4 for r in rows)
    assert sum(r[2] for r in rows) == len(texts)
    main_summary = summarize_categories(texts)
    assert "Fiber Cut" in {r[0] for r in main_summary}