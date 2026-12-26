#!/usr/bin/env python3
"""Fills the result tables in the Markdown files, between <!-- table: name --> and <!-- end -->."""
import re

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


if __name__ == "__main__":
    t = summarise.table()
    tables = dict(main=main_table(t), parts=parts(t), patches=patches(t))
    for path in (ROOT / "README.md", ROOT / "docs/stage-1.md", ROOT / "patches/README.md"):
        text = path.read_text()
        new = re.sub(r"(<!-- table: (\w+) -->\n).*?(\n<!-- end -->)", lambda m: m[1] + tables[m[2]] + m[3], text, flags=re.S)
        path.write_text(new)
        print(path.relative_to(ROOT), "updated" if new != text else "unchanged")
