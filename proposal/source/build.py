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


def mx(shape, what, field, show=percent):
    """From the simulations of the four parts: mx('hubs', '0.5/4 packets', 'confirmed') or mx('hubs', 'today', ...)."""
    return show(ROWS["mixed", f"{shape}/{what}"][field])


def steps(shape, field, share="1"):
    return [mx(shape, "today", field)] + [mx(shape, f"{share}/{part}", field) for part in ("1 logic", "2 maps", "3 messages", "4 packets")]


def benefit_rows():
    rows = ""
    for name, field in (("Private messages confirmed", "confirmed"), ("... within 30 seconds", "confirmed_in_30s"), ("Requests answered", "answered")):
        today, *parts = steps("hubs", field)
        rows += f"<tr><td><b>{name},</b> today {today}</td>" + "".join(f"<td>{v}</td>" for v in parts) + "</tr>"
    return rows


def lines2():
    return "1,400"


def lines3():
    return "2,000"


def lines4():
    return "700"


def packets():
    """How many packets every old release was given, see tests/."""
    frames = [bytes.fromhex(line.split("|")[1]) for line in (HERE.parent.parent / "tests/every_packet.txt").open() if line[0] != "#"]
    return str(sum(1 + (f[0] & 3 == 1 and len(f) + 4 <= 255) for f in frames) + 30)     # floods are also sent with region codes, and 30 packets have the longest payloads and paths


def size_rows():
    """Along a route with three repeaters in between, on the first link."""
    rows = [(f"Message with {n} characters", 2 + 3 + 4 + (5 + n + 15) // 16 * 16, 2 + 3 + 2 + 21 + n, 2 + 6 + 1 + 21 + n) for n in (10, 30, 100)]
    rows.append(("Receipt", 2 + 3 + 6, 2 + 3 + 2 + 8, 2 + 6 + 1 + 8))
    return "".join(f"<tr><td>{name}</td>" + "".join(f'<td class="n">{1000 * airtime(size):.0f} ms</td>' for size in sizes) + "</tr>" for name, *sizes in rows)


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
    return (f"With medium traffic, parts 1 and 2 led to more confirmed private messages and more answered requests than the current firmware in all {n} networks. Group messages reached more people in "
            f"{c} of the {n} networks.")


def worse_text():
    levels = ("quiet", "medium", "busy")
    fine = [ROWS["final", f"{level}/stage 1"]["not_worse"] for level in levels]
    luck = [ROWS["final", f"{level}/chance"]["not_worse"] for level in levels]
    assert min(luck[1:]) > .99
    return (f"An average can hide that delivery becomes worse for some people. Each person was therefore compared with the same person in the same network with the current firmware. "
            f"With parts 1 and 2, at least {percent(min(fine))} of people received the same share of group messages as before, a larger share, or a share that was at most 5 percentage points lower. "
            f"For a person who receives 75% of the messages today, this means 70% or more. To measure the influence of chance, the current firmware was simulated a second time with other random events. "
            f"The same condition was then met for {percent(luck[0])} of people on the quiet network and for more than 99% on the other two. The influence of chance is large on the quiet network because "
            f"few messages are sent there.")


def delay_items():
    m, b, today = (ROWS["final", k] for k in ("medium/stage 1", "busy/stage 1", "busy/today"))
    return (f"<li>Group messages take longer to arrive, because repeaters wait for their turn: {m['group_delay_s']:.0f} seconds on average instead of {seconds_of('final', 'medium/today')} with medium traffic, "
            f"and {b['group_delay_s']:.0f} instead of {today['group_delay_s']:.1f} on a busy network.</li>"
            f"<li>Fewer private messages are confirmed within 30 seconds in dense networks while only a part of the repeaters has been updated, and on networks with more traffic than the channel can carry. More are confirmed in total.</li>")


def delay_text():
    b, today = (ROWS["final", k] for k in ("busy/stage 1", "busy/today"))
    return (f"<p>On the busy network, group messages do not reach more people than with the current firmware, and fewer private messages are confirmed within 30 seconds: {percent(b['confirmed_in_30s'])} instead of "
            f"{percent(today['confirmed_in_30s'])}. More are confirmed in total: {percent(b['confirmed'])} instead of {percent(today['confirmed'])}. This network has more traffic than the channel can carry. "
            f"The channel is in use {percent(today['channel_busy'])} of the time. For comparison, the busiest repeaters in the United Kingdom "
            f"<a href=\"https://meshcore.co.uk/blog/damaged-packets.html\">receive for 23 to 24% of the day</a>, which is close to the medium level ({percent(ROWS['final', 'medium/today']['channel_busy'])}). "
            f"Changes to forwarding reduce the effects of too much traffic, but they do not replace a reduction of the traffic.</p>")


def check_claims():
    for (group, name), today in ROWS.items():
        if group == "vary" and name.endswith("/today"):
            new = ROWS[group, name.replace("/today", "/stage 1")]
            for field in ("group_reach", "worst_served", "confirmed_in_30s", "confirmed", "answered", "efficiency"):
                assert new[field] > today[field], (name, field)


SHAPES = {"hubs": "networks with hubs", "dense": "dense networks", "sparse": "sparse networks"}


def on_each(before, after, field):
    """from 51% to 59% on networks with hubs, from ... on dense networks, and from ... on sparse networks"""
    changed = [f"from {mx(k, before, field)} to {mx(k, after, field)} on {name}" for k, name in SHAPES.items() if mx(k, before, field) != mx(k, after, field)]
    same = [f"stayed at {mx(k, before, field)} on {name}" for k, name in SHAPES.items() if mx(k, before, field) == mx(k, after, field)]
    if not same:
        return f"{changed[0]}, {changed[1]}, and {changed[2]}"
    return f"{' and '.join(changed)}, and {same[0]}"


def points(before, after, field):
    return [round(100 * ROWS["mixed", f"{k}/{after}"][field]) - round(100 * ROWS["mixed", f"{k}/{before}"][field]) for k in SHAPES]


def part1_text():
    a, d = points("today", "1/1 logic", "answered"), [ROWS["mixed", f"{k}/1/1 logic"]["group_delay_s"] - ROWS["mixed", f"{k}/today"]["group_delay_s"] for k in SHAPES]
    for field in ("group_reach", "worst_served", "confirmed_in_30s", "confirmed", "answered"):
        assert min(points("today", "1/1 logic", field)) >= 0, field
    return (f"In the simulation, part 1 alone increased the share of confirmed private messages {on_each('today', '1/1 logic', 'confirmed')}. The share of answered requests increased by {min(a)} to {max(a)} percentage points. "
            f"No other share in figure 1 became smaller. Group messages took {min(d):.1f} to {max(d):.0f} seconds longer, because repeaters listen before they transmit and send private messages first.")


def part2_text():
    g = points("today", "1/2 maps", "group_reach")
    return (f"With parts 1 and 2 together, the share of confirmed private messages increased {on_each('today', '1/2 maps', 'confirmed')}. The share of answered requests increased {on_each('today', '1/2 maps', 'answered')}. "
            f"Group messages reached {min(g)} to {max(g)} percentage points more people, with less airtime. The share of messages confirmed within 30 seconds changed little ({on_each('today', '1/2 maps', 'confirmed_in_30s')}), "
            f"because repeaters wait for their turn and companions wait longer before they send again.")


def part3_text():
    pairs = [(ROWS["mixed", f"{k}/{x}/2 maps"], ROWS["mixed", f"{k}/{x}/3 messages"]) for k in SHAPES for x in ("0.25", "0.5", "0.75", "0.9", "1")]
    quick, ever = (100 * sum(b[f] - a[f] for a, b in pairs) / len(pairs) for f in ("confirmed_in_30s", "confirmed"))
    assert -2.5 < quick < -1.5 and abs(ever) < .7, (quick, ever)
    return ("Delivery changes little. Receipts and returned routes are 4 to 11 bytes longer than in version 1. On average over all simulated networks, the share of messages confirmed within 30 seconds was about 2 percentage points "
            "lower than with parts 1 and 2 alone. The share confirmed at any time was the same.")


def part4_text():
    c = {k: ROWS["change", k] for k in ("vanish/stage 1", "vanish/v2", "move/stage 1", "move/v2")}
    half, quarter = (points(f"{x}/3 messages", f"{x}/4 packets", "confirmed_in_30s") for x in ("0.5", "0.25"))
    ever = [ROWS["final", f"{level}/{k}"]["confirmed"] for level in ("quiet", "medium") for k in ("stage 1", "v2")]
    return (f"After a full update, compared with carried messages only, the share of private messages confirmed within 30 seconds increased {on_each('1/3 messages', '1/4 packets', 'confirmed_in_30s')}. "
            f"The share confirmed at any time increased {on_each('1/3 messages', '1/4 packets', 'confirmed')}. Native packets help where a route has several hops with links of different quality. "
            f"In dense networks, most messages need only two repeaters, and there is little to choose.</p>"
            f"<p>With half of the repeaters updated, the increase within 30 seconds is {min(half)} to {max(half)} percentage points. With a quarter, there is no clear difference ({min(quarter)} to {max(quarter)} points). "
            f"The benefit applies to people who write to each other repeatedly. The first message to a person is always carried. In figure 5, where most messages are first ones, part 4 increased the share confirmed at any time "
            f"(for example from {percent(ever[2])} to {percent(ever[3])} with medium traffic), but not the share confirmed within 30 seconds.</p>"
            f"<p>After 15% of the repeaters had failed, {percent(c['vanish/v2']['confirmed'])} of the messages in the next 15 minutes were confirmed with part 4, and {percent(c['vanish/stage 1']['confirmed'])} with parts 1 and 2. "
            f"After people had moved to another place, the values were {percent(c['move/v2']['confirmed'])} and {percent(c['move/stage 1']['confirmed'])}.")


def mixed_text():
    dense = [ROWS["mixed", f"dense/{x}/4 packets"]["confirmed_in_30s"] for x in ("0.25", "0.5", "0.75", "0.9")]
    for k in SHAPES:
        for field in ("confirmed", "answered", "group_reach"):
            assert all(ROWS["mixed", f"{k}/{x}/4 packets"][field] > ROWS["mixed", f"{k}/today"][field] for x in ("0.25", "0.5", "0.75", "0.9", "1")), (k, field)
    return (f"<ul><li><b>No minimum number of updated repeaters is needed.</b> With a quarter of them updated, more private messages were confirmed, more requests were answered, and group messages reached more people than today, "
            f"on all three kinds of networks. Confirmations and answered requests increase further with every step.</li>"
            f"<li><b>Quick confirmations depend on the network.</b> With hubs and in sparse networks, the share confirmed within 30 seconds is about the same as today until half of the repeaters have been updated, and higher after that. "
            f"In dense networks, it is lower than today during the change: {percent(min(dense))} to {percent(max(dense))} instead of {mx('dense', 'today', 'confirmed_in_30s')}. "
            f"After a full update it is {mx('dense', '1/4 packets', 'confirmed_in_30s')}.</li>"
            f"<li><b>Native packets (part 4) are useful from about half of the repeaters.</b> Below that, the radios learn quickly to use carried messages, and nothing is lost.</li></ul>")


def border_text():
    rows = ""
    for shape, name in (("hubs", "With hubs"), ("sparse", "Sparse")):
        a, b = (ROWS["where", f"{shape}/0.5/one side/{p}"] for p in ("3 messages", "4 packets"))
        for key, who in (("both_among_new", "both on the updated side"), ("one_of_each", "one on each side"), ("both_among_old", "both on the other side")):
            rows += f"<tr><td>{name}: {who}</td>" + "".join(f'<td class="n">{percent(x[f"{key}_{f}"])}</td>' for f in ("in_30s", "confirmed") for x in (a, b)) + "</tr>"
    old = [100 * (r["reach_among_old"] - r["reach_among_old_today"]) for r in (ROWS["where", f"{k}/0.5/one side/4 packets"] for k in ("hubs", "sparse"))]
    assert min(old) > 2
    return ("<p>In these simulations, all repeaters on one side of the area were updated and none on the other side. All people had new firmware.</p>"
            '<table><thead><tr><th style="width:36%">Two people who write to each other</th><th class="n">In 30 s, part 3</th><th class="n">In 30 s, part 4</th><th class="n">Confirmed, part 3</th><th class="n">Confirmed, part 4</th></tr></thead><tbody>'
            + rows + "</tbody></table>"
            "<p>People inside the updated area get the full benefit, although the rest of the network has not been updated. For messages across the border, part 4 makes no clear difference, because the radios learn for each contact which form works. "
            f"People on the side with existing repeaters also received {min(old):.0f} percentage points more group messages than before, probably because the traffic that comes from the other side collides less often.</p>"
            "<p>If the sender does not know about an existing repeater on the way, a group message is not affected, because it is carried. A private message that was sent as a native flood is lost there, and the second attempt is carried. "
            "This was also tested on a PC with the message code of v1.13.0 and v1.19.0 in the existing repeater. All messages arrived by the second attempt.</p>")


def order_text():
    v = {(x, k): percent(ROWS["where", f"hubs/{x}/{k}/4 packets"]["confirmed"]) for x in ("0.25", "0.5") for k in ("anywhere", "hubs first", "hubs last", "one side") if ("where", f"hubs/{x}/{k}/4 packets") in ROWS}
    return (f"<p>On networks with hubs, the repeaters with the most neighbours should be updated first. With a quarter of the repeaters updated in this order, {v['0.25', 'hubs first']} of private messages were confirmed, "
            f"compared with {v['0.25', 'anywhere']} if they were updated at random and {mx('hubs', 'today', 'confirmed')} today. With half of them updated, the values were {v['0.5', 'hubs first']} and {v['0.5', 'anywhere']}, "
            f"and only {v['0.5', 'hubs last']} if the hubs were updated last. In sparse networks, the order made no clear difference.</p>"
            f"<p>It is also better to update neighbouring repeaters together than the same number in different places ({v['0.5', 'one side']} compared with {v['0.5', 'anywhere']} with half updated). Repeaters should be updated before companions.</p>")


def draft10_text():
    return (f"In a dense network with three quarters of the repeaters updated, the design of draft 10 confirmed only {mx('dense', '0.75/draft 10', 'confirmed_in_30s')} of private messages within 30 seconds, "
            f"compared with {mx('dense', 'today', 'confirmed_in_30s')} today. After a change of the rules in section 4.3, the value is {mx('dense', '0.75/4 packets', 'confirmed_in_30s')}.")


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
    return "3,600"


FORK, PROPOSAL = "https://github.com/jasonkresch/MeshCore", "https://github.com/jasonkresch/meshcore-v2-proposal"


def diff(path, text):
    """GitHub marks each file on a comparison page by the SHA-256 of its path."""
    return f'<a href="{FORK}/compare/v2-base...v2-prototype#diff-{hashlib.sha256(path.encode()).hexdigest()}">{text}</a>'


def patch(name, text):
    return f'<a href="{PROPOSAL}/blob/main/patches/{next((HERE.parent.parent / "patches").glob(name + "*")).name}">{text}</a>'


def code_table():
    """Lines of code were counted in src/ and examples/, on 28 December 2026."""
    ours = "New"
    rows = [
        (1, "Hop retries", "890", "Florian Sager, one addition", '<a href="https://github.com/meshcore-dev/MeshCore/pull/2670/files">#2670</a>'),
        (1, "Private messages first, channel sensing", "40", ours, patch("0002", "patch 0002")),
        (2, "Neighbour maps, relay order, leaving out relays, detours", "780", ours, diff("src/helpers/NeighbourMaps.cpp", "diff") + ", " + patch("0001", "patch 0001")),
        (2, "Home repeaters", "360", ours, diff("src/helpers/Dependents.cpp", "diff") + ", " + patch("0006", "patch 0006")),
        (2, "Timeouts and attempts", "150", ours, diff("src/helpers/BaseChatMesh.cpp", "diff")),
        (2, "Capability bits, antenna height and gain", "110", ours, patch("0004", "patches 0004") + ", " + patch("0007", "0007")),
        (3, "Version 2 private messages", "1,480", ours + ". Uses MeshCore’s existing crypto library", diff("src/helpers/v2/V2Frame.h", "encryption") + ", " + diff("src/helpers/BaseChatMeshV2.cpp", "messages") + ", " + patch("0005", "patch 0005")),
        (3, "Key renewal", "300", ours, diff("src/helpers/v2/V2Renewal.h", "diff")),
        (3, "Version 2 group channels, signatures", "220", ours, diff("src/helpers/v2/V2Group.h", "diff")),
        (4, "Native packets", "700", ours, diff("src/Mesh.cpp", "routing") + ", " + diff("src/helpers/v2/V2Repeaters.h", "conditions")),
        (4, "Forwarding of unknown versions", "60", ours, patch("0003", "patch 0003")),
    ]
    return "".join(f'<tr><td>{part}</td><td>{a}</td><td class="n">about {n}</td><td>{who}</td><td>{link}</td></tr>' for part, a, n, who, link in rows)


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
              "<span>MeshCore: routing improvements and version 2 · Draft 11 · Independent community proposal</span>"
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
