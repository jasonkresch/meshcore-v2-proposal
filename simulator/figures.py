#!/usr/bin/env python3
"""Draws the charts in docs/figures from results/raw.jsonl.gz. Needs matplotlib."""
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

import summarise

OUT = Path(__file__).parent.parent / "docs/figures"
COLOURS = {"Today (v1)": "#f47230", "Stage 1": "#00b894", "Version 2": "#257de0"}
BY_DENSITY = {8: ("Sparse", "#257de0"), 25: ("Dense", "#6a4ce2")}
TITLES = {8: "Sparse: about 8 neighbours each", 25: "Dense: about 25 neighbours each"}
plt.rcParams.update({
    "font.family": ["Inter", "DejaVu Sans"], "font.size": 8.5, "axes.titlesize": 9, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False, "axes.edgecolor": "#c9c9c9", "axes.labelcolor": "#555555",
    "xtick.color": "#555555", "ytick.color": "#555555", "svg.fonttype": "path"})


def tidy(ax, ylim=None):
    ax.grid(axis="y", color="#e7e7e7", lw=.8)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    if ylim:
        ax.set_ylim(*ylim)


def legend(fig, items, y):
    handles = [Line2D([], [], marker="o", ls="", ms=7, color=c, label=name) for name, c in items]
    fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(.01, y), ncol=len(items), frameon=False, handletextpad=.2, columnspacing=1.6)


def line(ax, xs, ys, colour):
    ax.plot(xs, ys, color=colour, lw=2, marker="o", ms=6, mec="white", mew=1.2, clip_on=False, zorder=3)


def end_labels(ax, x, values, gap, floor=None):
    """Labels at the line ends, pushed apart where they would overlap."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    at = [values[i] for i in order]
    if floor is not None:
        at[0] = max(at[0], floor)
    for i in range(1, len(at)):
        at[i] = max(at[i], at[i - 1] + gap)
    for y, i in zip(at, order):
        v = values[i]
        ax.annotate(f"{v:.0f}%" if v >= 1 or v == 0 else f"{v:.1f}%", (x, y), xytext=(9, 0), textcoords="offset points", va="center", annotation_clip=False)


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.svg", bbox_inches="tight", facecolor="white")
    fig.savefig(OUT / f"{name}.png", bbox_inches="tight", facecolor="white", dpi=160)
    plt.close(fig)


def by_traffic(rows):
    fig, axes = plt.subplots(1, 2, figsize=(7, 2.55), sharey=True)
    rates = (.5, 2, 5, 10)
    for ax, n in zip(axes, TITLES):
        ends = []
        for mode, colour in enumerate(COLOURS.values()):
            ys = [100 * rows["load", f"{n}/{r}/{mode}"]["confirmed_in_30s"] for r in rates]
            line(ax, range(4), ys, colour)
            ends.append(ys[-1])
        end_labels(ax, 3, ends, 7.5)
        ax.set_xticks(range(4), ["0.5", "2", "5", "10"])
        ax.set_yticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"])
        ax.set_xlabel("Group messages per minute across the network")
        ax.set_title(TITLES[n], pad=8)
        tidy(ax, (0, 100))
    legend(fig, COLOURS.items(), 1.09)
    fig.tight_layout(w_pad=2.5)
    save(fig, "confirmed-in-30s")


def bars(rows, panels, name, unit, field_scale=1):
    fig, axes = plt.subplots(1, 2, figsize=(7, 1.95))
    for ax, (title, value) in zip(axes, panels):
        for block, n in enumerate(TITLES):
            for mode, colour in enumerate(COLOURS.values()):
                v = value(rows, n, mode) * field_scale
                ax.barh(4 * block + mode, v, height=.78, color=colour)
                ax.annotate(f"{v:.0f}{unit}", (v, 4 * block + mode), xytext=(4, 0), textcoords="offset points", va="center")
        ax.set_yticks([1, 5], ["Sparse", "Dense"])
        ax.invert_yaxis()
        ax.set_xticks([])
        ax.spines["bottom"].set_visible(False)
        ax.tick_params(length=0)
        ax.margins(x=.14)
        ax.set_title(title, pad=6)
    legend(fig, COLOURS.items(), 1.13)
    fig.tight_layout(w_pad=2)
    save(fig, name)


def by_adoption(rows):
    fig, axes = plt.subplots(1, 2, figsize=(7, 2.3))
    shares = (0, .1, .25, .5, .75, 1)
    for ax, (title, field) in zip(axes, (("Total network airtime, relative to today", "airtime_per_hour_s"), ("Direct messages never confirmed", "never_confirmed"))):
        ends = []
        for n, (_, colour) in BY_DENSITY.items():
            points = [rows["load", f"{n}/5/0"], *(rows["mix", f"{n}/{s}"] for s in shares[1:-1]), rows["load", f"{n}/5/1"]]
            base = points[0][field] if field == "airtime_per_hour_s" else 1
            ys = [100 * p[field] / base for p in points]
            line(ax, [100 * s for s in shares], ys, colour)
            ends.append(ys[-1])
        end_labels(ax, 100, ends, *((7, None) if field == "airtime_per_hour_s" else (1.6, .55)))
        ax.set_xticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"])
        ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
        ax.set_xlabel("Nodes running Stage 1")
        ax.set_title(title, pad=8)
        tidy(ax, (0, None))
    legend(fig, BY_DENSITY.values(), 1.1)
    fig.tight_layout(w_pad=2.5)
    save(fig, "partial-adoption")


def native_threshold(rows):
    fig, ax = plt.subplots(figsize=(4.8, 2.6))
    for n, (_, colour) in BY_DENSITY.items():
        line(ax, range(10, 101, 10), [100 * rows["native", f"{n}/{p}"]["group_reach"] for p in range(10, 101, 10)], colour)
    ax.text(12.5, 69, "Dense")
    ax.text(43, 80, "Sparse")
    ax.set_xticks(range(10, 101, 10), [str(p) for p in range(10, 100, 10)] + ["100%"])
    ax.set_yticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"])
    ax.set_xlabel("Repeaters able to relay native version 2 packets")
    ax.set_title("People reached by a native version 2 flood", pad=8)
    tidy(ax, (0, 102))
    fig.tight_layout()
    save(fig, "native-threshold")


if __name__ == "__main__":
    rows = summarise.table()
    by_traffic(rows)
    bars(rows, (("Airtime per group message", lambda r, n, m: r["load", f"{n}/5/{m}"]["airtime_per_group_s"]),
                ("Airtime per direct message, with retries and receipts", lambda r, n, m: r["load", f"{n}/5/{m}"]["airtime_per_direct_s"])), "airtime", " s")
    bars(rows, (("After 15% of repeaters vanish", lambda r, n, m: r["fail", f"{n}/{m}"]["confirmed_in_30s"]),
                ("After one or both people move", lambda r, n, m: r["move", f"{n}/{m}"]["confirmed_in_30s"])), "recovery", "%", 100)
    by_adoption(rows)
    native_threshold(rows)
    print("charts written to", OUT)
