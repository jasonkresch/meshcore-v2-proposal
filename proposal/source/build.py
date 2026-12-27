#!/usr/bin/env python3
"""Builds ../MeshCore-v2-migration-proposal.pdf from proposal.html, with every number taken from the simulator's results.

    python3 build.py            # needs: pip install playwright, and Chrome or Chromium

In proposal.html, {{...}} is a Python expression that uses the functions below. Run simulator/figures.py first if the results
have changed, because the charts come from docs/figures.
"""
import csv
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


def b(network, kind, field, show=percent):
    return show(ROWS["best", f"{network}/{kind}"][field])


def less(network):
    return percent(1 - ROWS["best", f"{network}/recommended"]["airtime_per_hour_s"] / ROWS["best", f"{network}/today"]["airtime_per_hour_s"])


def delay(network, kind="recommended"):
    return b(network, kind, "group_delay_s", lambda v: f"{v:.1f} s")


def chance():
    found = [r["lose_over_5_points"] for (group, name), r in ROWS.items() if group == "best" and name.endswith("/chance")]
    return f"{percent(min(found))} to {percent(max(found))}"


def cover_table():
    html = ""
    for name, field in (("Reached by a group message", "group_reach"), ("… the worst-served tenth of people", "worst_served"), ("Private: confirmed within 30 s", "confirmed_in_30s"),
                        ("Private: never confirmed", "never_confirmed")):
        html += f"<tr><td>{name}</td>" + "".join(cells(b(f"hubs, {n}", k, field) for k in ("today", "recommended")) for n in ("quiet", "medium", "busy")) + "</tr>"
    return html + "<tr><td>Airtime of all nodes</td>" + "".join(cells(["100%", percent(ROWS["best", f"hubs, {n}/recommended"]["airtime_per_hour_s"] / ROWS["best", f"hubs, {n}/today"]["airtime_per_hour_s"])]) for n in ("quiet", "medium", "busy")) + "</tr>"


def cases_table():
    names = {"hubs, very quiet": "Very quiet (0.1 a minute)", "hubs, homes": "15% live below their own repeater", "hubs, bursts": "People answer in bursts", "75 repeaters": "Half as many repeaters",
             "300 repeaters": "Twice as many repeaters", "SF8, CR8": "Slower setting, as in Europe", "loud": "1 in 4 repeaters 8 dB louder", "even 4": "Evenly spread, 4 neighbours",
             "even 8": "Evenly spread, 8, busy", "even 25": "Evenly spread, 25, busy"}
    html = ""
    for key, name in names.items():
        values = [b(key, k, f) for f in ("group_reach", "worst_served", "never_confirmed") for k in ("today", "recommended")]
        air = ROWS["best", f"{key}/recommended"]["airtime_per_hour_s"] / ROWS["best", f"{key}/today"]["airtime_per_hour_s"]
        html += f"<tr><td>{name}</td>{cells(values + [percent(air), b(key, 'recommended', 'lose_over_5_points')])}</tr>"
    return html


def changeover_table():
    names = {"today": "Nobody", "people only": "Companions only", "25%": "A quarter of all, at random", "25%, hubs first": "A quarter, best-connected first", "50%": "Half", "repeaters only": "All repeaters, no companions",
             "recommended": "<b>Everybody</b>"}
    html = ""
    for key, name in names.items():
        air = ROWS["best", f"hubs, medium/{key}"]["airtime_per_hour_s"] / ROWS["best", "hubs, medium/today"]["airtime_per_hour_s"]
        html += f"<tr><td>{name}</td>{cells([b('hubs, medium', key, f) for f in ('group_reach', 'worst_served', 'confirmed_in_30s', 'never_confirmed')] + [percent(air), '–' if key == 'today' else b('hubs, medium', key, 'lose_over_5_points')])}</tr>"
    return html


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


def maps_one_hop():
    return " to ".join(f"{round(160 * airtime(map_size(n)), -1):.0f}" for n in (SPARSE, DENSE))


def maps_flooded():
    """Each map relayed as often as a group message is in stage 1, at light traffic."""
    group_message = 2 + 3 + 48                                   # 30 characters plus an 8-character name, in version 1
    relays = ROWS["load", "8/2/1"]["airtime_per_group_s"] / airtime(group_message + 3)
    return f"{round(160 * airtime(map_size(SPARSE) + 4) * relays, -2):,.0f}"


def svg(name):
    return (HERE / name).read_text()


def main():
    html = re.sub(r"\{\{(.*?)\}\}", lambda m: eval(m[1]), (HERE / "proposal.html").read_text())
    if (HERE / "fonts.css").exists():                            # optional, not in the repository: @font-face rules for Inter
        html = html.replace("</head>", '<link rel="stylesheet" href="fonts.css"></head>')
    page_file = HERE / "filled.html"
    page_file.write_text(html)
    footer = ('<div style="font-family:Liberation Sans,Arial;font-size:8px;color:#777;width:100%;padding:0 .85in;display:flex;justify-content:space-between">'
              "<span>MeshCore: a path to version 2 · Draft 7 · Independent community proposal</span>"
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
