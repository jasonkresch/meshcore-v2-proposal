#!/usr/bin/env python3
"""How strictly should repeaters limit floods? Compares many rules by what gets lost, not by how much airtime they save.

    python3 frontier.py run      # all runs that are missing in results/frontier.jsonl; about 3 hours on 2 cores if started from nothing
    python3 frontier.py          # results/frontier.csv, and a table

The rules were chosen in the set 'search'. The sets 'check' and 'large' are other random networks.
Everybody has all four parts of the proposal and the better start for floods, unless the name of a rule says otherwise. So the rules can be compared.

The cost is what one person loses per hour. One group message that reaches nobody counts as 1. Half of its value is in the people nearby, and half in all
others. A private message that is never confirmed counts as k of them, one that takes longer than 30 s as a third of that, and a request without an answer
as a third as well. k is an opinion, so the results are given for 3, 10 and 30.
"""
import csv
import json
import statistics as st
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import experiments as ex

HERE = Path(__file__).parent
STORE = HERE / "results/frontier.jsonl"
ALL = ex.ALL_PARTS | ex.BETTER_START
PART_1 = ex.FOUR_PARTS["1 logic"] | ex.BETTER_START


def larger(size, level, hours=1):
    return ex.large(size, level) | dict(hours=hours)


def denser(size, level, hours=1):
    return ex.large(size, level) | dict(neighbours=5 * size / 125, local_radius=10 * (125 / size) ** .5, hours=hours)


# name: (options, number of random networks)
NETWORKS = {"larger, 125, little": (larger(125, "quiet"), 6), "larger, 250, little": (larger(250, "quiet"), 4), "larger, 500, little": (larger(500, "quiet"), 3),
            "larger, 250, more": (larger(250, "medium"), 4), "larger, 500, more": (larger(500, "medium"), 2), "denser, 250, more": (denser(250, "medium"), 3),
            "denser, 500, little": (denser(500, "quiet"), 2), "denser, 1000, little": (denser(1000, "quiet", .5), 2)}
VERY_LARGE = {"larger, 1000, little": (larger(1000, "quiet", .5), 3), "larger, 1000, more": (larger(1000, "medium", .5), 2), "denser, 1000, more": (denser(1000, "medium", .5), 1)}
BASE = dict(reach_most=100, reach_requests=1, reach_private=8, reach_adverts=.5, steer_full=1)


def hops(use, power, most=3, **more):
    """At this use of the channel, a group message may have crossed 'most' repeaters. That changes with (use / channel use) to a power."""
    return ALL | BASE | dict(steer=1, far_hops=most, steer_to=use, steer_power=power) | more


def distance(use, power, nearest=50, **more):
    """The same with the distance that has so many repeaters in it."""
    return ALL | BASE | dict(steer=2, reach_count=nearest, near_auto=1, steer_to=use, steer_power=power) | more


def product(value, requests=2, private=3, base=ALL, **more):
    """A group message may have crossed (value / channel use) repeaters, requests and private messages so many times as many."""
    return base | dict(steer=1, steer_power=1, steer_full=1, far_hops=3, steer_to=value / 3, reach_most=100, reach_adverts=.25, reach_requests=requests, reach_private=private) | more


STRICT_HOPS = ALL | dict(steer=1, steer_power=1, steer_to=.25, steer_full=1.6, far_hops=3, reach_most=100, reach_requests=1, reach_private=8, reach_adverts=.5)
STRICT_DISTANCE = ALL | dict(steer=2, steer_power=1, steer_to=.25, steer_full=1.6, reach_count=50, reach_most=100, reach_requests=1, reach_private=8, reach_adverts=.5, near_auto=1)
FEW = dict(reach_adverts=.25)
COMMON = {"today": dict(mode=0), "no limit": ALL, "draft 12, hops": STRICT_HOPS, "draft 12, distance": STRICT_DISTANCE}
SEARCH = COMMON | {f"hops {u:.0%} ^{p}": hops(u, p) for p in (1, 3) for u in (.15, .25, .4, .6)} | {f"distance {u:.0%} ^{p}": distance(u, p) for p in (1, 3) for u in (.15, .25, .4, .6)} | {
    "hops 60% ^1, requests x2": hops(.6, 1, reach_requests=2), "hops 60% ^1, requests x4": hops(.6, 1, reach_requests=4), "hops 60% ^1, requests x8": hops(.6, 1, reach_requests=8),
    "hops 80% ^1": hops(.8, 1), "hops 80% ^3": hops(.8, 3), "2 hops 60% ^1": hops(.6, 1, 2), "5 hops 60% ^1": hops(.6, 1, 5), "5 hops 60% ^3": hops(.6, 3, 5), "hops 60% ^1, few adverts": hops(.6, 1, **FEW),
    "distance 60% ^3, requests x2": distance(.6, 3, reach_requests=2), "distance 60% ^3, requests x4": distance(.6, 3, reach_requests=4), "distance 60% ^3, requests x8": distance(.6, 3, reach_requests=8),
    "distance 80% ^3": distance(.8, 3), "distance 60% ^3, 25 nearest": distance(.6, 3, 25), "distance 60% ^3, 100 nearest": distance(.6, 3, 100),
    "distance 60% ^3, not nearby first": distance(.6, 3) | dict(near_auto=0), "distance 60% ^1, requests x8": distance(.6, 1, reach_requests=8),
    "hops 50% ^1, few adverts": hops(.5, 1, **FEW), "hops 70% ^1, few adverts": hops(.7, 1, **FEW), "hops 60% ^1.5, few adverts": hops(.6, 1.5, **FEW), "hops 60% ^2, few adverts": hops(.6, 2, **FEW),
    "4 hops 60% ^1, few adverts": hops(.6, 1, 4, **FEW), "hops 60% ^1, fewest adverts": hops(.6, 1, reach_adverts=.1), "hops 60% ^1, few adverts, requests x2": hops(.6, 1, reach_requests=2, **FEW),
    "hops 60% ^1, few adverts, private x3": hops(.6, 1, reach_private=3, **FEW), "hops 60% ^1, few adverts, requests x2, private x3": hops(.6, 1, reach_requests=2, reach_private=3, **FEW),
    "distance 60% ^3, few adverts, requests x8": distance(.6, 3, reach_requests=8, **FEW)}
CHECK = COMMON | {"proposed": product(1.8), "1:1:3": product(1.8, 1, 3), "1:2:2": product(1.8, 2, 2), "1:3:3": product(1.8, 3, 3), "part 1, proposed": product(1.8, base=PART_1), "part 1, no limit": PART_1,
                  "proposed, on half": product(1.8) | dict(upgraded=.5)}
CURVE = {f"hops {v}": product(v) for v in (.3, .6, .9, 1.2, 2.7, 4)} | {f"distance {u:.0%}": distance(u, 3, reach_requests=8, **FEW) for u in (.25, .4, .6, .9)}
SETS = {"search": (SEARCH, NETWORKS, 1), "check": (CHECK | CURVE, NETWORKS, 101), "large": (CHECK | {"hops 0.9": product(.9), "distance 60%": distance(.6, 3, reach_requests=8, **FEW)}, VERY_LARGE, 101)}


def jobs():
    for name, (rules, networks, first) in SETS.items():
        for rule, options in rules.items():
            for network, (base, seeds) in networks.items():
                for seed in range(first, first + seeds):
                    yield name, rule, network, ex.key(base | options | dict(seed=seed))


def finished():
    return {r["key"]: r for r in map(json.loads, open(STORE))} if STORE.exists() else {}


def run(key):
    r = json.loads(subprocess.run([str(HERE / "meshsim_large")] + key.split(), capture_output=True, text=True, check=True).stdout)
    private = [m for m in r["messages"] if m[1]]
    return dict(key=key, private=[len(private), sum(m[4] >= 0 for m in private), sum(0 <= m[4] <= 30 for m in private)], answered=r["answered"], nearby=r["local"][0] / max(1, r["local"][1]),
                everybody=r["group_reach"], busy=r["channel_busy"], busiest_tenth=r["busiest_tenth"], adverts=r["advert_reach"])


def average(runs):
    number = max(1, sum(r["private"][0] for r in runs))
    row = {f: st.mean(r[f] for r in runs) for f in ("answered", "nearby", "everybody", "busy", "busiest_tenth", "adverts")}
    return row | dict(confirmed=sum(r["private"][1] for r in runs) / number, in_30s=sum(r["private"][2] for r in runs) / number, messages=number)


def cost(row, k, nearby=.5):
    """What a person loses per hour, with the traffic of the simulations: 0.5 group messages, 0.075 private ones and 0.225 requests."""
    group = 1 - nearby * row["nearby"] - (1 - nearby) * row["everybody"]
    private = 1 - row["confirmed"] + (row["confirmed"] - row["in_30s"]) / 3
    return .5 * group + .075 * k * private + .225 * k / 3 * (1 - row["answered"])


def table():
    """{(set, rule): averages over all networks of the set, each with the same weight}, and the same for each network"""
    done, runs = finished(), {}
    for name, rule, network, key in jobs():
        if key in done:
            runs.setdefault((name, rule, network), []).append(done[key])
    each = {k: average(v) for k, v in runs.items()}
    total = {}
    for name, (rules, networks, _) in SETS.items():
        for rule in rules:
            rows = [each[name, rule, n] for n in networks if (name, rule, n) in each]
            if len(rows) == len(networks):
                row = {f: st.mean(r[f] for r in rows) for f in rows[0]}
                total[name, rule] = row | dict(messages=sum(r["messages"] for r in rows)) | {f"cost_{k}": cost(row, k) for k in (3, 10, 30)}
    return total, each


if __name__ == "__main__":
    if "run" in sys.argv:
        done = finished()
        todo = list(dict.fromkeys(key for *_, key in jobs() if key not in done))
        print(len(done), "runs finished before,", len(todo), "to do", flush=True)
        with open(STORE, "a") as f, ThreadPoolExecutor(2) as pool:
            for row in pool.map(run, todo):
                f.write(json.dumps(row) + "\n")
                f.flush()
    total, _ = table()
    with open(HERE / "results/frontier.csv", "w", newline="") as f:
        out = csv.writer(f)
        out.writerow(["set", "rule", *next(iter(total.values()))])
        out.writerows([*k, *(f"{v:.4g}" for v in row.values())] for k, row in total.items())
    for (name, rule), row in sorted(total.items(), key=lambda x: (x[0][0], x[1]["cost_10"])):
        print(f"{name:7}{rule:52}" + " ".join(f"{100 * row[f]:5.1f}" for f in ("confirmed", "in_30s", "answered", "nearby", "everybody", "busy", "busiest_tenth")) + "  " + " ".join(f"{row[f'cost_{k}']:.3f}" for k in (3, 10, 30)))
