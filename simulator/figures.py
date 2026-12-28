#!/usr/bin/env python3
"""Draws the charts in docs/figures from results/raw.jsonl.gz. Needs matplotlib."""
import itertools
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


def end_labels(ax, x, values, gap, floor=None, left=False):
    """Labels at the line ends, pushed apart where they would overlap."""
    order = sorted(range(len(values)), key=lambda i: values[i])
    at = [values[i] for i in order]
    if floor is not None:
        at[0] = max(at[0], floor)
    for i in range(1, len(at)):
        at[i] = max(at[i], at[i - 1] + gap)
    for y, i in zip(at, order):
        v = values[i]
        ax.annotate(f"{v:.0f}%" if v >= 1 or v == 0 else f"{v:.1f}%", (x, y), xytext=(-8 if left else 9, 0), ha="right" if left else "left", textcoords="offset points", va="center", annotation_clip=False)


def save(fig, name):
    OUT.mkdir(parents=True, exist_ok=True)
    fig.savefig(OUT / f"{name}.svg", bbox_inches="tight", facecolor="white")
    fig.savefig(OUT / f"{name}.png", bbox_inches="tight", facecolor="white", dpi=160)
    plt.close(fig)


def native_threshold(rows):
    fig, ax = plt.subplots(figsize=(4.8, 2.7))
    ready = (20, 40, 60, 80, 90, 95, 100)
    today = rows["update", "0%/today"]
    for field, colour, name in (("group_reach", "#257de0", "Everybody"), ("worst_served", "#6a4ce2", "Worst-served tenth")):
        ys = [100 * rows["ready", f"{p / 100:g}"][field] for p in ready]
        line(ax, ready, ys, colour)
        ax.axhline(100 * today[field], color=colour, lw=1, ls=(0, (4, 3)), zorder=1)
    ax.text(20, 100 * today["group_reach"] + 2, "everybody, today", fontsize=7.5, color="#555555")
    ax.text(20, 100 * today["worst_served"] - 7, "worst-served tenth, today", fontsize=7.5, color="#555555")
    ax.set_xticks((20, 40, 60, 80, 100), ["20", "40", "60", "80", "100%"])
    ax.set_yticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"])
    ax.set_xlabel("Repeaters able to relay native version 2 packets")
    ax.set_title("People reached by a native version 2 flood", pad=8)
    tidy(ax, (0, 102))
    legend(fig, [("Everybody", "#257de0"), ("Worst-served tenth", "#6a4ce2")], 1.08)
    fig.tight_layout()
    save(fig, "native-threshold")


LEVELS = {"quiet": "#86b6ef", "medium": "#257de0", "busy": "#0b3d78"}          # an order, so one hue from light to dark
METRICS = [("People reached by a\ngroup message", "group_reach"), ("... the worst-served\ntenth of people", "worst_served"), ("Private messages\nconfirmed within 30 s", "confirmed_in_30s"),
           ("Private messages\nconfirmed in the end", "confirmed"), ("Requests to repeaters\nanswered", "answered"), ("Airtime efficiency\n(ideal: 100%. Other scale)", "efficiency")]
SHORT = ["Group\nmessages\nreach", "... the\nworst\nserved", "Private,\nconfirmed\nin 30 s", "Private,\nconfirmed\nin the end", "Requests\nanswered", "Airtime\nefficiency"]


def label_sides(values, top):
    """For points above each other: put each label above (1) or below (-1), so that they keep clear of each other and of the points."""
    def cost(sides):
        at = [v + side * .09 * top for v, side in zip(values, sides)]
        pairs = [(i, j) for i in range(len(at)) for j in range(len(at)) if i != j]
        return (sum(max(0, .085 * top - abs(at[i] - at[j])) for i, j in pairs) + 2 * sum(max(0, .07 * top - abs(at[i] - values[j])) for i, j in pairs)
                + .002 * top * sum(side < 0 for side in sides))
    return min(itertools.product((1, -1), repeat=len(values)), key=cost)


def by_traffic(rows):
    """The main results: one line for each level of traffic, from today's firmware to stage 1 to version 2."""
    fig, axes = plt.subplots(2, 3, figsize=(7.2, 4.2))
    for ax, (title, field) in zip(axes.flat, METRICS):
        top = 20 if field == "efficiency" else 100
        values = {level: [100 * rows["final", f"{level}/{kind}"][field] for kind in ("today", "stage 1", "native")] for level in LEVELS}
        for level, colour in LEVELS.items():
            line(ax, range(3), values[level], colour)
        end_labels(ax, 0, [v[0] for v in values.values()], .105 * top, left=True)
        end_labels(ax, 2, [v[2] for v in values.values()], .105 * top)
        middle = [v[1] for v in values.values()]
        if max(middle) - min(middle) < .07 * top:
            ax.annotate(f"{min(middle):.0f} to {max(middle):.0f}%", (1, max(middle)), xytext=(0, 7), textcoords="offset points", va="bottom", ha="center")
        else:
            for v, side in zip(middle, label_sides(middle, top)):
                ax.annotate(f"{v:.0f}%", (1, v), xytext=(0, 6 * side), textcoords="offset points", va="bottom" if side > 0 else "top", ha="center", zorder=4)
        ax.set_xticks(range(3), ["Today", "Stage 1", "Version 2"])
        ax.set_xlim(-.78, 2.55)
        ax.set_yticks([top * k / 4 for k in range(5)], [*(f"{top * k / 4:.3g}" for k in range(4)), f"{top}%"], fontsize=7.3)
        ax.set_title(title, pad=13)
        tidy(ax, (0, top))
    legend(fig, [(f"{level[0].upper() + level[1:]} network", c) for level, c in LEVELS.items()], 1.04)
    fig.tight_layout(w_pad=2.2, h_pad=1.3)
    save(fig, "by-traffic")


def dots(names, series, name, baseline=None, height=.27, legend_items=None):
    """One row for each network or step, one panel for each figure. Higher is better in all of them."""
    fig, axes = plt.subplots(1, len(METRICS), figsize=(7.4, 1.05 + height * len(names)), sharey=True)
    for ax, title, (_, field) in zip(axes, SHORT, METRICS):
        ys = range(len(names))
        points = [[100 * r[field] for r in rows] for rows, _ in series]
        if len(points) == 2:
            for y, a, b in zip(ys, *points):
                ax.plot([a, b], [y, y], color="#c9c9c9", lw=2, zorder=2, solid_capstyle="round")
        if baseline:
            ax.axvline(100 * baseline[field], color="#8a8a8a", lw=1, ls=(0, (4, 3)), zorder=1)
        for (_, colour), values in zip(series, points):
            ax.scatter(values, ys, s=34, color=colour, edgecolor="white", linewidth=1, zorder=3, clip_on=False)
        for y, v in zip(ys, points[-1]):
            ax.annotate(f"{v:.0f}", (v, y), xytext=(6, 0), textcoords="offset points", va="center", fontsize=7.3, annotation_clip=False)
        ax.set_yticks(ys, names)
        ax.invert_yaxis() if ax is axes[0] else None
        ax.set_xlim(0, 118)
        ax.set_xticks([0, 50, 100], ["0", "50", "100%"], fontsize=7)
        ax.set_title(title, pad=6, fontsize=7.6)
        ax.grid(axis="x", color="#e7e7e7", lw=.8)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
        ax.spines["bottom"].set_visible(False)
    if legend_items:
        legend(fig, legend_items, 1 + .22 / fig.get_size_inches()[1])
    fig.tight_layout(w_pad=.7)
    save(fig, name)


def networks(rows):
    names = [n for n in summarise.ex.VARIED if n != "hubs"]
    dots([n[0].upper() + n[1:] for n in names], [([rows["vary", f"{n}/{kind}"] for n in names], colour) for kind, colour in (("today", COLOURS["Today (v1)"]), ("stage 1", COLOURS["Stage 1"]))],
         "networks", legend_items=list(COLOURS.items())[:2])


def updating(rows):
    import tables
    names = {k: v.replace("*", "").replace("the best-connected repeaters", "best-connected") for k, v in tables.UPDATE_NAMES.items()}
    dots(list(names.values()), [([rows["update", k] for k in names], COLOURS["Stage 1"])], "updating", baseline=rows["update", "0%/today"])


def parts(rows):
    names = {"timers": "New retry timers", "retries": "Hop retries", "retries, detours": "Hop retries, detours", "turns": "Turns, fewer relays, home repeaters", "turns, first": "... and private first, channel sensing",
             "turns, first, retries": "... and hop retries, detours"}
    dots([*names.values(), "All of stage 1"], [([rows["alone", k] for k in names] + [rows["update", "100%"]], COLOURS["Stage 1"])], "parts", baseline=rows["update", "0%/today"])


def traffic_mix(rows):
    """What fills the air: two real networks and the model. The shares of relay airtime are from docs/real-networks.md."""
    kinds = (("Group messages", "#257de0", "air_groups"), ("Requests, logins, routes", "#f47230", "air_requests"), ("Adverts", "#00b894", "air_adverts"), ("Private messages", "#f2a600", "air_private"))
    model = rows["final", "medium/today"]
    bars = {"Belgium and neighbours": (34, 40, 18, 9), "Greater Boston": (37, 36, 20, 7), "The model": tuple(100 * model[f] for *_, f in kinds)}
    fig, ax = plt.subplots(figsize=(6.6, 1.25))
    for y, (name, shares) in enumerate(bars.items()):
        left, scale = 0, 100 / sum(shares)
        for (_, colour, _), v in zip(kinds, shares):
            ax.barh(y, v * scale, left=left, height=.62, color=colour, edgecolor="white", linewidth=1.6)
            ax.text(left + v * scale / 2, y, f"{v:.0f}%", ha="center", va="center", color="#1c1c1c", fontsize=7.8)
            left += v * scale
    ax.set_yticks(range(3), bars)
    ax.invert_yaxis()
    ax.set_xticks([])
    ax.set_xlim(0, 100)
    ax.tick_params(length=0)
    ax.spines["bottom"].set_visible(False)
    legend(fig, [(n, c) for n, c, _ in kinds], 1.17)
    fig.tight_layout()
    save(fig, "traffic-mix")


def everybody(rows):
    """Each person's share of group messages, sorted from the worst to the best served."""
    fig, axes = plt.subplots(1, 3, figsize=(7, 2.35), sharey=True)
    for ax, level in zip(axes, LEVELS):
        for kind, colour in (("today", COLOURS["Today (v1)"]), ("stage 1", COLOURS["Stage 1"])):
            people = sorted(rows["final", f"{level}/{kind}"]["people"])
            ax.plot([100 * (i + .5) / len(people) for i in range(len(people))], [100 * v for v in people], color=colour, lw=2, zorder=3)
        ax.axvspan(0, 10, color="#f3f3f3", zorder=0)
        ax.set_xticks([0, 50, 100], ["worst\nserved", "half", "best\nserved"])
        ax.set_yticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"])
        ax.set_title(f"{level[0].upper() + level[1:]} traffic", pad=8)
        ax.set_xlim(0, 100)
        tidy(ax, (0, 100))
    legend(fig, list(COLOURS.items())[:2], 1.1)
    fig.tight_layout(w_pad=2)
    save(fig, "everybody")


def recovery(rows):
    fig, axes = plt.subplots(1, 2, figsize=(7, 1.35))
    for ax, (title, key) in zip(axes, (("After 15% of repeaters vanish", "vanish"), ("After one or both people move", "move"))):
        for i, (kind, colour) in enumerate(zip(("today", "stage 1", "native"), COLOURS.values())):
            v = 100 * rows["change", f"{key}/{kind}"]["confirmed_in_30s"]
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
    save(fig, "recovery")


if __name__ == "__main__":
    rows = summarise.table()
    by_traffic(rows)
    everybody(rows)
    networks(rows)
    updating(rows)
    parts(rows)
    traffic_mix(rows)
    recovery(rows)
    native_threshold(rows)
    print("charts written to", OUT)
