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


def native_threshold(rows):
    fig, ax = plt.subplots(figsize=(4.8, 2.7))
    ready = (20, 40, 60, 80, 90, 95, 100)
    for field, colour, name, at in (("group_reach", "#257de0", "Everybody", (43, 52)), ("worst_served", "#6a4ce2", "Worst-served tenth", (63, 9))):
        ys = [100 * rows["best", f"hubs, medium/native{'' if p == 100 else f', {p / 100:g} ready'}"][field] for p in ready]
        line(ax, ready, ys, colour)
        ax.axhline(100 * rows["best", "hubs, medium/today"][field], color=colour, lw=1, ls=(0, (4, 3)), zorder=1)
        ax.text(*at, name, color="#1c1c1c", ha="right" if field == "group_reach" else "left")
    ax.text(20, 77, "today", fontsize=7.5, color="#555555")
    ax.text(20, 60, "today, worst-served", fontsize=7.5, color="#555555")
    ax.set_xticks((20, 40, 60, 80, 100), ["20", "40", "60", "80", "100%"])
    ax.set_yticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"])
    ax.set_xlabel("Repeaters able to relay native version 2 packets")
    ax.set_title("People reached by a native version 2 flood", pad=8)
    tidy(ax, (0, 102))
    fig.tight_layout()
    save(fig, "native-threshold")


TRAFFIC = {"hubs, very quiet": "0.1", "hubs, quiet": "0.5", "hubs, medium": "2", "hubs, busy": "5"}


def hubs_by_traffic(rows):
    fig, axes = plt.subplots(1, 2, figsize=(7, 2.55))
    for ax, (title, field, top) in zip(axes, (("Private messages never confirmed", "never_confirmed", 60), ("People reached by a group message", "group_reach", 100))):
        ends = []
        for kind, colour in (("today", COLOURS["Today (v1)"]), ("recommended", COLOURS["Stage 1"])):
            ys = [100 * rows["best", f"{n}/{kind}"][field] for n in TRAFFIC]
            line(ax, range(4), ys, colour)
            ends.append(ys[-1])
        end_labels(ax, 3, ends, top * .08)
        ax.set_xticks(range(4), TRAFFIC.values())
        ax.set_xlabel("Group messages per minute across the network")
        ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
        ax.set_title(title, pad=8)
        tidy(ax, (0, top))
    legend(fig, list(COLOURS.items())[:2], 1.09)
    fig.tight_layout(w_pad=2.5)
    save(fig, "hubs-by-traffic")


def everybody(rows):
    """Each person's share of group messages, sorted from the worst to the best served."""
    fig, axes = plt.subplots(1, 2, figsize=(7, 2.5), sharey=True)
    for ax, (key, title) in zip(axes, (("hubs, medium", "Hubs, 2 group messages a minute"), ("hubs, busy", "Hubs, 5 group messages a minute"))):
        for kind, colour in (("today", COLOURS["Today (v1)"]), ("recommended", COLOURS["Stage 1"])):
            people = sorted(rows["best", f"{key}/{kind}"]["people"])
            ax.plot([100 * (i + .5) / len(people) for i in range(len(people))], [100 * v for v in people], color=colour, lw=2, zorder=3)
        ax.axvspan(0, 10, color="#f3f3f3", zorder=0)
        ax.text(1, 97, "worst-served\ntenth", va="top", fontsize=7.5, color="#555555")
        ax.set_xticks([0, 25, 50, 75, 100], ["worst", "25%", "half", "75%", "best served"])
        ax.set_xlabel("All people, from the worst to the best served")
        ax.set_yticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"])
        ax.set_title(title, pad=8)
        ax.set_xlim(0, 100)
        tidy(ax, (0, 100))
    legend(fig, list(COLOURS.items())[:2], 1.1)
    fig.tight_layout(w_pad=2.5)
    save(fig, "everybody")


def hubs_recovery(rows):
    fig, axes = plt.subplots(1, 2, figsize=(7, 1.35))
    for ax, (title, key) in zip(axes, (("After 15% of repeaters vanish", "vanish"), ("After one or both people move", "move"))):
        for i, (kind, colour) in enumerate(zip(("today", "recommended", "native"), COLOURS.values())):
            v = 100 * rows["best", f"{key}/{kind}"]["confirmed_in_30s"]
            ax.barh(i, v, height=.74, color=colour)
            ax.annotate(f"{v:.0f}%", (v, i), xytext=(4, 0), textcoords="offset points", va="center")
        ax.set_yticks([])
        ax.invert_yaxis()
        ax.set_xticks([])
        ax.spines["bottom"].set_visible(False)
        ax.set_xlim(0, 100)
        ax.set_title(title, pad=6)
    legend(fig, COLOURS.items(), 1.2)
    fig.tight_layout(w_pad=2)
    save(fig, "hubs-recovery")


if __name__ == "__main__":
    rows = summarise.table()
    hubs_by_traffic(rows)
    everybody(rows)
    hubs_recovery(rows)
    native_threshold(rows)
    print("charts written to", OUT)
