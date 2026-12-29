#!/usr/bin/env python3
"""Draws the charts in docs/figures from results/raw.jsonl.gz. Needs matplotlib."""
import itertools
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

import frontier as losses
import summarise

OUT = Path(__file__).parent.parent / "docs/figures"
COLOURS = {"Current firmware": "#f47230", "Parts 1 and 2": "#00b894", "All four parts": "#257de0"}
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


SHAPES = {"hubs": ("With hubs", "#257de0"), "dense": ("Dense", "#6a4ce2"), "sparse": ("Sparse", "#00b894")}
PARTS = ("1 logic", "2 maps", "3 messages", "4 packets")


def four_parts(rows):
    """What each part of the proposal adds, on three kinds of networks."""
    fig, axes = plt.subplots(2, 3, figsize=(7.2, 4.4))
    for ax, (title, field) in zip(axes.flat, METRICS):
        values = {k: [100 * rows["mixed", f"{k}/{x}"][field] for x in ("today", *(f"1/{p}" for p in PARTS))] for k in SHAPES}
        top = 25 if field == "efficiency" else 100
        for k, (_, colour) in SHAPES.items():
            line(ax, range(5), values[k], colour)
        end_labels(ax, 0, [v[0] for v in values.values()], .1 * top, left=True)
        end_labels(ax, 4, [v[4] for v in values.values()], .1 * top)
        ax.set_xticks(range(5), ["Today", "1", "2", "3", "4"])
        ax.set_xlim(-1.45, 5.1)
        ax.set_yticks([top * k / 4 for k in range(5)], [*(f"{top * k / 4:.3g}" for k in range(4)), f"{top}%"], fontsize=7.3)
        ax.set_title(title, pad=9)
        tidy(ax, (0, top))
    for ax in axes[1]:
        ax.set_xlabel("with the parts up to")
    legend(fig, SHAPES.values(), 1.04)
    fig.tight_layout(w_pad=2, h_pad=1.2)
    save(fig, "four-parts")


def mixed(rows):
    """While only a part of the repeaters has been updated."""
    shares = (0, .25, .5, .75, .9, 1)
    fig, axes = plt.subplots(1, 4, figsize=(7.4, 2.35))
    for ax, (title, field) in zip(axes, (("Private messages\nconfirmed in 30 s", "confirmed_in_30s"), ("Private messages\nconfirmed at any time", "confirmed"),
                                         ("Requests to repeaters\nanswered", "answered"), ("People reached by\na group message", "group_reach"))):
        ends = []
        for k, (_, colour) in SHAPES.items():
            for part, style in (("2 maps", dict(ls=(0, (3, 2)), lw=1.2, alpha=.8)), ("4 packets", dict(lw=2, marker="o", ms=4.5, mec="white", mew=.9))):
                ys = [100 * rows["mixed", f"{k}/today" if x == 0 else f"{k}/{x:g}/{part}"][field] for x in shares]
                ax.plot([100 * x for x in shares], ys, color=colour, clip_on=False, zorder=3, **style)
            ends.append(ys[-1])
        end_labels(ax, 100, ends, 9.5)
        ax.set_xticks([0, 25, 50, 75, 100], ["0", "", "50", "", "100%"], fontsize=7.3)
        ax.set_yticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"], fontsize=7.3)
        ax.set_xlabel("Repeaters updated", fontsize=7.6)
        ax.set_title(title, pad=11, fontsize=8)
        tidy(ax, (0, 104))
    legend(fig, SHAPES.values(), 1.12)
    fig.tight_layout(w_pad=1.1)
    save(fig, "mixed")


LEVELS = {"quiet": "#86b6ef", "medium": "#257de0", "busy": "#0b3d78"}          # an order, so one hue from light to dark
METRICS = [("People reached by a\ngroup message", "group_reach"), ("Worst-served tenth\nof people", "worst_served"), ("Private messages\nconfirmed within 30 s", "confirmed_in_30s"),
           ("Private messages\nconfirmed at any time", "confirmed"), ("Requests to repeaters\nanswered", "answered"), ("Airtime efficiency\n(note the scale)", "efficiency")]
SHORT = ["Group\nmessages\nreach", "Worst-\nserved\ntenth", "Private,\nconfirmed\nin 30 s", "Private,\nconfirmed\nat any time", "Requests\nanswered", "Airtime\nefficiency"]


def label_sides(values, top):
    """For points above each other: put each label above (1) or below (-1), so that they keep clear of each other and of the points."""
    def cost(sides):
        at = [v + side * .09 * top for v, side in zip(values, sides)]
        pairs = [(i, j) for i in range(len(at)) for j in range(len(at)) if i != j]
        return (sum(max(0, .085 * top - abs(at[i] - at[j])) for i, j in pairs) + 2 * sum(max(0, .07 * top - abs(at[i] - values[j])) for i, j in pairs)
                + .002 * top * sum(side < 0 for side in sides))
    return min(itertools.product((1, -1), repeat=len(values)), key=cost)


def by_traffic(rows):
    """One line for each level of traffic, from today's firmware to parts 1 and 2 to all four."""
    fig, axes = plt.subplots(2, 3, figsize=(7.2, 4.2))
    for ax, (title, field) in zip(axes.flat, METRICS):
        top = 20 if field == "efficiency" else 100
        values = {level: [100 * rows["final", f"{level}/{kind}"][field] for kind in ("today", "stage 1", "v2")] for level in LEVELS}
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
        ax.set_xticks(range(3), ["Today", "1 and 2", "All four"])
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
    dots([n[0].upper() + n[1:] for n in names], [([rows["vary", f"{n}/{kind}"] for n in names], colour) for kind, colour in (("today", COLOURS["Current firmware"]), ("stage 1", COLOURS["Parts 1 and 2"]))],
         "networks", legend_items=list(COLOURS.items())[:2])


def updating(rows):
    import tables
    names = {k: v.replace("*", "").replace("the best-connected repeaters", "best-connected") for k, v in tables.UPDATE_NAMES.items()}
    dots(list(names.values()), [([rows["update", k] for k in names], COLOURS["Parts 1 and 2"])], "updating", baseline=rows["update", "0%/today"])


def parts(rows):
    names = {"timers": "Timeouts", "retries": "Hop retries", "retries, detours": "Hop retries and detours", "turns": "Relay order, leaving out relays*", "turns, first": "+ priority, channel sensing",
             "turns, first, retries": "+ hop retries and detours"}
    dots([*names.values(), "Parts 1 and 2 complete"], [([rows["alone", k] for k in names] + [rows["update", "100%"]], COLOURS["Parts 1 and 2"])], "parts", baseline=rows["update", "0%/today"])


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
        for kind, colour in (("today", COLOURS["Current firmware"]), ("stage 1", COLOURS["Parts 1 and 2"])):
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
        for i, (kind, colour) in enumerate(zip(("today", "stage 1", "v2"), COLOURS.values())):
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


GROWTH = {"today": ("Current firmware", COLOURS["Current firmware"]), "1 + first hop, automatic": ("Part 1 with the limit", COLOURS["Parts 1 and 2"]),
          "all + first hop, automatic": ("All parts with the limit", COLOURS["All four parts"])}


def growth(rows):
    """Networks that get larger, and an area that gets denser."""
    sizes = (125, 250, 500, 1000)
    fig, axes = plt.subplots(2, 4, figsize=(7.4, 4.3))
    for row, (group, what) in zip(axes, (("large", "A larger area"), ("denser", "The same area, denser"))):
        for ax, (title, field) in zip(row, (("Channel in use", "channel_busy"), ("Group messages reach\nthe nearest people", "local_reach"), ("Group messages reach\nthe whole network", "group_reach"),
                                              ("Private messages nearby\nconfirmed in 30 s", "near_in_30s"))):
            ends = []
            for kind, (_, colour) in GROWTH.items():
                ys = [100 * rows[group, f"{n}/quiet/{kind}"][field] for n in sizes]
                line(ax, range(4), ys, colour)
                ends.append(ys[-1])
            end_labels(ax, 3, ends, 13)
            ax.set_xticks(range(4), ["125", "250", "500", "1,000"], fontsize=6.8)
            ax.set_yticks([0, 25, 50, 75, 100], ["0", "25", "50", "75", "100%"], fontsize=7.3)
            ax.set_xlabel("Repeaters", fontsize=7.6)
            ax.set_title(title, pad=11, fontsize=7.2)
            tidy(ax, (0, 104))
        row[0].annotate(what, (0, 1), xytext=(-24, 37), xycoords="axes fraction", textcoords="offset points", fontsize=9.5, fontweight="bold", color="#1c1c1c", annotation_clip=False)
    legend(fig, GROWTH.values(), 1.06)
    fig.tight_layout(w_pad=.9, h_pad=2.6)
    save(fig, "growth")


def frontier(total):
    """What gets lost with stricter and looser limits."""
    def point(rule):
        r = total["check", rule]
        late = (r["confirmed"] - r["in_30s"]) / 3
        return 100 * (1 - (r["nearby"] + r["everybody"]) / 2), 100 * (1 - r["confirmed"] + late + 1 - r["answered"]) / 2
    fig, ax = plt.subplots(figsize=(7.2, 3.9))
    blue, green, orange, grey = "#1f6fd1", COLOURS["Parts 1 and 2"], COLOURS["Current firmware"], "#6b6b6b"
    hops = [f"hops {v}" for v in (.3, .6, .9, 1.2)] + ["proposed", "hops 2.7", "hops 4", "no limit"]
    far = [f"distance {u}%" for u in (25, 40, 60, 90)] + ["no limit"]
    for rules, colour, name in ((far, green, "Limit by distance"), (hops, blue, "Limit by hops")):
        xs, ys = zip(*map(point, rules))
        ax.plot(xs, ys, color=colour, lw=1.8, marker="o", ms=4.5, mec="white", mew=.9, zorder=3, label=name)
    marks = {"today": ("Current firmware", orange, (-82, -3)), "no limit": ("No limit", grey, (-6, 9)), "proposed": ("Proposed", blue, (-6, -15)), "draft 12, distance": ("Draft 12, by distance", green, (8, -3)), "part 1, proposed": ("Proposed, part 1 only", blue, (-30, 9)), "part 1, no limit": ("No limit, part 1 only", grey, (8, -3))}
    for rule, (name, colour, offset) in marks.items():
        x, y = point(rule)
        ax.plot([x], [y], "o", color=colour, ms=8, mec="white", mew=1.2, zorder=4)
        ax.annotate(name, (x, y), xytext=offset, textcoords="offset points", fontsize=7.6, color="#1c1c1c")
    ax.annotate("Better", (.075, .1), xytext=(.17, .23), xycoords="axes fraction", textcoords="axes fraction", fontsize=8, color=grey, arrowprops=dict(arrowstyle="->", color=grey, lw=1))
    ax.set_xlabel("Group messages lost", fontsize=8)
    ax.set_ylabel("Private messages and requests lost", fontsize=8)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.yaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.set_xlim(10, None)
    ax.set_ylim(0, None)
    ax.grid(color="#e4e4e4", lw=.7)
    ax.tick_params(labelsize=7.5, length=0)
    for side in ("top", "right", "left"):
        ax.spines[side].set_visible(False)
    ax.legend(frameon=False, fontsize=7.8, loc="upper left")
    fig.tight_layout()
    save(fig, "frontier")


if __name__ == "__main__":
    frontier(losses.table()[0])
    rows = summarise.table()
    growth(rows)
    by_traffic(rows)
    everybody(rows)
    networks(rows)
    updating(rows)
    parts(rows)
    traffic_mix(rows)
    recovery(rows)
    four_parts(rows)
    mixed(rows)
    print("charts written to", OUT)
