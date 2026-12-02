#!/usr/bin/env python3
"""Build the published monthly CSV and charts from DHCS Certified Eligibles table 2."""

import argparse
from collections import Counter, defaultdict
import csv
import hashlib
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.ticker import PercentFormatter

OUTPUT = Path(__file__).resolve().parents[1] / "analyses" / "medi-cal-enrollment"
DELIVERY_SYSTEMS = ("Fee-for-Service", "Managed Care")
SOURCE_SHA256 = "59a62b13b78b96b57b2d0ec75e78c371f74f6cbdb13c5f0612d0e91a461c15e0"
MISSING_MONTH = "2025-10"
FIRST_PRELIMINARY = "2025-11"


def read_months(path):
    if hashlib.sha256(path.read_bytes()).hexdigest() != SOURCE_SHA256:
        raise ValueError("Expected the pinned DHCS October 2026 table 2 release")

    counts = defaultdict(Counter)
    totals = {}
    statuses = {}
    with path.open(encoding="utf-8-sig", newline="") as source:
        for row in csv.DictReader(source):
            month = row["Month of Eligibility"]
            system = row["Health Delivery System"]
            status = row["Status"]
            if statuses.setdefault(month, status) != status:
                raise ValueError(f"Mixed release statuses in {month}")
            amount = row["Total Eligibles"].replace(",", "")
            if row["County"] == "STATEWIDE":
                if system != "STATEWIDE" or month in totals:
                    raise ValueError(f"Unexpected statewide row in {month}")
                totals[month] = int(amount)
            elif system not in DELIVERY_SYSTEMS:
                raise ValueError(f"Unexpected delivery system {system!r}")
            elif amount:
                counts[month][system] += int(amount)
            elif row["Annotation Code"] not in {"1", "2"}:
                raise ValueError(f"An unannotated count is missing in {month}")

    calendar = [
        f"{index // 12:04d}-{index % 12 + 1:02d}"
        for index in range(2010 * 12, 2026 * 12 + 10)
    ]
    if set(calendar) - {MISSING_MONTH} != counts.keys() or counts.keys() != totals.keys():
        raise ValueError("Unexpected coverage in DHCS monthly series")

    monthly = {}
    for month in calendar:
        if month == MISSING_MONTH:
            monthly[month] = (None, None, None, None, "missing")
            continue
        ffs, managed = (counts[month][system] for system in DELIVERY_SYSTEMS)
        expected_status = "P" if month >= FIRST_PRELIMINARY else "F"
        if not ffs or not managed or statuses[month] != expected_status:
            raise ValueError(f"Unexpected delivery counts or status in {month}")
        if not 0 <= (totals[month] - ffs - managed) / totals[month] <= 0.001:
            raise ValueError(f"Delivery detail diverges from statewide total in {month}")
        monthly[month] = (
            ffs, managed, totals[month], ffs / (ffs + managed),
            "preliminary" if expected_status == "P" else "final",
        )
    return monthly


def plot(monthly, mobile=False):
    paper, ink, muted = "#fffefa", "#20382d", "#435c4f"
    months = list(monthly)
    shares = [
        float("nan") if row[3] is None else 100 * row[3]
        for row in monthly.values()
    ]
    start = months.index(FIRST_PRELIMINARY)
    fig, ax = plt.subplots(figsize=(4.2, 2.7) if mobile else (8, 2.7), dpi=200)
    fig.patch.set_facecolor(paper)
    ax.set_facecolor(paper)
    fig.subplots_adjust(left=.13 if mobile else .075, right=.982, bottom=.15, top=.86)
    ax.axvspan(start - .5, len(months) + 1, color="#e4e9df", linewidth=0)
    ax.fill_between(range(len(months)), shares, color="#dfede2", zorder=1)
    ax.plot(range(start), shares[:start], color="#216244", linewidth=2.3, zorder=3)
    ax.plot(range(start, len(months)), shares[start:], color="#216244",
            linewidth=2, linestyle="--", zorder=3)
    for month, offset in (
        ("2010-09", (4, -18)),
        ("2025-09", (-4, 16)),
    ):
        i = months.index(month)
        ax.scatter(i, shares[i], s=23, color="#216244", zorder=4)
        ax.annotate(f"{shares[i]:.1f}%", (i, shares[i]), xytext=offset, textcoords="offset points",
                    ha="left" if offset[0] > 0 else "right", color=ink,
                    fontsize=10, weight="bold", zorder=5)
    years = (2010, 2015, 2020, 2025) if mobile else (2010, 2013, 2016, 2019, 2022, 2025)
    ax.set_xticks([months.index(f"{year}-01") for year in years], years)
    ax.set_yticks([0, 10, 20, 30, 40, 50])
    ax.yaxis.set_major_formatter(PercentFormatter(decimals=0))
    ax.set_xlim(0, len(months) + 1)
    ax.set_ylim(0, 50)
    ax.grid(axis="y", color="#d9e1d7", linewidth=.65)
    ax.set_axisbelow(True)
    ax.tick_params(axis="both", length=0, labelsize=9, colors=muted, pad=5)
    fig.text(.13 if mobile else .075, .93, "Fee-for-service share of Medi-Cal enrollment",
             fontsize=9 if mobile else 10, color=ink, weight="bold")
    for spine in ax.spines.values():
        spine.set_visible(False)
    filename = "ffs-share-mobile.png" if mobile else "ffs-share.png"
    fig.savefig(OUTPUT / filename, facecolor=paper)
    plt.close(fig)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path, help="Pinned DHCS table 2 CSV")
    monthly = read_months(parser.parse_args().source)
    with (OUTPUT / "monthly-enrollment.csv").open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["month", "fee_for_service", "managed_care", "dhcs_statewide_total",
                         "fee_for_service_share", "status"])
        for month, (ffs, managed, total, share, status) in monthly.items():
            writer.writerow([month, ffs, managed, total,
                             f"{share:.8f}" if share is not None else "", status])
    plot(monthly)
    plot(monthly, mobile=True)


if __name__ == "__main__":
    main()
