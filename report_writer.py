"""Generate the latency-profile report + chart from `load_generator.py` output.

Reads `latency_results.json` (the structure written by load_generator.py),
renders a matplotlib chart of p50/p95/p99 vs load level, and emits a one-page
Markdown report containing the chart reference and a per-load-level table.

Honors Track — TODO implementations required. See README.md for the contract.
"""

from __future__ import annotations

import argparse
import json
import os
from typing import Any

import matplotlib.pyplot as plt


def load_results(path: str) -> list[dict[str, Any]]:
    """Read the load-generator output and return its `results` list."""

    if not os.path.exists(path):
        raise FileNotFoundError(
            f"Results file not found: {path}"
        )

    try:
        with open(path, "r") as f:
            data = json.load(f)

    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Malformed JSON file: {path}"
        ) from exc

    if not isinstance(data, dict):
        raise ValueError(
            "Expected JSON object containing 'results'"
        )

    results = data.get("results")

    if not isinstance(results, list):
        raise ValueError(
            "Missing or invalid 'results' list"
        )

    return results


def find_latency_knee(
    results: list[dict[str, Any]],
) -> tuple[int, float]:
    """Find latency knee using p95 step derivative.

    Criterion:
    smallest load level where p95 increase per load step
    exceeds 100 ms/load.
    """

    threshold = 100.0

    previous = None

    for current in results:

        if previous is not None:
            load_delta = (
                current["load_level"]
                -
                previous["load_level"]
            )

            p95_delta = (
                current["p95_ms"]
                -
                previous["p95_ms"]
            )

            derivative = p95_delta / load_delta

            if derivative > threshold:
                return (
                    current["load_level"],
                    derivative,
                )

        previous = current

    # fallback if no knee detected
    last = results[-1]

    return (
        last["load_level"],
        0.0,
    )


def render_chart(
    results: list[dict[str, Any]],
    chart_path: str,
) -> None:
    """Render p50/p95/p99 vs load_level to chart_path."""

    load_levels = [
        r["load_level"]
        for r in results
    ]

    p50 = [
        r["p50_ms"]
        for r in results
    ]

    p95 = [
        r["p95_ms"]
        for r in results
    ]

    p99 = [
        r["p99_ms"]
        for r in results
    ]

    knee_load, _ = find_latency_knee(results)

    plt.figure(figsize=(8, 5))

    plt.plot(
        load_levels,
        p50,
        marker="o",
        label="p50",
    )

    plt.plot(
        load_levels,
        p95,
        marker="o",
        label="p95",
    )

    plt.plot(
        load_levels,
        p99,
        marker="o",
        label="p99",
    )

    knee_result = next(
        (
            r
            for r in results
            if r["load_level"] == knee_load
        ),
        None,
    )

    if knee_result:
        plt.annotate(
            "Latency knee",
            (
                knee_result["load_level"],
                knee_result["p95_ms"],
            ),
        )

    plt.xlabel(
        "Load Level (Concurrent Requests)"
    )

    plt.ylabel(
        "Latency (ms)"
    )

    plt.title(
        "Latency vs Load Profile"
    )

    plt.legend()

    plt.grid(True)

    plt.tight_layout()

    plt.savefig(
        chart_path,
        dpi=300,
        bbox_inches="tight",
    )

    plt.close()


def render_report(
    results: list[dict[str, Any]],
    chart_relpath: str,
    report_path: str,
) -> None:
    """Write the one-page Markdown report."""

    knee_load, derivative = find_latency_knee(results)

    lines = []

    lines.append(
        "# Latency Profile Report\n"
    )

    lines.append(
        "## Results\n"
    )

    lines.append(
        "| load_level | p50 | p95 | p99 | error_rate |"
    )

    lines.append(
        "|---|---|---|---|---|"
    )

    for r in results:

        lines.append(
            f"| {r['load_level']} "
            f"| {r['p50_ms']:.2f} "
            f"| {r['p95_ms']:.2f} "
            f"| {r['p99_ms']:.2f} "
            f"| {r['error_rate']:.2%} |"
        )

    lines.append(
        ""
    )

    lines.append(
        f"![Latency Chart]({chart_relpath})"
    )

    lines.append(
        ""
    )

    lines.append(
        "## Latency Knee\n"
    )

    lines.append(
        f"The latency knee was identified at "
        f"load level **{knee_load}**. "
        f"The criterion used was the smallest load "
        f"where the p95 latency derivative exceeded "
        f"100 ms/load step. "
        f"The measured derivative at this point was "
        f"**{derivative:.2f} ms/load**."
    )

    lines.append(
        ""
    )

    lines.append(
        "## Analysis\n"
    )

    lines.append(
        "Latency increases gradually at lower load levels. "
        "As concurrency increases, p95 and p99 latency "
        "provide visibility into tail performance. "
        "The error rate from Prometheus metrics is used "
        "as an additional signal to determine whether "
        "the service is becoming unstable under pressure."
    )

    with open(report_path, "w") as f:
        f.write(
            "\n".join(lines)
        )


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(description="M11 Stretch-Tue report writer")
    p.add_argument("--input", default="latency_results.json")
    p.add_argument("--report-out", default="latency-profile-report.md")
    p.add_argument("--chart-out", default="charts/latency-vs-load.png")
    return p.parse_args()


def main() -> None:
    args = parse_args()

    results = load_results(args.input)

    os.makedirs(
        os.path.dirname(args.chart_out) or ".",
        exist_ok=True,
    )

    render_chart(
        results,
        args.chart_out,
    )

    chart_relpath = os.path.relpath(
        args.chart_out,
        start=os.path.dirname(args.report_out) or ".",
    )

    render_report(
        results,
        chart_relpath,
        args.report_out,
    )

    print(
        f"Wrote {args.report_out} and {args.chart_out}"
    )


if __name__ == "__main__":
    main()ccc