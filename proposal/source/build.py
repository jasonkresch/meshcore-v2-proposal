#!/usr/bin/env python3
"""Builds ../MeshCore-v2-migration-proposal.pdf from proposal.html, with every number taken from the simulator's results.

    python3 build.py            # needs: pip install playwright, and Chrome or Chromium

In proposal.html, {{...}} is a Python expression that uses the functions below. Run simulator/figures.py first if the results
have changed, because the charts come from docs/figures.
"""
import csv
import hashlib
import math
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
OUT = HERE.parent / "MeshCore-v2-migration-proposal.pdf"
sys.path.insert(0, str(HERE.parent.parent / "simulator"))
import summarise  # noqa: E402
from tables import pct, share as percent  # noqa: E402

ROWS = summarise.table()
SPARSE, DENSE = 8, 25


def share(group, name, field):
    return percent(ROWS[group, name][field])


def small(group, name, field):
    """For small shares: one decimal below 10%."""
    return pct(ROWS[group, name][field])


def seconds(group, name, field):
    return f"{round(ROWS[group, name][field], -2):,.0f}"


def against_today(group, name, neighbours):
    return ROWS[group, name]["airtime_per_hour_s"] / ROWS["load", f"{neighbours}/5/0"]["airtime_per_hour_s"]


def saved(neighbours):
    return percent(1 - against_today("load", f"{neighbours}/5/1", neighbours))


def late(repeaters_crossed):
    return percent(summarise.late_receipts(SPARSE)[repeaters_crossed][1])


def cells(values, bold=False):
    return "".join(f'<td class="n">{f"<b>{v}</b>" if bold else v}</td>' for v in values)


def f(level, kind, field, show=percent):
    """A main result: at one level of traffic, with one kind of firmware."""
    return show(ROWS["final", f"{level}/{kind}"][field])


def seconds_of(group, name):
    return f"{ROWS[group, name]['group_delay_s']:.1f}"


TOTALS = summarise.totals()


def runs():
    return f"{TOTALS['runs'] // 100 * 100:,}"


def hours():
    return f"{TOTALS['hours'] // 1000 * 1000:,.0f}"


def millions():
    return f"{TOTALS['messages'] / 1e6:.1f}"


def change(level, field, kind="stage 1"):
    return round(100 * ROWS["final", f"{level}/{kind}"][field]) - round(100 * ROWS["final", f"{level}/today"][field])


REPEATERS = 150


def better_in(level, get):
    """In how many of the networks is stage 1 ahead of today?"""
    today, stage1 = (summarise.by_network("final", f"{level}/{kind}", get) for kind in ("today", "stage 1"))
    return sum(b > a for a, b in zip(today, stage1)), len(today)


def confirmed_share(run):
    messages = [m for m in run["messages"] if m[summarise.CONNECTED]]
    return sum(m[summarise.CONFIRMED] >= 0 for m in messages) / len(messages)


def sure_text():
    (a, n), (b, _), (c, _) = (better_in("medium", get) for get in (confirmed_share, lambda r: r["answered"], lambda r: r["group_reach"]))
    assert a == b == n, "the text says all"
    return (f"With medium traffic, stage 1 had more confirmed private messages and more answered requests than the current firmware in all {n} networks. Group messages reached more people in "
            f"{c} of the {n} networks.")


def worse_text():
    levels = ("quiet", "medium", "busy")
    fine = [ROWS["final", f"{level}/stage 1"]["not_worse"] for level in levels]
    luck = [ROWS["final", f"{level}/chance"]["not_worse"] for level in levels]
    assert min(luck[1:]) > .99
    return (f"An average can hide that delivery becomes worse for some people. Each person was therefore compared with the same person in the same network with the current firmware. "
            f"With stage 1, at least {percent(min(fine))} of people received the same share of group messages as before, a larger share, or a share that was at most 5 percentage points lower. "
            f"For a person who receives 75% of the messages today, this means 70% or more. To measure the influence of chance, the current firmware was simulated a second time with other random events. "
            f"The same condition was then met for {percent(luck[0])} of people on the quiet network and for more than 99% on the other two. The influence of chance is large on the quiet network because "
            f"few messages are sent there.")


def delay_text():
    m, b, today = (ROWS["final", k] for k in ("medium/stage 1", "busy/stage 1", "busy/today"))
    return (f"<ul><li><b>Group messages take longer,</b> because repeaters wait for their turn. The average time until a person receives a group message increases from "
            f"{seconds_of('final', 'medium/today')} to {m['group_delay_s']:.1f} seconds with medium traffic, and from {today['group_delay_s']:.1f} to {b['group_delay_s']:.0f} seconds on the busy network.</li>"
            f"<li><b>On the busy network, fewer private messages are confirmed within 30 seconds:</b> {percent(b['confirmed_in_30s'])} instead of {percent(today['confirmed_in_30s'])}. "
            f"More are confirmed in total: {percent(b['confirmed'])} instead of {percent(today['confirmed'])}.</li>"
            f"<li><b>On the busy network, group messages do not reach more people</b> than with the current firmware.</li></ul>"
            f"<p>The busy network has more traffic than the channel can carry. The channel is in use {percent(today['channel_busy'])} of the time. For comparison, the busiest repeaters in the United Kingdom "
            f"<a href=\"https://meshcore.co.uk/blog/damaged-packets.html\">receive for 23 to 24% of the day</a>, which is close to the medium level. Changes to forwarding reduce the effects of too much traffic, "
            f"but they do not replace a reduction of the traffic.</p>")


def check_claims():
    for (group, name), today in ROWS.items():
        if group == "vary" and name.endswith("/today"):
            new = ROWS[group, name.replace("/today", "/stage 1")]
            for field in ("group_reach", "worst_served", "confirmed_in_30s", "confirmed", "answered", "efficiency"):
                assert new[field] > today[field], (name, field)


def native_text():
    n, s, t = (ROWS["final", f"medium/{k}"] for k in ("native", "stage 1", "today"))
    return (f"Native version 2 uses slightly less airtime than stage 1 and selects better routes. With medium traffic, {percent(n['confirmed_in_30s'])} of private messages were confirmed within 30 seconds "
            f"and {percent(n['confirmed'])} in total. The values for stage 1 are {percent(s['confirmed_in_30s'])} and {percent(s['confirmed'])}, and for the current firmware {percent(t['confirmed_in_30s'])} and {percent(t['confirmed'])}. "
            f"After a repeater fails or a person moves, messages are delivered again sooner. On the busy network, the results are similar to those of stage 1.")


def share_of_time(seconds_an_hour):
    v = 100 * seconds_an_hour / 3600
    return f"{v:.2f}%" if v < .1 else f"{v:.1f}%"


def one_map(links=5):
    return airtime(map_size(links))


def map_share():
    return "about " + share_of_time(2 * one_map())


def map_flooded():
    """Each list relayed as often as an advert is with stage 1."""
    r = ROWS["final", "medium/stage 1"]
    adverts = 60 * .33 * 2                                            # an hour, see traffic() in experiments.py
    relays = r["air_adverts"] * r["airtime_per_hour_s"] / adverts / airtime(2 + 32 + 4 + 64 + 20 + 3)
    return share_of_time(2 * airtime(map_size(5) + 4) * relays)


def sends_today():
    return share_of_time(ROWS["final", "medium/today"]["airtime_per_hour_s"] / (REPEATERS + 60))


def test_lines():
    return "3,400"


FORK, PROPOSAL = "https://github.com/jasonkresch/MeshCore", "https://github.com/jasonkresch/meshcore-v2-proposal"


def diff(path, text):
    """GitHub marks each file on a comparison page by the SHA-256 of its path."""
    return f'<a href="{FORK}/compare/v2-base...v2-prototype#diff-{hashlib.sha256(path.encode()).hexdigest()}">{text}</a>'


def patch(name, text):
    return f'<a href="{PROPOSAL}/blob/main/patches/{next((HERE.parent.parent / "patches").glob(name + "*")).name}">{text}</a>'


def code_table():
    """Lines of code were counted in src/ and examples/, on 27 December 2026."""
    ours = "New"
    rows = [
        ("Hop retries", "890", "Florian Sager, unchanged", '<a href="https://github.com/meshcore-dev/MeshCore/pull/2670/files">#2670</a>'),
        ("Neighbour maps, relay order, leaving out relays, detours", "670", ours, diff("src/helpers/NeighbourMaps.cpp", "diff") + ", " + patch("0001", "patch 0001")),
        ("Home repeaters", "360", ours, diff("src/helpers/Dependents.cpp", "diff") + ", " + patch("0006", "patch 0006")),
        ("Priority, channel sensing, timeouts", "240", ours, diff("src/helpers/RoutingPolicy.h", "diff") + ", " + patch("0002", "patch 0002")),
        ("Forwarding of unknown versions, capability field, carrier marker", "120", ours, patch("0003", "patches 0003") + ", " + patch("0004", "0004") + ", " + patch("0005", "0005")),
        ("Version 2 private messages", "1,450", ours + ". Uses MeshCore’s existing crypto library", diff("src/helpers/v2/V2Frame.h", "encryption") + ", " + diff("src/helpers/BaseChatMeshV2.cpp", "messages")),
        ("Key renewal", "300", ours, diff("src/helpers/v2/V2Renewal.h", "diff")),
        ("Native version 2, areas", "750", ours, diff("src/Mesh.cpp", "routing") + ", " + diff("src/helpers/v2/V2Area.h", "areas")),
        ("Version 2 group channels, signatures", "220", ours, diff("src/helpers/v2/V2Group.h", "diff")),
    ]
    return "".join(f'<tr><td>{a}</td><td class="n">about {n}</td><td>{who}</td><td>{link}</td></tr>' for a, n, who, link in rows)


def switching_table():
    with open(HERE.parent.parent / "simulator/results/switching.csv") as f:
        rows = {(r["rule"], int(r["repeaters_heard"]), int(r["v2_arrives_percent"])): r for r in csv.DictReader(f)}
    html = ""
    for heard, arrives in ((15, 100), (40, 100), (80, 100), (40, 90), (40, 70)):
        old, new = rows["proposal draft 2", heard, arrives], rows["proposed", heard, arrives]
        often = float(new["time_on_percent"]) >= 5
        html += f"<tr><td>{heard}</td>" + cells([f"{arrives}%", f"{float(old['time_on_percent']):.0f}%", f"{float(new['time_on_percent']):.0f}%",
                                                 new["median_days_until_on"] if often else "rarely used"]) + "</tr>"
    return html


def airtime(size):
    """Seconds on air for a packet of so many bytes, at SF8, 62.5 kHz and coding rate 4/5."""
    symbol = 2 ** 8 / 62500
    return (36.25 + 8 + 5 * math.ceil((8 * size - 32 + 44) / 32)) * symbol


def map_size(links):
    return 2 + 8 + 4 * min(links, 24) + 64


def svg(name):
    return (HERE / name).read_text()


def main():
    check_claims()
    html = re.sub(r"\{\{(.*?)\}\}", lambda m: eval(m[1]), (HERE / "proposal.html").read_text())
    if (HERE / "fonts.css").exists():                            # optional, not in the repository: @font-face rules for Inter
        html = html.replace("</head>", '<link rel="stylesheet" href="fonts.css"></head>')
    page_file = HERE / "filled.html"
    page_file.write_text(html)
    footer = ('<div style="font-family:Liberation Sans,Arial;font-size:8px;color:#777;width:100%;padding:0 .85in;display:flex;justify-content:space-between">'
              "<span>MeshCore: routing improvements and version 2 · Draft 9 · Independent community proposal</span>"
              '<span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>')
    from playwright.sync_api import sync_playwright
    chrome = os.environ.get("CHROME") or shutil.which("google-chrome") or shutil.which("chromium")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"])
        page = browser.new_page()
        page.goto(page_file.as_uri())
        page.wait_for_timeout(600)
        page.pdf(path=str(OUT), format="Letter", display_header_footer=True, header_template="<span></span>", footer_template=footer,
                 margin=dict(top=".8in", bottom=".85in", left=".85in", right=".85in"), print_background=True, tagged=True, outline=True)
        browser.close()
    page_file.unlink()
    print("written:", OUT)


if __name__ == "__main__":
    main()
