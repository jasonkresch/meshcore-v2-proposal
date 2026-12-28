#!/usr/bin/env python3
"""Turns results/raw.jsonl.gz into results/summary.csv: one row per experiment, averaged over its random networks."""
import csv
import statistics as st

import experiments as ex

GROUP, MAP, ADVERT = 0, 6, 7                  # in airtime_by_kind
AFTER, CONNECTED, FIRST, DELIVERED, CONFIRMED, ATTEMPTS, FLOODS, AIRTIME, SENT, MOVED, HOPS, TIMEOUT = range(12)
PAIR, NATIVE_FLOOD, NATIVE_OK, AMONG_NEW = range(12, 16)       # only while old and new live together. The last: how many of the two, 0 to 2


def runs(done, seeds, options, first=ex.SEEDS_FROM):
    return [done[k] for s in range(seeds) if (k := ex.key(dict(options, seed=first + s))) in done]


def percentile(values, p):
    values = sorted(values)
    return values[min(len(values) - 1, int(p * len(values)))] if values else None


def messages(results, group):
    """Direct messages between people who could reach each other. After a change: those with a route, in the next 15 minutes."""
    ms = [m for r in results for m in r["messages"] if m[CONNECTED]]
    if group in ("fail", "move"):
        ms = [m for m in ms if m[AFTER] and not m[FIRST] and m[SENT] < 7200 + 900 and (group == "fail" or m[MOVED])]
    return ms


def spread(results):
    """How far do floods get? 'Local' is what lies within 10 times the usual range of a link, or as many repeaters as that."""
    sent = [r["local"][1] for r in results]
    local = [r["local"][0] / r["local"][1] for r in results if r["local"][1]]
    reached = [sum(c) for c in zip(*(r["reached"] for r in results))]           # group messages, by tenths of all people
    near, far = [sum(r[f"air_{where}"][0] + r[f"air_{where}"][1] for r in results) for where in ("local", "far")]
    row = dict(local_reach=st.mean(local), local_reach_error=st.stdev(local) / len(local) ** .5 if len(local) > 1 else 0, local_people=sum(sent),
               relays_per_group=st.mean(r["relays_per_group"] for r in results), repeaters_nearby=st.mean(r["nearby"][0] for r in results),
               diameter=st.mean(r["nearby"][2] for r in results), local_delay_s=st.mean(r["local"][2] for r in results),
               reach_nobody=reached[0] / sum(reached), reach_everybody=reached[9] / sum(reached), flood_air_from_far=far / (near + far))
    for i in range(4):
        got, could = (sum(r["got_at"][i][k] for r in results) for k in (1, 2))
        row[f"reach_{results[0]['got_at'][i][0]}_hops"] = got / could if could else None
    for name, some in (("near", [m for r in results for m in r["messages"] if m[CONNECTED] and m[-2] <= 10]), ("far", [m for r in results for m in r["messages"] if m[CONNECTED] and m[-2] > 10])):
        if some:
            row.update({f"{name}_pairs": len(some), f"{name}_confirmed": sum(m[CONFIRMED] >= 0 for m in some) / len(some), f"{name}_in_30s": sum(0 <= m[CONFIRMED] <= 30 for m in some) / len(some)})
    return row


def summary(results, group=""):
    ms, n = messages(results, group), len(results)
    row = dict(networks=n, direct_messages=len(ms))
    if ms:
        confirmed, delivered = [m[CONFIRMED] for m in ms if m[CONFIRMED] >= 0], [m[DELIVERED] for m in ms if m[DELIVERED] >= 0]
        per_run = [sum(m[CONFIRMED] >= 0 for m in sel) / len(sel) for r in results if (sel := messages([r], group))]
        row.update(
            never_delivered=1 - len(delivered) / len(ms), never_confirmed=1 - len(confirmed) / len(ms),
            never_confirmed_error=st.pstdev(per_run) / len(per_run) ** .5,
            confirmed_in_30s=sum(c <= 30 for c in confirmed) / len(ms),
            receipt_median_s=percentile(confirmed, .5), receipt_95th_s=percentile(confirmed, .95),
            attempts=st.mean(m[ATTEMPTS] for m in ms), floods=st.mean(m[FLOODS] for m in ms), airtime_per_direct_s=st.mean(m[AIRTIME] for m in ms))
        row["confirmed"] = 1 - row["never_confirmed"]
        if len(ms[0]) > AMONG_NEW:
            native = [m for m in ms if m[NATIVE_FLOOD]]
            row.update(native_floods=len(native) / len(ms), native_floods_ok=sum(m[NATIVE_OK] for m in native) / max(1, len(native)))
            for n, where in enumerate(("both_among_old", "one_of_each", "both_among_new")):
                if some := [m for m in ms if m[AMONG_NEW] == n]:
                    row.update({f"{where}_confirmed": sum(m[CONFIRMED] >= 0 for m in some) / len(some), f"{where}_in_30s": sum(0 <= m[CONFIRMED] <= 30 for m in some) / len(some)})
    if "ideal" in results[0]:                       # newer runs: with requests and adverts, and the airtime that a planner who knows everything would need
        row.update(efficiency=sum(r["ideal"] for r in results) / sum(r["airtime"] for r in results))
        if results[0].get("requests"):
            row.update(answered=sum(r["answered"] * r["requests"] for r in results) / sum(r["requests"] for r in results),
                       advert_reach=st.mean(r["advert_reach"] for r in results))
            kinds = [sum(r["airtime_by_kind"][i] for r in results) for i in range(len(results[0]["airtime_by_kind"]))]
            requests, whole = sum(r["request_airtime"] for r in results), sum(kinds)
            row.update(air_groups=kinds[GROUP] / whole, air_adverts=kinds[ADVERT] / whole, air_requests=requests / whole, air_maps=kinds[MAP] / whole)
            row["air_private"] = 1 - row["air_groups"] - row["air_adverts"] - row["air_requests"] - row["air_maps"]
    if "group_reach_homes" in results[0]:
        row["group_reach_homes"] = st.mean(r["group_reach_homes"] for r in results)
    if "local" in results[0]:
        row.update(spread(results))
    row.update(group_reach=st.mean(r["group_reach"] for r in results), airtime_per_group_s=st.mean(r["group_airtime"] for r in results),
               airtime_per_hour_s=st.mean(r["airtime"] / r["hours"] for r in results), channel_busy=st.mean(r["channel_busy"] for r in results))
    return row


def table():
    done = ex.load_finished()
    rows = {}
    for group, name, seeds, options in ex.experiments():
        results = runs(done, seeds, options, ex.FIRST_SEED.get(group, ex.SEEDS_FROM))
        if results:
            event = {"vanish": "fail", "move": "move"}.get(name.split("/")[0], group)
            rows[group, name] = summary(results, event)
            rows[group, name]["people"] = [share for r in results for share in r.get("people", [])]          # for the charts; not in the CSV file
            if "people" in results[0]:                  # compare every person with the same person on today's firmware
                got = [share for r in results for share in r["people"]]
                before = got if name.endswith("/today") or group == "start" else today
                today = before
                change = [a - b for a, b in zip(got, before)]
                rows[group, name].update(group_delay_s=st.mean(r["group_delay"] for r in results), worst_change=min(change),
                                         worst_served=st.mean(sorted(got)[:len(got) // 10]),
                                         lose_over_5_points=sum(c < -.05 for c in change) / len(change),
                                         not_worse=1 - sum(c < -.05 for c in change) / len(change))
                new = [x for r in results for x in r.get("among_new", [])]
                for n, where in ((0, "old"), (1, "new")) if 0 < sum(new) < len(new) else ():
                    some = [i for i, x in enumerate(new) if x == n]
                    rows[group, name].update({f"reach_among_{where}": st.mean(got[i] for i in some), f"reach_among_{where}_today": st.mean(before[i] for i in some)})
    return rows


def by_network(group, name, get):
    """One value for each random network, to compare two designs on the same ones."""
    done = ex.load_finished()
    for g, n, seeds, options in ex.experiments():
        if (g, n) == (group, name):
            return [get(r) for r in runs(done, seeds, options, ex.FIRST_SEED.get(g, ex.SEEDS_FROM))]


def totals():
    """How much has been simulated: runs, hours, and messages whose fate was followed."""
    done = ex.load_finished().values()
    return dict(runs=len(done), hours=sum(r["hours"] for r in done), messages=sum(len(r["messages"]) + r.get("groups", 0) + r.get("requests", 0) + r.get("adverts", 0) for r in done))


def late_receipts(neighbours):
    """Today's flood timer on an idle network: {repeaters crossed: (receipts, share that came after the timer)}."""
    done, late = ex.load_finished(), {}
    for group, name, seeds, options in ex.experiments():
        if group == "timer" and options["neighbours"] == neighbours:
            for r in runs(done, seeds, options):
                for m in r["messages"]:
                    if m[CONFIRMED] >= 0 and m[HOPS] >= 0:
                        late.setdefault(m[HOPS], []).append(m[CONFIRMED] > m[TIMEOUT])
    return {h: (len(v), sum(v) / len(v)) for h, v in sorted(late.items())}


if __name__ == "__main__":
    rows = table()
    for row in rows.values():
        row.pop("people")
    fields = ["group", "name"] + list(dict.fromkeys(k for row in rows.values() for k in row))
    with open(ex.HERE / "results/summary.csv", "w", newline="") as f:
        out = csv.DictWriter(f, fields)
        out.writeheader()
        for (group, name), row in rows.items():
            out.writerow(dict(row, group=group, name=name) | {k: f"{v:.4g}" for k, v in row.items() if isinstance(v, float)})
    print(f"{len(rows)} rows written to results/summary.csv")
