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


def main_table():
    columns = [ROWS["load", f"{n}/5/{mode}"] for n in (SPARSE, DENSE) for mode in (0, 1, 2)]
    lines = [("Never delivered", "never_delivered", pct), ("Never confirmed to the sender", "never_confirmed", pct),
             ("Confirmed within 30 s", "confirmed_in_30s", percent), ("Typical wait for a receipt", "receipt_median_s", lambda v: f"{v:.0f} s"),
             ("Slow waits (1 in 20 is longer)", "receipt_95th_s", lambda v: f"{v:.0f} s"), ("People reached by a group message", "group_reach", percent),
             ("Transmit time per hour, all nodes", "airtime_per_hour_s", lambda v: f"{v:,.0f} s")]
    return "".join(f"<tr><td>{title}</td>{cells(show(c[field]) for c in columns)}</tr>" for title, field, show in lines)


def parts_table():
    names = dict(hopmap="Hop retries plus neighbour map", hop="Hop retries only", flow="Congestion fixes as a set",
                 shed="Direct messages first, thin out group relays", cancel="Cancel needless relays", path="Prefer strong copies",
                 map="Better first routes from the map only", timer="Smarter retry timers", cad="Channel sensing only", window="Longer, scaled waits only")

    def values(group, name):
        return [ROWS[group, f"{n}/{name}"]["confirmed_in_30s"] for n in (SPARSE, DENSE)] + [against_today(group, f"{n}/{name}", n) for n in (SPARSE, DENSE)]
    rows = sorted(((title, values("parts", part)) for part, title in names.items()), key=lambda r: -r[1][0] - r[1][1])
    html = f"<tr><td>Today’s firmware</td>{cells(map(percent, values('load', '5/0')))}</tr>"
    html += "".join(f"<tr><td>{title}</td>{cells(map(percent, v))}</tr>" for title, v in rows)
    return html + f"<tr><td><b>All together (Stage 1)</b></td>{cells(map(percent, values('load', '5/1')), bold=True)}</tr>"


def assumptions_table():
    names = [("load", "8/5", "<b>As used above</b>"), ("policy", "8/5", "December 2026 retry rules"), ("assumptions", "fade0", "No slow fading"),
             ("assumptions", "fade6", "Twice the slow fading"), ("assumptions", "sir1", "Collisions easier to survive"),
             ("assumptions", "sir6", "Collisions harder to survive"), ("assumptions", "noise4", "Links more lopsided"),
             ("assumptions", "bursts", "Bursts, when people answer each other"),
             ("assumptions", "loud", "1 in 4 repeaters 8 dB louder"), ("assumptions", "cad50", "Channel sensing half as reliable"),
             ("assumptions", "sf7", "Faster US setting (SF7)"), ("assumptions", "cr8", "Slower UK/EU setting (CR 4/8)"),
             ("assumptions", "nr160", "140 repeaters instead of 80"), ("assumptions", "tmo2", "Today’s timers twice as long")]
    html = ""
    for group, name, title in names:
        columns = [ROWS[group, f"{name}/{mode}"] for mode in (0, 1, 2)]
        html += f"<tr><td>{title}</td>{cells(percent(c['confirmed_in_30s']) for c in columns)}{cells(pct(c['never_confirmed']) for c in columns)}</tr>"
    return html


def hubs(network, kind):
    return ROWS["hubs", f"hubs, {network}/{kind}"]


def cover_table():
    html = ""
    for name, value in (("People reached by a group message", lambda x, t: percent(x["group_reach"])), ("Private messages confirmed within 30 s", lambda x, t: percent(x["confirmed_in_30s"])),
                        ("Private messages never confirmed", lambda x, t: percent(x["never_confirmed"])), ("Airtime of all nodes", lambda x, t: percent(x["airtime_per_hour_s"] / t["airtime_per_hour_s"]))):
        html += f"<tr><td>{name}</td>" + "".join(cells(value(hubs(n, k), hubs(n, "today")) for k in ("today", "revised")) for n in ("quiet", "medium", "busy")) + "</tr>"
    return html


def hubs_table():
    html = ""
    for name, field, form in (("People reached by a group message", "group_reach", percent), ("People who lose more than 5 points", "lose_over_5_points", percent),
                              ("Confirmed within 30 s", "confirmed_in_30s", percent), ("Never confirmed", "never_confirmed", percent), ("Group message takes", "group_delay_s", lambda v: f"{v:.1f} s")):
        html += f"<tr><td>{name}</td>" + "".join(cells("–" if k == "today" and field.startswith("lose") else form(hubs(n, k)[field]) for k in ("today", "prototype", "revised")) for n in ("quiet", "busy")) + "</tr>"
    return html


def homes_table():
    html = ""
    for key, name in (("today", "Today’s firmware"), ("nothing special", "Cancelling without regard for them"), ("relays all", "Full relay if somebody depends on it"),
                      ("quiet copy", "Quiet copy if somebody depends on it"), ("quiet copy from all", "Quiet copy from every repeater")):
        a, b = (ROWS["homes", f"{n}/0.15/{key}"] for n in (SPARSE, DENSE))
        html += f"<tr><td>{name}</td>{cells(percent(x['group_reach_homes']) for x in (a, b))}{cells(pct(x['never_confirmed']) for x in (a, b))}</tr>"
    return html


def prototype_table():
    html = ""
    for name, group, key in (("Today’s firmware", "load", "5/0"), ("Hop retries, cancelling, priorities", "prototype", "as built"), ("+ retry timers", "prototype", "+timers"),
                             ("+ detours", "prototype", "+timers+detours"), ("<b>+ no stale group relays: the prototype</b>", "prototype", "pr2670 waits, alternating"),
                             ("All of Stage 1", "load", "5/1")):
        a, b = (ROWS[group, f"{n}/{key}"] for n in (SPARSE, DENSE))
        html += (f"<tr><td>{name}</td>{cells(pct(x['never_confirmed']) for x in (a, b))}{cells(percent(x['confirmed_in_30s']) for x in (a, b))}"
                 + cells(percent(x["airtime_per_hour_s"] / ROWS["load", f"{n}/5/0"]["airtime_per_hour_s"]) for x, n in ((a, SPARSE), (b, DENSE))) + "</tr>")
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
              "<span>MeshCore: a path to version 2 · Draft 6 · Independent community proposal</span>"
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
