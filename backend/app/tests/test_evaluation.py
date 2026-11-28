"""Tests for labeled-set evaluation metrics and chart generation."""

import json
from pathlib import Path

import pytest

from backend.scripts.evaluate import (
    evaluate_samples,
    load_samples,
    main,
    threshold_curve,
    write_svg_chart,
)


def test_evaluation_metrics_calculate_error_rates() -> None:
    """Metrics count genuine and impostor decisions at the requested threshold."""
    scores = [(True, 0.9), (True, 0.4), (False, 0.8), (False, 0.2)]
    assert evaluate_samples(scores, 0.5) == {
        "accuracy": 0.5,
        "precision": 0.5,
        "recall": 0.5,
        "far": 0.5,
        "frr": 0.5,
    }
    with pytest.raises(ValueError):
        evaluate_samples(scores, 1.1)


def test_dataset_loader_validates_schema_and_rows(tmp_path: Path) -> None:
    """CSV loader accepts labeled samples and rejects malformed rows."""
    dataset = tmp_path / "samples.csv"
    dataset.write_text(
        "label,similarity\ngenuine,0.9\nimpostor,0.1\n", encoding="utf-8"
    )
    assert load_samples(dataset) == [(True, 0.9), (False, 0.1)]
    dataset.write_text("expected,score\n", encoding="utf-8")
    with pytest.raises(ValueError):
        load_samples(dataset)


def test_threshold_curve_and_chart_write_svg(tmp_path: Path) -> None:
    """Threshold sweep produces FAR/FRR data and a reusable SVG chart."""
    points = threshold_curve([(True, 0.9), (False, 0.2)], [0.3, 0.8])
    assert len(points) == 2 and "far" in points[0] and "frr" in points[0]
    chart = tmp_path / "charts" / "curve.svg"
    write_svg_chart(points, chart)
    assert chart.exists()
    assert "False acceptance" in chart.read_text(encoding="utf-8")


def test_evaluation_cli_outputs_metrics_and_chart(
    tmp_path: Path, capsys: pytest.CaptureFixture[str]
) -> None:
    """CLI reports measured dataset metrics and exits successfully."""
    dataset = tmp_path / "labeled.csv"
    dataset.write_text(
        "label,similarity\ngenuine,0.9\nimpostor,0.1\n", encoding="utf-8"
    )
    chart = tmp_path / "curve.svg"
    assert main(["--input", str(dataset), "--chart", str(chart)]) == 0
    assert json.loads(capsys.readouterr().out)["accuracy"] == 1
    assert chart.exists()
