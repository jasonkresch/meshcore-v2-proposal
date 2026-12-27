#!/usr/bin/env python3
"""Turns results/raw.jsonl.gz into results/summary.csv: one row per experiment, averaged over its random networks."""
import csv
import statistics as st

import experiments as ex

AFTER, CONNECTED, FIRST, DELIVERED, CONFIRMED, ATTEMPTS, FLOODS, AIRTIME, SENT, MOVED, HOPS, TIMEOUT = range(12)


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
    if "group_reach_homes" in results[0]:
        row["group_reach_homes"] = st.mean(r["group_reach_homes"] for r in results)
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
                before = got if name.endswith("/today") else today
                today = before
                change = [a - b for a, b in zip(got, before)]
                rows[group, name].update(group_delay_s=st.mean(r["group_delay"] for r in results), worst_change=min(change),
                                         worst_served=st.mean(sorted(got)[:len(got) // 10]),
                                         lose_over_5_points=sum(c < -.05 for c in change) / len(change))
    return rows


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
