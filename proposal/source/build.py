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
    return (f"with medium traffic, stage 1 confirmed more private messages and got more requests answered in all {n} networks, and reached more people with group "
            f"messages in {c} of them.")


def worse_text():
    levels = ("quiet", "medium", "busy")
    fine = [ROWS["final", f"{level}/stage 1"]["not_worse"] for level in levels]
    luck = [ROWS["final", f"{level}/chance"]["not_worse"] for level in levels]
    return (f"With stage 1, at least {percent(min(fine))} of people receive as many group messages as today or more, or at most 5 percentage points fewer (somebody who receives 75% of them "
            f"today receives 70% or more). The few others lose no more than chance would explain. When today’s firmware runs a second time on the same networks, {percent(1 - min(luck))} of people "
            f"on the quiet network fall out of that range, because so few messages are sent there that each one counts, and less than 1% on the others.")


def delay_text():
    m, b, today = (ROWS["final", k] for k in ("medium/stage 1", "busy/stage 1", "busy/today"))
    return (f"Repeaters take turns, so group messages take longer: {m['group_delay_s']:.1f} seconds instead of {seconds_of('final', 'medium/today')} on average with medium traffic, and "
            f"{b['group_delay_s']:.0f} instead of {today['group_delay_s']:.1f} on the busy network. That one is overloaded with any firmware. There, stage 1 gets more private messages confirmed in the end, "
            f"but fewer within 30 seconds ({percent(b['confirmed_in_30s'])} instead of {percent(today['confirmed_in_30s'])}), and group messages reach no more people than today. Its channel is in use "
            f"{percent(today['channel_busy'])} of the time. The busiest repeaters in the UK <a href=\"https://meshcore.co.uk/blog/damaged-packets.html\">receive 23 to 24% of the day</a>, "
            f"which is close to our medium level. Beyond that, better routing helps, but only less traffic would solve the problem.")


def native_text():
    n, s, t = (ROWS["final", f"medium/{k}"] for k in ("native", "stage 1", "today"))
    return (f"In the model, native v2 finds better routes than stage 1, and recovers faster. It uses the same rules for floods, and a little less airtime. With medium traffic, it confirms "
            f"{percent(n['confirmed_in_30s'])} of private messages within 30 seconds and {percent(n['confirmed'])} in the end, against {percent(s['confirmed_in_30s'])} and {percent(s['confirmed'])} for stage 1, and "
            f"{percent(t['confirmed_in_30s'])} and {percent(t['confirmed'])} today.")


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
        ("Hop retries", "890", "<b>Florian Sager</b>, unchanged", '<a href="https://github.com/meshcore-dev/MeshCore/pull/2670/files">#2670</a>'),
        ("Neighbour maps, taking turns, leaving out relays, detours", "670", ours, diff("src/helpers/NeighbourMaps.cpp", "diff") + ", " + patch("0001", "patch 0001")),
        ("Home repeaters", "360", ours, diff("src/helpers/Dependents.cpp", "diff") + ", " + patch("0006", "patch 0006")),
        ("Private messages first, channel sensing, retry timers", "240", ours, diff("src/helpers/RoutingPolicy.h", "diff") + ", " + patch("0002", "patch 0002")),
        ("Passing on unknown versions, capability field, carrier marker", "120", ours, patch("0003", "patches 0003") + ", " + patch("0004", "0004") + ", " + patch("0005", "0005")),
        ("Secure private messages", "1,450", ours + ", on MeshCore’s present crypto library", diff("src/helpers/v2/V2Frame.h", "encryption") + ", " + diff("src/helpers/BaseChatMeshV2.cpp", "messages")),
        ("Key renewal", "300", ours, diff("src/helpers/v2/V2Renewal.h", "diff")),
        ("Native version 2, switching over by area", "750", ours, diff("src/Mesh.cpp", "routing") + ", " + diff("src/helpers/v2/V2Area.h", "areas")),
        ("Secure and signed group channels", "220", ours, diff("src/helpers/v2/V2Group.h", "diff")),
    ]
    return "".join(f'<tr><td><b>{a}</b></td><td class="n">about {n}</td><td>{who}</td><td>{link}</td></tr>' for a, n, who, link in rows)


def switching_table():
    with open(HERE.parent.parent / "simulator/results/switching.csv") as f:
        rows = {(r["rule"], int(r["repeaters_heard"]), int(r["v2_arrives_percent"])): r for r in csv.DictReader(f)}
    html = ""
    for heard, arrives in ((15, 100), (40, 100), (80, 100), (40, 90), (40, 70)):
        old, new = rows["proposal draft 2", heard, arrives], rows["proposed", heard, arrives]
        often = float(new["time_on_percent"]) >= 5
        html += f"<tr><td>{heard}</td>" + cells([f"{arrives}%", f"{float(old['time_on_percent']):.0f}%", f"{float(new['time_on_percent']):.0f}%",
                                                 new["median_days_until_on"] if often else "rarely"]) + "</tr>"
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
    html = re.sub(r"\{\{(.*?)\}\}", lambda m: eval(m[1]), (HERE / "proposal.html").read_text())
    if (HERE / "fonts.css").exists():                            # optional, not in the repository: @font-face rules for Inter
        html = html.replace("</head>", '<link rel="stylesheet" href="fonts.css"></head>')
    page_file = HERE / "filled.html"
    page_file.write_text(html)
    footer = ('<div style="font-family:Liberation Sans,Arial;font-size:8px;color:#777;width:100%;padding:0 .85in;display:flex;justify-content:space-between">'
              "<span>MeshCore: smarter routing and version 2 · Draft 8 · Independent community proposal</span>"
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
