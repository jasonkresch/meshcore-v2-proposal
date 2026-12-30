#!/usr/bin/env python3
"""Fills in the result tables of the Markdown files, between <!-- table: name --> and <!-- end -->."""
import re

import frontier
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
              "even 4": "Even, 4 neighbors", "even 8": "Even, 8 neighbors, busy", "even 25": "Even, 25 neighbors, busy"}


def hubs(t):
    rows = []
    for key, name in HUBS_NAMES.items():
        x = [t["hubs", f"{key}/{kind}"] for kind in ("today", "prototype", "revised", "chance")]
        rows.append([name, " / ".join(share(r["group_reach"]) for r in x[:3]), " / ".join(share(r["lose_over_5_points"]) for r in (x[3], *x[1:3])),
                     " / ".join(share(r["confirmed_in_30s"]) for r in x[:3]), " / ".join(share(r["never_confirmed"]) for r in x[:3]),
                     " / ".join(f"{r['group_delay_s']:.1f}" for r in x[:3]) + " s", " / ".join(share(r["airtime_per_hour_s"] / x[0]["airtime_per_hour_s"]) for r in x[1:3])])
    return grid(["Network", "Group messages reach: today / first / revised", "People who lose over 5 points: by chance / first / revised", "Confirmed within 30 s: today / first / revised",
                 "Never confirmed: today / first / revised", "Group message takes: today / first / revised", "Airtime compared with today: first / revised"], rows)


AIRTIME_NAMES = {"hubs 0.1": "Hubs, very quiet (0.1 group messages a minute)", "hubs 0.5": "Hubs, 0.5 a minute", "hubs 2": "Hubs, 2 a minute", "hubs 5": "Hubs, 5 a minute",
                 "even8 0.1": "Even, 8 neighbors, very quiet", "even25 5": "Even, 25 neighbors, 5 a minute"}
DENSITY_NAMES = {"75 repeaters": "75 repeaters", "hubs 2": "150 repeaters", "300 repeaters": "300 repeaters"}


def airtime(t, names=AIRTIME_NAMES):
    rows = []
    for key, name in names.items():
        x = [t["airtime", f"{key}/{kind}"] for kind in ("today", "relay all", "revised")]
        rows.append([name, share(x[0]["channel_busy"]), *(" / ".join(share(r[f]) for r in x) for f in ("group_reach", "confirmed_in_30s", "never_confirmed")),
                     " / ".join(share(r["airtime_per_hour_s"] / x[0]["airtime_per_hour_s"]) for r in x[1:])])
    return grid(["Network", "Channel use today", "Group messages reach: today / relay all / leave out", "Confirmed within 30 s", "Never confirmed", "Airtime compared with today: relay all / leave out"], rows)


WINDOW_NAMES = {"today": "*Current firmware*", "fixed 1": "Random, up to 1 packet length", "fixed 2.5": "Up to 2.5, as today", "fixed 10": "Up to 10", "by neighbours": "Grows with all neighbors (first design)",
                "hubs first": "Grows with the better-connected ones (revised design)", "in turn": "**In turn, the most useful first, and flexible**"}


def window(t):
    rows = []
    for key, name in WINDOW_NAMES.items():
        x, today = [t["window", f"{n}/{key}"] for n in ("hubs 0.5", "hubs 3", "even25 5")], [t["window", f"{n}/today"] for n in ("hubs 0.5", "hubs 3", "even25 5")]
        rows.append([name, *(" / ".join(share(r[f]) for r in x) for f in ("group_reach", "confirmed_in_30s", "never_confirmed")), " / ".join(f"{r['group_delay_s']:.1f}" for r in x) + " s",
                     " / ".join(share(r["airtime_per_hour_s"] / z["airtime_per_hour_s"]) for r, z in zip(x, today))])
    return grid(["Wait before relaying", "Group messages reach: hubs, quiet / hubs, busy / even and dense", "Confirmed within 30 s", "Never confirmed", "Group message takes", "Airtime compared with today"], rows)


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
    return grid(["Who has updated", "People reached by a group message", "Worst-served tenth", "Private messages confirmed within 30 s", "Never confirmed", "Group message takes", "Airtime", "Lose over 5 points"], rows)


def guard(t):
    rows = []
    for key in ("hubs, quiet", "hubs, medium", "hubs, bursts", "even 25"):
        x = [t["guard", f"{key}/{kind}"] for kind in ("today", "chance", "in turn", "home repeater", "everybody")]
        rows.append([HUBS_NAMES[key], *(" / ".join(share(r[f]) for r in (x[0], *x[2:])) for f in ("group_reach", "never_confirmed")), " / ".join(share(r["airtime_per_hour_s"] / x[0]["airtime_per_hour_s"]) for r in x[2:]),
                     " / ".join(share(r["lose_over_5_points"]) for r in x[1:]), " / ".join(f"{100 * r['worst_change']:+.0f}" for r in x[1:])])
    return grid(["Network", "Group messages reach: today / in turn / home repeater for some / for everybody", "Never confirmed", "Airtime compared with today: in turn / some / everybody",
                 "People who lose over 5 points: by chance / in turn / some / everybody", "Worst change, in points"], rows)


def in_turn(t):
    rows = []
    for key, name in (HUBS_NAMES | {"25": "Hubs, medium, a quarter upgraded", "50": "Hubs, medium, half upgraded"}).items():
        part = {"25": " on 0.25", "50": " on 0.5"}.get(key, "")
        base = "hubs, medium" if part else key
        x = [t["hubs", f"{base}/today"], t["hubs", f"{base}/revised{part}"], t["hubs", f"{base}/in turn{part}"]]
        rows.append([name, *(" / ".join(share(r[f]) for r in x) for f in ("group_reach", "confirmed_in_30s", "never_confirmed")), " / ".join(f"{r['group_delay_s']:.1f}" for r in x) + " s",
                     " / ".join(share(r["airtime_per_hour_s"] / x[0]["airtime_per_hour_s"]) for r in x[1:]), " / ".join(share(r["lose_over_5_points"]) for r in x[1:])])
    return grid(["Network", "Group messages reach: today / revised / in turn", "Confirmed within 30 s", "Never confirmed", "Group message takes", "Airtime compared with today: revised / in turn", "People who lose over 5 points: revised / in turn"], rows)


MAIN = [("People reached by a group message", "group_reach"), ("Worst-served tenth of people", "worst_served"), ("Private messages confirmed within 30 s", "confirmed_in_30s"),
        ("Private messages confirmed at any time", "confirmed"), ("Requests to repeaters answered", "answered"), ("Airtime efficiency (100% = ideal)", "efficiency")]


def final(t):
    kinds = ("today", "stage 1", "v2")
    rows = [[name, *(share(t["final", f"{level}/{kind}"][field]) for level in ("quiet", "medium", "busy") for kind in kinds)] for name, field in MAIN]
    return grid(["Higher is better", *(f"{h}{k}" for h in ("Quiet: ", "Medium: ", "Busy: ") for k in ("current firmware", "parts 1 and 2", "all four parts"))], rows)


COLUMNS = [("People reached by a group message", "group_reach"), ("Worst-served tenth", "worst_served"), ("Private messages confirmed within 30 s", "confirmed_in_30s"),
           ("Private messages confirmed", "confirmed"), ("Requests answered", "answered"), ("Airtime efficiency", "efficiency")]


def vary(t):
    rows = []
    for level in ("quiet", "medium", "busy"):
        x = [t["final", f"{level}/{kind}"] for kind in ("today", "stage 1")]
        rows.append([f"**Hubs, {level} traffic**", *(pairs(x, f) for _, f in COLUMNS), share(x[1]["not_worse"])])
    for name in summarise.ex.VARIED:
        if name != "hubs":
            x = [t["vary", f"{name}/{kind}"] for kind in ("today", "stage 1")]
            rows.append([name[0].upper() + name[1:], *(pairs(x, f) for _, f in COLUMNS), share(x[1]["not_worse"])])
    return grid(["Current firmware → parts 1 and 2", *(c for c, _ in COLUMNS), "Nobody worse off"], rows)


ALONE_NAMES = {"retries": "Hop retries ([#2670](https://github.com/meshcore-dev/MeshCore/pull/2670))", "retries, detours": "Hop retries and detours", "timers": "New timeouts",
               "turns": "Relay order, leaving out relays, home repeaters (patches 0001, 0006)", "turns, first": "The same, with private messages first and listening before transmitting (0001, 0002, 0006)",
               "turns, first, half": "The same, on half of the nodes", "turns, first, retries": "Everything except the new timeouts"}


def alone(t):
    def row(name, r):
        return [name, *(share(r[f]) for _, f in COLUMNS), "" if name.startswith("*Nothing") else share(r["not_worse"])]
    return grid(["Added to the current firmware", *(c for c, _ in COLUMNS), "Nobody worse off"],
                [row("*Nothing*", t["update", "0%/today"]), *(row(n, t["alone", k]) for k, n in ALONE_NAMES.items()), row("**All of parts 1 and 2**", t["update", "100%"])])


UPDATE_NAMES = {"0%/today": "Nobody", "people only": "Companions only", "25%": "A quarter of all, at random", "25%, hubs first": "A quarter, the best-connected repeaters first",
                "50%": "Half", "75%": "Three quarters", "repeaters only": "All repeaters, no companions", "100%": "**Everybody**"}


def update(t):
    return grid(["Who has updated", *(c for c, _ in COLUMNS), "Nobody worse off"],
                [[n, *(share(t["update", k][f]) for _, f in COLUMNS), "" if k == "0%/today" else share(t["update", k]["not_worse"])] for k, n in UPDATE_NAMES.items()])


def density_final(t):
    rows = []
    for key, name in (("half as many repeaters", "75 repeaters"), ("hubs", "150"), ("twice as many repeaters", "300")):
        rows.append([name, *(pairs([t["vary", f"{key}/{kind}"] for kind in ("today", "stage 1")], f) for _, f in COLUMNS)])
    return grid(["Current firmware → parts 1 and 2", *(c for c, _ in COLUMNS)], rows)


def short_ids_final(t):
    rows = [("Current firmware", "hubs/today"), ("Parts 1 and 2, 1-byte IDs", "hubs/stage 1"), ("Parts 1 and 2, 2-byte IDs", "2-byte IDs/stage 1")]
    return grid(["Hubs, medium traffic", *(c for c, _ in COLUMNS)], [[name, *(share(t["vary", key][f]) for _, f in COLUMNS)] for name, key in rows])


def totals(t):
    n = summarise.totals()
    return grid(["Simulated so far", ""], [["Runs", f"{n['runs']:,}"], ["Hours of network time", f"{n['hours']:,.0f}"], ["Messages followed from sender to recipients", f"{n['messages'] / 1e6:.1f} million"]])


SHAPE_NAMES = {"hubs": "Networks with hubs", "dense": "Dense networks", "sparse": "Sparse networks"}
PART_NAMES = {"1 logic": "Part 1", "2 maps": "Parts 1 and 2", "3 messages": "Parts 1 to 3", "4 packets": "All four parts"}




def four_parts(t, share_updated="1"):
    """The table in the README, with the names that the proposal uses."""
    rows = []
    for shape, name in SHAPE_NAMES.items():
        for part, part_name in {"today": "current firmware", **PART_NAMES}.items():
            r = t["mixed", f"{shape}/today" if part == "today" else f"{shape}/{share_updated}/{part}"]
            rows.append([f"**{name},** {part_name}" if part == "today" else part_name, *(share(r[f]) for _, f in COLUMNS)])
    return grid(["Firmware", *(c for c, _ in COLUMNS)], rows)


def native_floods(t):
    rows = []
    for shape, name in SHAPE_NAMES.items():
        for x in ("0.25", "0.5", "0.75", "0.9", "1"):
            a, b = t["mixed", f"{shape}/{x}/3 messages"], t["mixed", f"{shape}/{x}/4 packets"]
            rows.append([f"{name}, {float(x):.0%} of repeaters updated", *(pairs((a, b), f) for f in ("confirmed_in_30s", "confirmed", "answered")), share(b["native_floods"]), share(b["native_floods_ok"])])
    return grid(["Wrapped → native", "Confirmed within 30 s", "Confirmed", "Requests answered", "Messages with a native flood", "Of these floods, confirmed"], rows)


def border(t):
    rows = []
    for shape in ("hubs", "sparse"):
        a, b = t["where", f"{shape}/0.5/one side/3 messages"], t["where", f"{shape}/0.5/one side/4 packets"]
        for key, name in (("both_among_new", "both in the updated area"), ("one_of_each", "one in each area"), ("both_among_old", "both in the area with older repeaters")):
            rows.append([f"{SHAPE_NAMES[shape]}, {name}", *(pairs((a, b), f"{key}_{f}") for f in ("in_30s", "confirmed"))])
    return grid(["Where the two people are. Wrapped → native", "Confirmed within 30 s", "Confirmed"], rows)


def draft10(t):
    rows = []
    for shape, name in SHAPE_NAMES.items():
        x = [t["mixed", f"{shape}/today"], *(t["mixed", f"{shape}/{k}"] for u in ("0.25", "0.5", "0.75") for k in (f"{u}/draft 10", f"{u}/2 maps"))]
        for title, f in (("private messages confirmed within 30 s", "confirmed_in_30s"), ("group messages reach", "group_reach"), ("channel in use", "channel_busy")):
            rows.append([f"{name}: {title}", share(x[0][f]), *(pairs(x[i:i + 2], f) for i in (1, 3, 5))])
    return grid(["Draft 10 → now", "Nobody updated", "25% of repeaters updated", "50%", "75%"], rows)


WHERE_NAMES = {"anywhere": "at random", "hubs first": "the best-connected first", "hubs last": "the best-connected last", "one side": "all on one side of the area", "two quarters": "in two opposite quarters"}


def where(t):
    rows = []
    for shape in ("hubs", "sparse"):
        rows.append([f"**{SHAPE_NAMES[shape]},** nobody", *(share(t["where", f"{shape}/today"][f]) for _, f in COLUMNS), "", ""])
        for x in ("0.25", "0.5"):
            for key, name in WHERE_NAMES.items():
                r = t.get(("where", f"{shape}/{x}/{key}/4 packets"))
                if r:
                    change = [f"{100 * (r[f'reach_among_{k}'] - r[f'reach_among_{k}_today']):+.0f}" for k in ("new", "old")]
                    rows.append([f"{float(x):.0%}, {name}", *(share(r[f]) for _, f in COLUMNS), *change])
    return grid(["Repeaters updated", *(c for c, _ in COLUMNS), "Group messages, change in points for people near updated repeaters", "... near repeaters with older firmware"], rows)


FLOOD_COLUMNS = [("Group messages reach people nearby", "local_reach"), ("... everybody", "group_reach"), ("Private messages nearby: confirmed within 30 s", "near_in_30s"), ("... confirmed", "near_confirmed"),
                 ("Private messages far away: confirmed", "far_confirmed"), ("Requests answered", "answered"), ("Channel in use", "channel_busy")]
LARGE_NAMES = {"today": "Current firmware", "4 packets": "All four parts", "companions": "Current repeaters, flood resend in companions", "1 + first hop": "Part 1, flood resend", "all + first hop": "All four parts, flood resend",
               "today, regions": "Current firmware, regions", "companions, regions": "Current repeaters, flood resend in companions, regions", "all + first hop, regions": "All four parts, flood resend, regions",
               "all + first hop, at most 8 hops": "All four parts, flood resend, at most 8 hops", "all + first hop, at most 5 hops": "... at most 5 hops",
               "1 + first hop, automatic": "**Part 1, flood resend, flood limit**",
               "all + first hop, automatic": "**All four parts, flood resend, flood limit**", "all + first hop, automatic, half": "... the same, on half of the radios", "all + first hop, by position": "All four parts, flood resend, best limit by distance"}


def growth(t, group):
    rows = []
    for level, name in (("quiet", "Little traffic"), ("medium", "Four times as much")):
        for size in (125, 250, 500, 1000):
            row = [t[group, f"{size}/{level}/{k}"] for k in ("today", "1 + first hop, automatic", "all + first hop, automatic")]
            rows.append([f"**{name},** {size}" if size == 125 else str(size), *(pairs(row, f) for _, f in FLOOD_COLUMNS)])
    return grid(["Repeaters. Current firmware → part 1 → all four parts", *(c for c, _ in FLOOD_COLUMNS)], rows)


def denser(t):
    names = {"today": "Current firmware", "all + first hop": "All four parts, flood resend, no limit", "1 + first hop, automatic": "**Part 1, flood resend, flood limit**",
             "all + first hop, automatic": "**All four parts, flood resend, flood limit**", "all + first hop, by position": "All four parts, flood resend, best limit by distance"}
    return grid(["1,000 repeaters where 125 were before", *(c for c, _ in FLOOD_COLUMNS)],
                [[f"{name}, {what}" if key == "today" else name, *(share(t["denser", f"1000/{level}/{key}"][f]) for _, f in FLOOD_COLUMNS)] for level, what in (("quiet", "little traffic"), ("medium", "four times as much")) for key, name in names.items()])


def large(t, level):
    air = t["large", f"1000/{level}/today"]["airtime_per_hour_s"]
    rows = [[name, *(share(r[f]) for _, f in FLOOD_COLUMNS), share(r["airtime_per_hour_s"] / air)] for key, name in LARGE_NAMES.items() if (r := t.get(("large", f"1000/{level}/{key}")))]
    return grid(["1,000 repeaters", *(c for c, _ in FLOOD_COLUMNS), "Airtime compared with the current firmware"], rows)


def by_hops(t):
    rows = []
    for name, key in (("Little traffic", "quiet"), ("Four times as much", "medium")):
        for size in (500, 1000):
            r = t["large", f"{size}/{key}/today"]
            rows.append([f"{name}, {size} repeaters", *(share(r[f"reach_{h}_hops"]) for h in (2, 5, 10, 20)), share(r["reach_nobody"]), share(r["reach_everybody"]), f"{r['relays_per_group']:.0f}", share(r["flood_air_from_far"])])
    return grid(["Current firmware", "Reach at most 2 hops away", "3 to 5", "6 to 10", "11 to 20", "Messages that hardly anybody gets", "... that nearly everybody gets", "Repeaters that relay a message", "Flood airtime spent on messages from far away"], rows)


def start(t):
    rows = []
    for shape, name in SHAPE_NAMES.items():
        rows.append([f"**{name},** current firmware", *(share(t["mixed", f"{shape}/today"][f]) for _, f in COLUMNS)])
        rows.append(["Current repeaters, flood resend in companions", *(share(t["start", f"{shape}/companions"][f]) for _, f in COLUMNS)])
        rows += [[f"{part_name}: without → with flood resend", *(pairs((t["mixed", f"{shape}/1/{part}"], t["start", f"{shape}/{part}"]), f) for _, f in COLUMNS)] for part, part_name in PART_NAMES.items()]
    return grid(["Higher is better", *(c for c, _ in COLUMNS)], rows)


def lists(t):
    rows = []
    for key, name in (("dense, 25", "25 neighbors on average"), ("dense, 40", "40 neighbors"), ("hubs, 10", "With hubs, 10 neighbors")):
        air = t["lists", f"{key}/today"]["airtime_per_hour_s"]
        for kind, kind_name in (("today", "current firmware"), ("no limit", "no limit (earlier results)"), ("24 strongest", "the 24 strongest (the firmware)"), ("48 in two packets", "up to 48, in two packets"), ("24 in the new order", "24, the most dependent first, and the total")):
            r = t["lists", f"{key}/{kind}"]
            rows.append([f"**{name},** {kind_name}" if kind == "today" else kind_name, *(share(r[f]) for _, f in COLUMNS), share(r["airtime_per_hour_s"] / air)])
    return grid(["Parts 1 and 2. What a list holds", *(c for c, _ in COLUMNS), "Airtime compared with the current firmware"], rows)


SHAPES_1000 = {"3 neighbours": "Hubs, 3 neighbors on average", "10 neighbours": "Hubs, 10", "even, 5": "Evenly spread, 5", "even, 10": "Evenly spread, 10"}


def shapes(t):
    rows = [[name, *(" → ".join(share(t["shapes", f"{key}/{k}"][f]) for k in ("today", "all + first hop", "all + first hop, automatic")) for _, f in FLOOD_COLUMNS)] for key, name in SHAPES_1000.items()]
    return grid(["1,000 repeaters. Current firmware → flood resend → and flood limit", *(c for c, _ in FLOOD_COLUMNS)], rows)


RULES = {"today": "Current firmware", "no limit": "No limit", "proposed": "**The proposed limit**", "1:1:3": "... requests like group messages", "1:2:2": "... private messages like requests", "1:3:3": "... requests like private messages",
         "draft 12, hops": "Draft 12, by hops", "draft 12, distance": "Draft 12, by distance", "distance 60%": "The best limit by distance", "part 1, no limit": "Part 1 only, no limit", "part 1, proposed": "**Part 1 only, the proposed limit**",
         "proposed, on half": "The proposed limit, half of all radios updated"}


def losses(total, group):
    fields = [("Private messages confirmed", "confirmed"), ("... within 30 s", "in_30s"), ("Requests answered", "answered"), ("Group messages reach people nearby", "nearby"), ("... everybody", "everybody"), ("Channel in use", "busy"), ("... at the busiest tenth", "busiest_tenth")]
    rows = [[name, *(share(total[group, rule][f]) for _, f in fields), *(f"{total[group, rule][f'cost_{k}']:.2f}" for k in (3, 10, 30))] for rule, name in RULES.items() if (group, rule) in total]
    return grid(["Limit", *(c for c, _ in fields), "Losses if a private message counts 3", "10", "30"], rows)


if __name__ == "__main__":
    total, _ = frontier.table()
    t = summarise.table()
    tables = dict(frontier=losses(total, "check"), frontier_large=losses(total, "large"), growth=growth(t, "large"), growth_denser=growth(t, "denser"), denser=denser(t), large_quiet=large(t, "quiet"), large_medium=large(t, "medium"), by_hops=by_hops(t), start=start(t), lists=lists(t), shapes=shapes(t),
                  four_parts=four_parts(t), half=four_parts(t, "0.5"), native_floods=native_floods(t), border=border(t), where=where(t), draft10=draft10(t), hubs=hubs(t), airtime=airtime(t), density=airtime(t, DENSITY_NAMES), window=window(t), in_turn=in_turn(t), guard=guard(t), changeover=changeover(t),
                  final=final(t), vary=vary(t), alone=alone(t), update=update(t), density_final=density_final(t), short_ids_final=short_ids_final(t), totals=totals(t))
    for path in (ROOT / "README.md", ROOT / "docs/stage-1.md", ROOT / "docs/stage-2.md", ROOT / "docs/real-networks.md", ROOT / "docs/large-networks.md", ROOT / "docs/operators.md", ROOT / "patches/README.md", ROOT / "simulator/README.md"):
        text = path.read_text()
        new = re.sub(r"(<!-- table: (\w+) -->\n)[^<]*(<!-- end -->)", lambda m: m[1] + tables[m[2]] + "\n" + m[3], text)
        path.write_text(new)
        print(path.relative_to(ROOT), "updated" if new != text else "unchanged")
