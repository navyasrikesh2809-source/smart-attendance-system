"""Evaluate labeled face-match scores and plot threshold error rates."""

import argparse
import csv
import json
import logging
import sys
from collections.abc import Sequence
from pathlib import Path

logger = logging.getLogger(__name__)


def load_samples(path: Path) -> list[tuple[bool, float]]:
    """Load genuine/impostor labels and similarity scores from a CSV dataset."""
    samples: list[tuple[bool, float]] = []
    with path.open(newline="", encoding="utf-8") as file:
        reader = csv.DictReader(file)
        if not {"label", "similarity"}.issubset(reader.fieldnames or []):
            raise ValueError("CSV requires label and similarity columns")
        for row in reader:
            label = row["label"].strip().lower()
            score = float(row["similarity"])
            if label not in {"genuine", "impostor"} or not 0 <= score <= 1:
                raise ValueError(
                    "Rows require genuine/impostor labels and scores from 0 to 1"
                )
            samples.append((label == "genuine", score))
    if not samples:
        raise ValueError("The evaluation dataset is empty")
    return samples


def evaluate_samples(
    samples: Sequence[tuple[bool, float]], threshold: float
) -> dict[str, float]:
    """Compute accuracy, precision, recall, FAR, and FRR at one threshold."""
    if not samples or not 0 <= threshold <= 1:
        raise ValueError(
            "Samples are required and threshold must be between zero and one"
        )
    true_positive = sum(genuine and score >= threshold for genuine, score in samples)
    false_positive = sum(
        not genuine and score >= threshold for genuine, score in samples
    )
    true_negative = sum(not genuine and score < threshold for genuine, score in samples)
    false_negative = sum(genuine and score < threshold for genuine, score in samples)
    total = len(samples)
    precision = _ratio(true_positive, true_positive + false_positive)
    recall = _ratio(true_positive, true_positive + false_negative)
    return {
        "accuracy": _ratio(true_positive + true_negative, total),
        "precision": precision,
        "recall": recall,
        "far": _ratio(false_positive, false_positive + true_negative),
        "frr": _ratio(false_negative, false_negative + true_positive),
    }


def _ratio(numerator: int, denominator: int) -> float:
    """Return a zero-safe ratio."""
    return numerator / denominator if denominator else 0.0


def threshold_curve(
    samples: Sequence[tuple[bool, float]], thresholds: Sequence[float]
) -> list[dict[str, float]]:
    """Evaluate false-accept and false-reject rates over thresholds."""
    return [
        {"threshold": threshold, **evaluate_samples(samples, threshold)}
        for threshold in thresholds
    ]


def write_svg_chart(curve: Sequence[dict[str, float]], path: Path) -> None:
    """Write a dependency-free SVG line chart for FAR and FRR."""
    width, height, margin = 800, 480, 60
    x_values = [point["threshold"] for point in curve]
    if not x_values:
        raise ValueError("Threshold curve is empty")
    far = _svg_points(curve, "far", x_values, width, height, margin)
    frr = _svg_points(curve, "frr", x_values, width, height, margin)
    svg = _chart_markup(width, height, margin, far, frr)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(svg, encoding="utf-8")


def _svg_points(
    curve: Sequence[dict[str, float]],
    key: str,
    x_values: Sequence[float],
    width: int,
    height: int,
    margin: int,
) -> str:
    """Convert one metric series to SVG chart coordinates."""
    x_min, x_max = min(x_values), max(x_values)
    x_span = x_max - x_min or 1
    points = []
    for item in curve:
        x = margin + (item["threshold"] - x_min) / x_span * (width - 2 * margin)
        y = height - margin - item[key] * (height - 2 * margin)
        points.append(f"{x:.1f},{y:.1f}")
    return " ".join(points)


def _chart_markup(width: int, height: int, margin: int, far: str, frr: str) -> str:
    """Build accessible inline SVG for FAR and FRR series."""
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" '
        f'height="{height}" viewBox="0 0 {width} {height}" '
        'role="img" aria-label="FAR and FRR by threshold">'
        f'<rect width="100%" height="100%" fill="white"/>'
        f'<path d="M {margin} {margin} V {height - margin} H {width - margin}" '
        'fill="none" stroke="#64748b"/>'
        f'<polyline points="{far}" fill="none" stroke="#dc2626" stroke-width="3"/>'
        f'<polyline points="{frr}" fill="none" stroke="#2563eb" stroke-width="3"/>'
        f'<text x="{margin}" y="28">'
        "False acceptance (red) / false rejection (blue)</text>"
        f'<text x="{width // 2}" y="{height - 12}" '
        'text-anchor="middle">Threshold</text>'
        "</svg>"
    )


def main(argv: Sequence[str] | None = None) -> int:
    """Run evaluation and write metrics plus a threshold chart."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--input", type=Path, required=True)
    parser.add_argument("--threshold", type=float, default=0.45)
    parser.add_argument("--chart", type=Path, default=Path("threshold-far-frr.svg"))
    args = parser.parse_args(argv)
    try:
        samples = load_samples(args.input)
        curve = threshold_curve(samples, [index / 100 for index in range(10, 91)])
        write_svg_chart(curve, args.chart)
        report = {
            "threshold": args.threshold,
            **evaluate_samples(samples, args.threshold),
        }
    except (OSError, ValueError) as error:
        logger.error("Evaluation failed: %s", error)
        return 2
    sys.stdout.write(json.dumps(report, indent=2) + "\n")
    return 0


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    raise SystemExit(main())
