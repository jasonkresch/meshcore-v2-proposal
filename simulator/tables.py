#!/usr/bin/env python3
"""Fills in the result tables of the Markdown files, between <!-- table: name --> and <!-- end -->.

Also runs switching.c, which takes about 10 seconds, and keeps its output in results/switching.csv.
"""
import csv
import re
import subprocess

import summarise

ROOT = summarise.ex.HERE.parent


def pct(x):
    x *= 100
    return "0%" if x == 0 else f"{x:.1f}%" if x < 9.95 else f"{x:.0f}%"


def share(x):
    return f"{100 * x:.0f}%"


def grid(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|---" + "|---:" * (len(head) - 1) + "|", *("| " + " | ".join(r) + " |" for r in rows)])


HUBS_NAMES = {"hubs, quiet": "Hubs, quiet (0.5 group messages a minute)", "hubs, medium": "Hubs, medium (2)", "hubs, busy": "Hubs, busy (5)",
              "hubs, homes": "Hubs, 15% of people below their own repeater", "hubs, bursts": "Hubs, people answering in bursts",
              "even 4": "Even, 4 neighbours", "even 8": "Even, 8 neighbours, busy", "even 25": "Even, 25 neighbours, busy"}


def hubs(t):
    rows = []
    for key, name in HUBS_NAMES.items():
        x = [t["hubs", f"{key}/{kind}"] for kind in ("today", "prototype", "revised", "chance")]
        rows.append([name, " / ".join(share(r["group_reach"]) for r in x[:3]), " / ".join(share(r["lose_over_5_points"]) for r in (x[3], *x[1:3])),
                     " / ".join(share(r["confirmed_in_30s"]) for r in x[:3]), " / ".join(share(r["never_confirmed"]) for r in x[:3]),
                     " / ".join(f"{r['group_delay_s']:.1f}" for r in x[:3]) + " s", " / ".join(share(r["airtime_per_hour_s"] / x[0]["airtime_per_hour_s"]) for r in x[1:3])])
    return grid(["Network", "Group messages reach: today / first / revised", "People who lose over 5 points: by chance / first / revised", "Confirmed in 30 s: today / first / revised",
                 "Never confirmed: today / first / revised", "Group message takes: today / first / revised", "Airtime against today: first / revised"], rows)


AIRTIME_NAMES = {"hubs 0.1": "Hubs, very quiet (0.1 group messages a minute)", "hubs 0.5": "Hubs, 0.5 a minute", "hubs 2": "Hubs, 2 a minute", "hubs 5": "Hubs, 5 a minute",
                 "even8 0.1": "Even, 8 neighbours, very quiet", "even25 5": "Even, 25 neighbours, 5 a minute"}
DENSITY_NAMES = {"75 repeaters": "75 repeaters", "hubs 2": "150 repeaters", "300 repeaters": "300 repeaters"}


def airtime(t, names=AIRTIME_NAMES):
    rows = []
    for key, name in names.items():
        x = [t["airtime", f"{key}/{kind}"] for kind in ("today", "relay all", "revised")]
        rows.append([name, share(x[0]["channel_busy"]), *(" / ".join(share(r[f]) for r in x) for f in ("group_reach", "confirmed_in_30s", "never_confirmed")),
                     " / ".join(share(r["airtime_per_hour_s"] / x[0]["airtime_per_hour_s"]) for r in x[1:])])
    return grid(["Network", "Channel busy today", "Group messages reach: today / relay all / leave out", "Confirmed in 30 s", "Never confirmed", "Airtime against today: relay all / leave out"], rows)


WINDOW_NAMES = {"today": "*Today's firmware*", "fixed 1": "Random, up to 1 packet length", "fixed 2.5": "Up to 2.5, as today", "fixed 10": "Up to 10", "by neighbours": "Grows with all neighbours (first design)",
                "hubs first": "Grows with the better-connected ones (revised design)", "in turn": "**In turn, the most useful first, and flexible**"}


def window(t):
    rows = []
    for key, name in WINDOW_NAMES.items():
        x, today = [t["window", f"{n}/{key}"] for n in ("hubs 0.5", "hubs 3", "even25 5")], [t["window", f"{n}/today"] for n in ("hubs 0.5", "hubs 3", "even25 5")]
        rows.append([name, *(" / ".join(share(r[f]) for r in x) for f in ("group_reach", "confirmed_in_30s", "never_confirmed")), " / ".join(f"{r['group_delay_s']:.1f}" for r in x) + " s",
                     " / ".join(share(r["airtime_per_hour_s"] / z["airtime_per_hour_s"]) for r, z in zip(x, today))])
    return grid(["Wait before relaying", "Group messages reach: hubs, quiet / hubs, busy / even and dense", "Confirmed in 30 s", "Never confirmed", "Group message takes", "Airtime against today"], rows)


CHANGEOVER = {"today": "Nobody has updated", "people only": "Companions only", "25%": "A quarter of all, at random", "25%, hubs first": "A quarter, the best-connected repeaters first",
              "50%": "Half", "75%": "Three quarters", "repeaters only": "All repeaters, no companions", "recommended": "**Everybody**"}


def pairs(rows, field, show=share):
    return " → ".join(show(r[field]) for r in rows)


def changeover(t):
    base = t["best", "hubs, medium/today"]
    rows = []
    for key, name in CHANGEOVER.items():
        r = t["best", f"hubs, medium/{key}"]
        rows.append([name, share(r["group_reach"]), share(r["worst_served"]), share(r["confirmed_in_30s"]), share(r["never_confirmed"]), f"{r['group_delay_s']:.1f} s", share(r["airtime_per_hour_s"] / base["airtime_per_hour_s"]),
                     "" if key == "today" else share(r["lose_over_5_points"])])
    return grid(["Who has updated", "Group messages reach", "Worst served", "Private: confirmed in 30 s", "Never confirmed", "Group message takes", "Airtime", "Lose over 5 points"], rows)


def guard(t):
    rows = []
    for key in ("hubs, quiet", "hubs, medium", "hubs, bursts", "even 25"):
        x = [t["guard", f"{key}/{kind}"] for kind in ("today", "chance", "in turn", "home repeater", "everybody")]
        rows.append([HUBS_NAMES[key], *(" / ".join(share(r[f]) for r in (x[0], *x[2:])) for f in ("group_reach", "never_confirmed")), " / ".join(share(r["airtime_per_hour_s"] / x[0]["airtime_per_hour_s"]) for r in x[2:]),
                     " / ".join(share(r["lose_over_5_points"]) for r in x[1:]), " / ".join(f"{100 * r['worst_change']:+.0f}" for r in x[1:])])
    return grid(["Network", "Group messages reach: today / in turn / home repeater for some / for everybody", "Never confirmed", "Airtime against today: in turn / some / everybody",
                 "People who lose over 5 points: by chance / in turn / some / everybody", "Worst change, in points"], rows)


def in_turn(t):
    rows = []
    for key, name in (HUBS_NAMES | {"25": "Hubs, medium, a quarter upgraded", "50": "Hubs, medium, half upgraded"}).items():
        part = {"25": " on 0.25", "50": " on 0.5"}.get(key, "")
        base = "hubs, medium" if part else key
        x = [t["hubs", f"{base}/today"], t["hubs", f"{base}/revised{part}"], t["hubs", f"{base}/in turn{part}"]]
        rows.append([name, *(" / ".join(share(r[f]) for r in x) for f in ("group_reach", "confirmed_in_30s", "never_confirmed")), " / ".join(f"{r['group_delay_s']:.1f}" for r in x) + " s",
                     " / ".join(share(r["airtime_per_hour_s"] / x[0]["airtime_per_hour_s"]) for r in x[1:]), " / ".join(share(r["lose_over_5_points"]) for r in x[1:])])
    return grid(["Network", "Group messages reach: today / revised / in turn", "Confirmed in 30 s", "Never confirmed", "Group message takes", "Airtime against today: revised / in turn", "People who lose over 5 points: revised / in turn"], rows)


MAIN = [("People reached by a group message", "group_reach"), ("... the worst-served tenth of people", "worst_served"), ("Private messages confirmed within 30 s", "confirmed_in_30s"),
        ("Private messages confirmed in the end", "confirmed"), ("Requests to repeaters answered", "answered"), ("Airtime efficiency (100% = ideal)", "efficiency")]


def final(t):
    kinds = ("today", "stage 1", "native")
    rows = [[name, *(share(t["final", f"{level}/{kind}"][field]) for level in ("quiet", "medium", "busy") for kind in kinds)] for name, field in MAIN]
    return grid(["Higher is better", "Quiet: today", "Stage 1", "Version 2", "Medium: today", "Stage 1", "Version 2", "Busy: today", "Stage 1", "Version 2"], rows)


COLUMNS = [("Group messages reach", "group_reach"), ("Worst served", "worst_served"), ("Private, confirmed in 30 s", "confirmed_in_30s"), ("Private, confirmed", "confirmed"),
           ("Requests answered", "answered"), ("Airtime efficiency", "efficiency")]


def vary(t):
    rows = []
    for level in ("quiet", "medium", "busy"):
        x = [t["final", f"{level}/{kind}"] for kind in ("today", "stage 1")]
        rows.append([f"**Hubs, {level} traffic**", *(pairs(x, f) for _, f in COLUMNS), share(x[1]["not_worse"])])
    for name in summarise.ex.VARIED:
        if name != "hubs":
            x = [t["vary", f"{name}/{kind}"] for kind in ("today", "stage 1")]
            rows.append([name[0].upper() + name[1:], *(pairs(x, f) for _, f in COLUMNS), share(x[1]["not_worse"])])
    return grid(["Today → stage 1", *(c for c, _ in COLUMNS), "Nobody worse off"], rows)


ALONE_NAMES = {"retries": "Hop retries ([#2670](https://github.com/meshcore-dev/MeshCore/pull/2670))", "retries, detours": "Hop retries and detours", "timers": "New retry timers",
               "turns": "Taking turns, leaving out relays, home repeaters (patches 0001, 0006)", "turns, first": "The same, private first, listening before sending (0001, 0002, 0006)",
               "turns, first, half": "The same, on half of the nodes", "turns, first, retries": "Everything but the new timers"}


def alone(t):
    def row(name, r):
        return [name, *(share(r[f]) for _, f in COLUMNS), share(r["not_worse"]) if name[0] != "*" or "Stage" in name else ""]
    return grid(["Added to today's firmware", *(c for c, _ in COLUMNS), "Nobody worse off"],
                [row("*Nothing*", t["update", "0%/today"]), *(row(n, t["alone", k]) for k, n in ALONE_NAMES.items()), row("**All of Stage 1**", t["update", "100%"])])


UPDATE_NAMES = {"0%/today": "Nobody", "people only": "Companions only", "25%": "A quarter of all, at random", "25%, hubs first": "A quarter, the best-connected repeaters first",
                "50%": "Half", "75%": "Three quarters", "repeaters only": "All repeaters, no companions", "100%": "**Everybody**"}


def update(t):
    return grid(["Who has updated", *(c for c, _ in COLUMNS), "Nobody worse off"],
                [[n, *(share(t["update", k][f]) for _, f in COLUMNS), "" if k == "0%/today" else share(t["update", k]["not_worse"])] for k, n in UPDATE_NAMES.items()])


def density_final(t):
    rows = []
    for key, name in (("half as many repeaters", "75 repeaters"), ("hubs", "150"), ("twice as many repeaters", "300")):
        rows.append([name, *(pairs([t["vary", f"{key}/{kind}"] for kind in ("today", "stage 1")], f) for _, f in COLUMNS)])
    return grid(["Today → stage 1", *(c for c, _ in COLUMNS)], rows)


def short_ids_final(t):
    rows = [("Today's firmware", "hubs/today"), ("Stage 1, 1-byte IDs", "hubs/stage 1"), ("Stage 1, 2-byte IDs", "2-byte IDs/stage 1")]
    return grid(["Hubs, medium traffic", *(c for c, _ in COLUMNS)], [[name, *(share(t["vary", key][f]) for _, f in COLUMNS)] for name, key in rows])


def totals(t):
    n = summarise.totals()
    return grid(["Simulated so far", ""], [["Runs", f"{n['runs']:,}"], ["Hours of network time", f"{n['hours']:,.0f}"], ["Messages followed from sender to recipients", f"{n['messages'] / 1e6:.1f} million"]])


def switching():
    out = subprocess.run([str(summarise.ex.HERE / "switching")], capture_output=True, text=True, check=True).stdout
    (summarise.ex.HERE / "results/switching.csv").write_text(out)
    found = {(r["rule"], int(r["repeaters_heard"]), int(r["v2_arrives_percent"])): r for r in csv.DictReader(out.splitlines())}
    rows = []
    for heard in (15, 40, 80):
        for arrives in (100, 90, 70):
            row = [f"{heard}", f"{arrives}%"]
            for rule in ("proposal draft 2", "proposed"):
                r = found[rule, heard, arrives]
                row.append(f"{float(r['time_on_percent']):.0f}%")
            often = float(r["time_on_percent"]) >= 5
            rows.append(row + [r["median_days_until_on"] if often else "rarely on", r["fallbacks_per_year_on"] if often else ""])
    return grid(["Repeaters heard", "Version 2 gets through, against version 1", "Time switched on: 7 days, 95%, 85%", "Time switched on: 28 days, 90%, 75%",
                 "Days until on (median)", "Falls back, times a year"], rows)


if __name__ == "__main__":
    t = summarise.table()
    tables = dict(switching=switching(), hubs=hubs(t), airtime=airtime(t), density=airtime(t, DENSITY_NAMES), window=window(t), in_turn=in_turn(t), guard=guard(t), changeover=changeover(t),
                  final=final(t), vary=vary(t), alone=alone(t), update=update(t), density_final=density_final(t), short_ids_final=short_ids_final(t), totals=totals(t))
    for path in (ROOT / "README.md", ROOT / "docs/stage-1.md", ROOT / "docs/stage-2.md", ROOT / "docs/real-networks.md", ROOT / "docs/operators.md", ROOT / "patches/README.md", ROOT / "simulator/README.md"):
        text = path.read_text()
        new = re.sub(r"(<!-- table: (\w+) -->\n)[^<]*(<!-- end -->)", lambda m: m[1] + tables[m[2]] + "\n" + m[3], text)
        path.write_text(new)
        print(path.relative_to(ROOT), "updated" if new != text else "unchanged")
