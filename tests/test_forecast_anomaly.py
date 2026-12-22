"""Phase C: last-period anomaly vs one-step 95% band."""

from __future__ import annotations

from src.forecast import (
    append_last_period_anomaly_block,
    forecast_from_array,
    last_period_outside_ci95,
)


def test_last_period_anomaly_detected_on_spike() -> None:
    labels = [f"W{i:02d}" for i in range(36, 48)]
    values = [10.0 + (i % 3) for i in range(len(labels))]
    labels.append("W48")
    values.append(50.0)
    assert len(labels) >= 12
    anomaly = last_period_outside_ci95(labels, values, min_history_periods=12)
    assert anomaly is not None
    assert anomaly[0] == "W48"
    assert anomaly[1] == 50.0


def test_last_period_no_anomaly_when_in_band() -> None:
    labels = [f"W{i:02d}" for i in range(36, 49)]
    values = [10.0 + (i % 2) * 0.5 for i in range(len(labels))]
    anomaly = last_period_outside_ci95(labels, values, min_history_periods=12)
    assert anomaly is None


def test_append_anomaly_block_in_text() -> None:
    labels = [f"W{i:02d}" for i in range(36, 49)]
    values = [5.0] * len(labels)
    values[-1] = 40.0
    lines: list[str] = ["body"]
    append_last_period_anomaly_block(
        lines,
        labels,
        values,
        window_n=8,
        min_history_periods=12,
        seasonal_lag=52,
        grain="week",
        unit_label="tiket",
        value_fmt="{:.0f}",
    )
    joined = "\n".join(lines)
    assert "Anomali terdeteksi" in joined
    assert "W48" in joined


def test_forecast_from_array_unchanged_min_history() -> None:
    labels = [f"W{i:02d}" for i in range(36, 47)]
    values = [float(i) for i in range(len(labels))]
    raw = forecast_from_array(labels, values, ["W48"], min_history_weeks=12)
    assert not raw.sufficient_history