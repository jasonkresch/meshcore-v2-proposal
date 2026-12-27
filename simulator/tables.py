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


def main_table(t):
    cells = [t["load", f"{n}/5/{m}"] for n in (8, 25) for m in (0, 1, 2)]
    base = [cells[0]] * 3 + [cells[3]] * 3
    lines = [
        ("Never confirmed to the sender", [pct(c["never_confirmed"]) for c in cells]),
        ("Confirmed within 30 s", [share(c["confirmed_in_30s"]) for c in cells]),
        ("People reached by a group message", [share(c["group_reach"]) for c in cells]),
        ("Airtime of all nodes, against today", [share(c["airtime_per_hour_s"] / b["airtime_per_hour_s"]) for c, b in zip(cells, base)])]
    return grid(["", "Sparse: today", "Stage 1", "Version 2", "Dense: today", "Stage 1", "Version 2"], [[a, *b] for a, b in lines])


PART_NAMES = dict(hopmap="Hop retries with neighbour map", hop="Hop retries only", flowtimer="All congestion changes and timers", flow="All congestion changes",
                  shed="Direct messages first, thin out group floods", cancel="Cancel needless relays", path="Prefer strong copies", map="Better first routes from the map",
                  timer="Retry timers", cad="Channel sensing", window="Longer, scaled waits")


def parts(t):
    def row(name, get):
        a, b = get(8), get(25)
        return [name, share(a["confirmed_in_30s"]), share(b["confirmed_in_30s"]), pct(a["never_confirmed"]), pct(b["never_confirmed"]),
                *(share(x["airtime_per_hour_s"] / t["load", f"{n}/5/0"]["airtime_per_hour_s"]) for x, n in ((a, 8), (b, 25)))]
    rows = sorted((row(name, lambda n, p=p: t["parts", f"{n}/{p}"]) for p, name in PART_NAMES.items()), key=lambda r: -int(r[1][:-1]) - int(r[2][:-1]))
    return grid(["Added alone", "Confirmed in 30 s, sparse", "Dense", "Never confirmed, sparse", "Dense", "Airtime, sparse", "Dense"],
                [row("*Today's firmware*", lambda n: t["load", f"{n}/5/0"]), *rows, row("**All of stage 1**", lambda n: t["load", f"{n}/5/1"])])


def patches(t):
    names = [("Today's firmware", "policy", "0"), ("0001 and 0002", "patches", "0001+0002"), ("0001 and 0002, with `set cad on`", "patches", "0001+0002+cad"),
             ("0001 and 0002 on half of the nodes", "patches", "0001+0002 on half")]
    rows = []
    for label, group, key in names:
        for n, density in ((8, "sparse"), (25, "dense")):
            r, base = t[group, f"{n}/5/{key}"], t["policy", f"{n}/5/0"]
            rows.append([f"{label}, {density}", pct(r["never_confirmed"]), share(r["confirmed_in_30s"]), share(r["group_reach"]),
                         share(r["airtime_per_hour_s"] / base["airtime_per_hour_s"])])
    return grid(["Busy network", "Never confirmed", "Confirmed in 30 s", "Group reach", "Airtime"], rows)


HOME_NAMES = {"today": "Today's firmware", "nothing special": "Cancelling without regard for them", "relays all": "Relays everything if somebody depends on it",
              "quiet copy": "Quiet copy if somebody depends on it", "quiet copy from all": "Quiet copy from every repeater"}


def homes(t):
    rows = []
    for key, name in HOME_NAMES.items():
        a, b = (t["homes", f"{n}/0.15/{key}"] for n in (8, 25))
        rows.append([name, *(share(x["group_reach_homes"]) for x in (a, b)), *(share(x["group_reach"]) for x in (a, b)), *(pct(x["never_confirmed"]) for x in (a, b))])
    return grid(["On a busy network", "Group messages that reach them, sparse", "Dense", "That reach people in general, sparse", "Dense", "Direct messages never confirmed, sparse", "Dense"], rows)


PROTOTYPE_NAMES = [("*Today's firmware*", "load", "5/0"), ("Hop retries, cancelling, priorities", "prototype", "as built"), ("+ retry timers", "prototype", "+timers"),
                   ("+ detours from neighbour maps", "prototype", "+timers+detours"),
                   ("+ dropping stale group relays: **the prototype**", "prototype", "pr2670 waits, alternating"),
                   ("The prototype with `set cad on`", "prototype", "pr2670 waits, alternating+cad"), ("*All of stage 1*", "load", "5/1")]


def prototype(t):
    rows = []
    for name, group, key in PROTOTYPE_NAMES:
        a, b = (t[group, f"{n}/{key}"] for n in (8, 25))
        rows.append([name, share(a["confirmed_in_30s"]), share(b["confirmed_in_30s"]), pct(a["never_confirmed"]), pct(b["never_confirmed"]),
                     *(share(x["airtime_per_hour_s"] / t["load", f"{n}/5/0"]["airtime_per_hour_s"]) for x, n in ((a, 8), (b, 25)))])
    return grid(["Busy network", "Confirmed in 30 s, sparse", "Dense", "Never confirmed, sparse", "Dense", "Airtime, sparse", "Dense"], rows)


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


BEST_NAMES = {"hubs, very quiet": "Hubs, very quiet (0.1 group messages a minute)", "hubs, quiet": "Hubs, quiet (0.5)", "hubs, medium": "**Hubs, medium (2)**", "hubs, busy": "Hubs, busy (5)",
              "hubs, homes": "15% of people below their own repeater", "hubs, bursts": "People answering in bursts", "75 repeaters": "Half as many repeaters", "300 repeaters": "Twice as many repeaters",
              "SF8, CR8": "Slower setting, as in Europe", "loud": "1 in 4 repeaters 8 dB louder", "even 4": "Evenly spread, 4 neighbours", "even 8": "Evenly spread, 8 neighbours, busy",
              "even 25": "Evenly spread, 25 neighbours, busy"}
CHANGEOVER = {"today": "Nobody has updated", "people only": "Companions only", "25%": "A quarter of all, at random", "25%, hubs first": "A quarter, the best-connected repeaters first",
              "50%": "Half", "75%": "Three quarters", "repeaters only": "All repeaters, no companions", "recommended": "**Everybody**"}


def pairs(rows, field, show=share):
    return " → ".join(show(r[field]) for r in rows)


def best(t):
    rows = []
    for key, name in BEST_NAMES.items():
        x = [t["best", f"{key}/{kind}"] for kind in ("today", "recommended")]
        rows.append([name, pairs(x, "group_reach"), pairs(x, "worst_served"), pairs(x, "confirmed_in_30s"), pairs(x, "never_confirmed"), pairs(x, "group_delay_s", lambda v: f"{v:.1f}") + " s",
                     share(x[1]["airtime_per_hour_s"] / x[0]["airtime_per_hour_s"]), share(x[1]["lose_over_5_points"])])
    return grid(["Today → recommended", "Group messages reach", "Worst served", "Private: confirmed in 30 s", "Never confirmed", "Group message takes", "Airtime", "Lose over 5 points"], rows)


def summary_table(t):
    rows = []
    for name, field in (("People reached by a group message", "group_reach"), ("... the worst-served tenth of people", "worst_served"), ("Private messages confirmed in 30 s", "confirmed_in_30s"),
                        ("Private messages never confirmed", "never_confirmed"), ("Airtime of all nodes, against today", "airtime_per_hour_s")):
        row = [name]
        for n in ("quiet", "medium", "busy"):
            for kind in ("today", "recommended", "native"):
                v = t["best", f"hubs, {n}/{kind}"][field]
                row.append(share(v / t["best", f"hubs, {n}/today"][field] if field == "airtime_per_hour_s" else v))
        rows.append(row)
    return grid(["", "Quiet: today", "Stage 1", "Version 2", "Medium: today", "Stage 1", "Version 2", "Busy: today", "Stage 1", "Version 2"], rows)


def changeover(t):
    base = t["best", "hubs, medium/today"]
    rows = []
    for key, name in CHANGEOVER.items():
        r = t["best", f"hubs, medium/{key}"]
        rows.append([name, share(r["group_reach"]), share(r["worst_served"]), share(r["confirmed_in_30s"]), share(r["never_confirmed"]), f"{r['group_delay_s']:.1f} s", share(r["airtime_per_hour_s"] / base["airtime_per_hour_s"]),
                     "" if key == "today" else share(r["lose_over_5_points"])])
    return grid(["Who has updated", "Group messages reach", "Worst served", "Private: confirmed in 30 s", "Never confirmed", "Group message takes", "Airtime", "Lose over 5 points"], rows)


def density_best(t):
    rows = []
    for key, name in (("75 repeaters", "75 repeaters"), ("hubs, medium", "150"), ("300 repeaters", "300")):
        x = [t["best", f"{key}/{kind}"] for kind in ("today", "recommended")]
        rows.append([name, *(share(r[f]) for f in ("group_reach", "never_confirmed") for r in x), *(f"{r['airtime_per_hour_s']:,.0f} s" for r in x)])
    return grid(["Same area, same traffic", "Group messages reach: today", "Stage 1", "Private, never confirmed: today", "Stage 1", "Airtime an hour: today", "Stage 1"], rows)


def native(t):
    rows = []
    for key, name in (("hubs, quiet", "Hubs, quiet"), ("hubs, medium", "Hubs, medium"), ("hubs, busy", "Hubs, busy"), ("even 8", "Evenly spread, 8 neighbours, busy"), ("even 25", "Evenly spread, 25 neighbours, busy"),
                      ("vanish", "Hubs, after 15% of repeaters vanish"), ("move", "Hubs, after people move")):
        x = [t["best", f"{key}/{kind}"] for kind in ("today", "recommended", "native")]
        rows.append([name, *(" → ".join(share(r[f]) for r in x) for f in ("confirmed_in_30s", "never_confirmed", "group_reach")), " → ".join(share(r["airtime_per_hour_s"] / x[0]["airtime_per_hour_s"]) for r in x[1:])])
    return grid(["Today → stage 1 → native version 2", "Private: confirmed in 30 s", "Never confirmed", "Group messages reach", "Airtime against today: stage 1 → version 2"], rows)


def short_ids(t):
    rows = []
    for key, name in (("today", "Today's firmware"), ("recommended", "Stage 1, longer IDs"), ("1-byte IDs", "Stage 1, 1-byte IDs")):
        r = t["best", f"hubs, medium/{key}"]
        rows.append([name, share(r["group_reach"]), share(r["confirmed_in_30s"]), share(r["never_confirmed"]), share(r["airtime_per_hour_s"] / t["best", "hubs, medium/today"]["airtime_per_hour_s"])])
    return grid(["Hubs, medium traffic", "Group messages reach", "Private: confirmed in 30 s", "Never confirmed", "Airtime"], rows)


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
    tables = dict(main=main_table(t), parts=parts(t), patches=patches(t), switching=switching(), homes=homes(t), prototype=prototype(t), hubs=hubs(t), airtime=airtime(t), density=airtime(t, DENSITY_NAMES), window=window(t), in_turn=in_turn(t), guard=guard(t), best=best(t), summary=summary_table(t), changeover=changeover(t), density_best=density_best(t), native=native(t), short_ids=short_ids(t))
    for path in (ROOT / "README.md", ROOT / "docs/stage-1.md", ROOT / "docs/stage-2.md", ROOT / "docs/real-networks.md", ROOT / "docs/operators.md", ROOT / "patches/README.md"):
        text = path.read_text()
        new = re.sub(r"(<!-- table: (\w+) -->\n).*?(\n<!-- end -->)", lambda m: m[1] + tables[m[2]] + m[3], text, flags=re.S)
        path.write_text(new)
        print(path.relative_to(ROOT), "updated" if new != text else "unchanged")
