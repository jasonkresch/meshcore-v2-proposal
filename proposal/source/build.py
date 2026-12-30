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
import html as htmllib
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
    return (f"With medium traffic, parts 1 and 2 confirmed more private messages and answered more requests than the current firmware in all {n} networks. "
            f"Group messages reached more people in {c} of the {n}.")


def worse_text():
    levels = ("quiet", "medium", "busy")
    fine = [ROWS["final", f"{level}/stage 1"]["not_worse"] for level in levels]
    luck = [ROWS["final", f"{level}/chance"]["not_worse"] for level in levels]
    assert min(luck[1:]) > .99
    return (f"An average can hide the fact that some people are worse off. To check for this, each person was compared with the same person in the same network running the current firmware. "
            f"A person counted as not worse off if the percentage of group messages that they received fell by at most 5 percentage points. For example, someone who receives 75% of the messages today must still receive at least 70%. "
            f"With parts 1 and 2, at least {percent(min(fine))} of people were not worse off, at every level of traffic. "
            f"Part of any difference is chance. To measure how much, the current firmware was run a second time on the same networks, with different random events, and compared with the first run. "
            f"By the same test, {percent(luck[0])} of people were not worse off on the quiet network, and more than 99% on the other two. Chance matters more on the quiet network, because fewer messages are sent there.")


def delay_items():
    m, b, today = (ROWS["final", k] for k in ("medium/stage 1", "busy/stage 1", "busy/today"))
    return (f"<li>Group messages take longer to arrive, because repeaters wait for their turn to relay ([[maps-use]]): {m['group_delay_s']:.0f} seconds on average instead of {seconds_of('final', 'medium/today')} with medium traffic, "
            f"and {b['group_delay_s']:.0f} seconds instead of {today['group_delay_s']:.1f} on a busy network.</li>"
            f"<li>While only some of the repeaters in a dense network have been updated, fewer private messages are confirmed within 30 seconds. The same happens on networks with more traffic than the channel can carry. "
            f"In both cases, more messages are confirmed eventually.</li>")


def delay_text():
    b, today = (ROWS["final", k] for k in ("busy/stage 1", "busy/today"))
    assert abs(b["group_reach"] - today["group_reach"]) < .015
    return (f"<p>On the busy network, parts 1 and 2 don't help group messages: they reach about as many people as with the current firmware. Fewer private messages are confirmed within 30 seconds "
            f"({percent(b['confirmed_in_30s'])} instead of {percent(today['confirmed_in_30s'])}), but more are confirmed eventually ({percent(b['confirmed'])} instead of {percent(today['confirmed'])}). "
            f"This network carries more traffic than its channel can handle: the channel is in use {percent(today['channel_busy'])} of the time. For comparison, the busiest repeaters in the United Kingdom "
            f"<a href=\"https://meshcore.co.uk/blog/damaged-packets.html\">spend 23 to 24% of the day receiving</a>, which is close to the medium level in the simulation ({percent(ROWS['final', 'medium/today']['channel_busy'])}). "
            f"Better forwarding reduces the damage done by too much traffic, but it doesn't reduce the traffic itself. The flood limit ([[limit]]) does.</p>")


def check_claims():
    for (group, name), today in ROWS.items():
        if group == "vary" and name.endswith("/today"):
            new = ROWS[group, name.replace("/today", "/stage 1")]
            for field in ("group_reach", "worst_served", "confirmed_in_30s", "confirmed", "answered", "efficiency"):
                assert new[field] > today[field], (name, field)


SHAPES = {"hubs": "networks with hubs", "dense": "dense networks", "sparse": "sparse networks"}
HEADS = ("Networks with hubs", "Dense networks", "Sparse networks")


def compare(before, after, rows, heads=HEADS):
    """A table of results on the three kinds of network. Each cell shows the value before and after."""
    body = ""
    for label, field in rows:
        if field == "group_delay_s":
            values = [f"+{ROWS['mixed', f'{k}/{after}'][field] - ROWS['mixed', f'{k}/{before}'][field]:.1f} s" for k in SHAPES]
        else:
            values = [f"{mx(k, before, field)} → {mx(k, after, field)}" for k in SHAPES]
        body += f"<tr><td>{label}</td>" + "".join(f'<td class="n">{v}</td>' for v in values) + "</tr>"
    return ('<table class="keep"><thead><tr><th></th>' + "".join(f'<th class="n">{h}</th>' for h in heads) + "</tr></thead><tbody>" + body + "</tbody></table>")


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
    d = [ROWS["mixed", f"{k}/1/1 logic"]["group_delay_s"] - ROWS["mixed", f"{k}/today"]["group_delay_s"] for k in SHAPES]
    for field in ("group_reach", "worst_served", "confirmed_in_30s", "confirmed", "answered"):
        assert min(points("today", "1/1 logic", field)) >= 0, field
    return ("<p>The table below compares the current firmware with part 1 alone, after every node has been updated. These results don't include flood resend and the flood limit, which [[growth-results]] covers.</p>"
            + compare("today", "1/1 logic", (("Private messages confirmed", "confirmed"), ("Private messages confirmed within 30 s", "confirmed_in_30s"),
                                             ("Requests answered", "answered"), ("People reached by a group message", "group_reach"), ("Time for a group message to arrive", "group_delay_s")))
            + f"<p>Group messages take {min(d):.1f} to {max(d):.1f} seconds longer to arrive, because repeaters now listen before they transmit and send private messages first. "
              "None of the other results in [[fig-results]] got worse.</p>")


def part2_text():
    g = points("today", "1/2 maps", "group_reach")
    for k in SHAPES:
        assert ROWS["mixed", f"{k}/1/2 maps"]["airtime_per_hour_s"] < ROWS["mixed", f"{k}/today"]["airtime_per_hour_s"], k
    return ("<p>The table below compares the current firmware with parts 1 and 2 together, after every node has been updated.</p>"
            + compare("today", "1/2 maps", (("Private messages confirmed", "confirmed"), ("Private messages confirmed within 30 s", "confirmed_in_30s"),
                                            ("Requests answered", "answered"), ("People reached by a group message", "group_reach")))
            + f"<p>Group messages reached {min(g)} to {max(g)} percentage points more people, while using less airtime. The percentage of private messages confirmed within 30 seconds barely changed, "
              "because repeaters now wait for their turn and companions wait longer before they try again.</p>")


def part3_text():
    pairs = [(ROWS["mixed", f"{k}/{x}/2 maps"], ROWS["mixed", f"{k}/{x}/3 messages"]) for k in SHAPES for x in ("0.25", "0.5", "0.75", "0.9", "1")]
    quick, ever = (100 * sum(b[f] - a[f] for a, b in pairs) / len(pairs) for f in ("confirmed_in_30s", "confirmed"))
    assert -1.5 < quick < -.5 and abs(ever) < .5, (quick, ever)
    return ("Delivery changes very little. Receipts and returned routes are 4 to 11 bytes longer than in version 1. Averaged over all simulated networks, about 1 percentage point fewer messages "
            "were confirmed within 30 seconds than with parts 1 and 2 alone. The percentage confirmed at any time was the same.")


def part4_text():
    c = {k: ROWS["change", k] for k in ("vanish/stage 1", "vanish/v2", "move/stage 1", "move/v2")}
    half, quarter = (points(f"{x}/3 messages", f"{x}/4 packets", "confirmed_in_30s") for x in ("0.5", "0.25"))
    ever = [ROWS["final", f"{level}/{k}"]["confirmed"] for level in ("quiet", "medium") for k in ("stage 1", "v2")]
    return ("<p>The table below compares all four parts with parts 1 to 3, in which private messages are always wrapped. Every node has been updated.</p>"
            + compare("1/3 messages", "1/4 packets", (("Private messages confirmed within 30 s", "confirmed_in_30s"), ("Private messages confirmed", "confirmed")))
            + "<p>Native packets help most where a route has several hops whose links differ in quality. In dense networks, most messages need only two repeaters, so there is little to choose from.</p>"
            f"<p>With half of the repeaters updated, {min(half)} to {max(half)} percentage points more messages were confirmed within 30 seconds. With a quarter updated, there was no clear difference "
            f"({min(quarter)} to {max(quarter)} points). The benefit applies to people who write to each other repeatedly, because the first message to a new contact is always wrapped. "
            f"In [[fig-traffic]], where most messages are first messages, part 4 increased the percentage confirmed at any time (for example from {percent(ever[2])} to {percent(ever[3])} with medium traffic), "
            "but not the percentage confirmed within 30 seconds.</p>"
            + recovery_table())


def recovery_table():
    """Private messages after a change in the network: networks with hubs, medium traffic, every node updated."""
    c = {k: ROWS["change", f"{e}/{v}"] for e in ("vanish", "move") for v in ("today", "stage 1", "v2") for k in [(e, v)]}
    count = [ROWS[k]["direct_messages"] for k in ROWS if k[0] == "change"]
    for e in ("vanish", "move"):
        assert c[e, "today"]["confirmed"] < c[e, "stage 1"]["confirmed"] < c[e, "v2"]["confirmed"], e
    rows = "".join(f"<tr><td>{name}, {when}</td>" + "".join(f'<td class="n">{percent(c[e, v][f])}</td>' for v in ("today", "stage 1", "v2")) + "</tr>"
                   for e, name in (("vanish", "15% of the repeaters failed"), ("move", "People moved to another place"))
                   for f, when in (("confirmed_in_30s", "confirmed within 30 s"), ("confirmed", "confirmed at any time")))
    return ("<p>Part 4 also helps when the network changes. In these simulations, either 15% of the repeaters failed at once, or people moved to another place. "
            "The table below shows the percentage of private messages that were confirmed in the 15 minutes after the change. "
            "Only messages between people who already had a route to each other were counted. The network had hubs and medium traffic, and every node had been updated.</p>"
            '<table class="keep"><thead><tr><th>Change and result</th><th class="n">Current firmware</th><th class="n">Parts 1 and 2</th><th class="n">All four parts</th></tr></thead><tbody>'
            + rows + "</tbody></table>"
            "<p>In both cases, all four parts confirmed the most messages at any time. With the current firmware, a sender keeps using a route that no longer works until its attempts run out. "
            "With all four parts, a repeater that can't reach the next hop reports the failure to the sender, and the sender can switch to its second route. "
            f"Each value comes from only {min(count)} to {max(count)} messages, so differences of a few percentage points may be chance.</p>")


def mixed_text():
    dense = [ROWS["mixed", f"dense/{x}/4 packets"]["confirmed_in_30s"] for x in ("0.25", "0.5", "0.75", "0.9")]
    for k in SHAPES:
        for field in ("confirmed", "answered", "group_reach"):
            assert all(ROWS["mixed", f"{k}/{x}/4 packets"][field] > ROWS["mixed", f"{k}/today"][field] for x in ("0.25", "0.5", "0.75", "0.9", "1")), (k, field)
    return ("<ul><li><b>No minimum number of updated repeaters is needed.</b> With only a quarter of the repeaters updated, more private messages were confirmed, more requests were answered, "
            "and group messages reached more people than today, on all three kinds of network. Receipts and answers kept improving as more repeaters were updated.</li>"
            "<li><b>Quick confirmations depend on the kind of network.</b> On networks with hubs and on sparse networks, the percentage confirmed within 30 seconds stays about the same as today until half of the "
            f"repeaters have been updated, and then rises. On dense networks, it falls while the update is under way, to between {percent(min(dense))} and {percent(max(dense))}, compared with "
            f"{mx('dense', 'today', 'confirmed_in_30s')} today. After a full update, it is {mx('dense', '1/4 packets', 'confirmed_in_30s')}.</li>"
            "<li><b>Native packets (part 4) are useful once about half of the repeaters have been updated.</b> Below that, the radios quickly learn to use wrapped messages instead, and nothing is lost.</li></ul>")


def border_text():
    rows = ""
    for shape, name in (("hubs", "Network with hubs"), ("sparse", "Sparse network")):
        a, b = (ROWS["where", f"{shape}/0.5/one side/{p}"] for p in ("3 messages", "4 packets"))
        rows += f'<tr><td colspan="5"><b>{name}</b></td></tr>'
        for key, who in (("both_among_new", "Both in the updated area"), ("one_of_each", "One in each area"), ("both_among_old", "Both in the area with older repeaters")):
            rows += f"<tr><td>{who}</td>" + "".join(f'<td class="n">{percent(x[f"{key}_{f}"])}</td>' for f in ("in_30s", "confirmed") for x in (a, b)) + "</tr>"
        today = ROWS["mixed", f"{shape}/today"]
        rows += ("<tr><td>For comparison: all people, current firmware on every node</td>"
                 + "".join(f'<td class="n" colspan="2">{percent(today[f])}</td>' for f in ("confirmed_in_30s", "confirmed")) + "</tr>")
    old = [100 * (r["reach_among_old"] - r["reach_among_old_today"]) for r in (ROWS["where", f"{k}/0.5/one side/4 packets"] for k in ("hubs", "sparse"))]
    assert min(old) > 2
    return ("<p>In these simulations, half of the repeaters were updated: all repeaters in one area, and none in the rest of the network. Every person's radio had the same firmware as the updated repeaters, "
            "either parts 1 to 3 or all four parts. The table below shows the percentage of private messages that were confirmed, depending on where the two people who wrote to each other were. "
            "For comparison, the last row of each network gives the values for the whole network with the current firmware on every node. "
            "The simulation didn't record these values separately for each area.</p>"
            '<table class="keep wraphead"><thead><tr><th style="width:36%">Two people who write to each other</th><th class="n">Within 30 s, parts 1 to 3</th><th class="n">Within 30 s, all four parts</th>'
            '<th class="n">At any time, parts 1 to 3</th><th class="n">At any time, all four parts</th></tr></thead><tbody>'
            + rows + "</tbody></table>"
            "<p>People inside the updated area get the full benefit, even though the rest of the network hasn't been updated. People in the area with older repeaters do about as well as everybody does today. For messages across the border, part 4 makes no clear difference, "
            "because the radios learn for each contact which form works. "
            f"People on the side with older repeaters also received {min(old):.0f} percentage points more group messages than before, probably because traffic from the updated side collides less often.</p>"
            "<p>Sometimes a sender doesn't know that a repeater with older firmware is on the way. Group messages are not affected, because they are always wrapped. A private message that was sent as a native flood "
            "is dropped by that repeater, and the next attempt is sent wrapped. This case was also tested on a PC, with the message code of v1.13.0 and v1.19.0 in the older repeater. "
            "Every message arrived by the second attempt.</p>")


def order_text():
    v = {(x, k): percent(ROWS["where", f"hubs/{x}/{k}/4 packets"]["confirmed"]) for x in ("0.25", "0.5") for k in ("anywhere", "hubs first", "hubs last", "one side") if ("where", f"hubs/{x}/{k}/4 packets") in ROWS}
    return (f"<p>On networks with hubs, the repeaters with the most neighbors should be updated first. With a quarter of the repeaters updated in this order, {v['0.25', 'hubs first']} of private messages were confirmed, "
            f"compared with {v['0.25', 'anywhere']} when the repeaters were updated in random order, and {mx('hubs', 'today', 'confirmed')} today. With half of them updated, the values were {v['0.5', 'hubs first']} "
            f"and {v['0.5', 'anywhere']}, and only {v['0.5', 'hubs last']} when the hubs were updated last. On sparse networks, the order made no clear difference.</p>"
            f"<p>It is also better to update neighboring repeaters together than the same number of repeaters spread around the network: {v['0.5', 'one side']} compared with {v['0.5', 'anywhere']} with half "
            "of them updated. Repeaters should be updated before companions.</p>")


def draft10_text():
    return (f"In a dense network with three quarters of the repeaters updated, the design of draft 10 confirmed only {mx('dense', '0.75/draft 10', 'confirmed_in_30s')} of private messages within 30 seconds, "
            f"compared with {mx('dense', 'today', 'confirmed_in_30s')} today. After the rules in [[maps-use]] were changed, the value is {mx('dense', '0.75/4 packets', 'confirmed_in_30s')}.")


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
    return "3,800"


FORK, PROPOSAL = "https://github.com/jasonkresch/MeshCore", "https://github.com/jasonkresch/meshcore-v2-proposal"


def diff(path, text):
    """GitHub marks each file on a comparison page by the SHA-256 of its path."""
    return f'<a href="{FORK}/compare/v2-base...v2-prototype#diff-{hashlib.sha256(path.encode()).hexdigest()}">{text}</a>'


def patch(name, text):
    return f'<a href="{PROPOSAL}/blob/main/patches/{next((HERE.parent.parent / "patches").glob(name + "*")).name}">{text}</a>'


def code_table():
    """Lines of code were counted in src/ and examples/, on 29 December 2026."""
    ours = "New"
    rows = [
        (1, "Hop retries", "890", "Florian Sager, one addition", '<a href="https://github.com/meshcore-dev/MeshCore/pull/2670/files">#2670</a>'),
        (1, "Private messages first, channel sensing", "40", ours, patch("0002", "patch 0002")),
        (1, "Flood limit", "150", ours, diff("src/helpers/RoutingPolicy.h", "diff") + ", " + patch("0008", "patch 0008")),
        (1, "Flood resend", "130", ours, diff("src/Dispatcher.cpp", "diff") + ", " + patch("0009", "patch 0009")),
        (1, "Forwarding newer versions", "50", ours, patch("0003", "patch 0003")),
        (2, "Neighbor maps, relay order, leaving out relays, detours", "780", ours, diff("src/helpers/NeighbourMaps.cpp", "diff") + ", " + patch("0001", "patch 0001")),
        (2, "Home repeaters", "360", ours, diff("src/helpers/Dependents.cpp", "diff") + ", " + patch("0006", "patch 0006")),
        (2, "Timeouts and attempts", "150", ours, diff("src/helpers/BaseChatMesh.cpp", "diff")),
        (2, "Capability bits, antenna height and gain", "110", ours, patch("0004", "patches 0004") + ", " + patch("0007", "0007")),
        (3, "Version 2 private messages", "1,480", ours + ". Uses MeshCore’s existing crypto library", diff("src/helpers/v2/V2Frame.h", "encryption") + ", " + diff("src/helpers/BaseChatMeshV2.cpp", "messages") + ", " + patch("0005", "patch 0005")),
        (3, "Key renewal", "300", ours, diff("src/helpers/v2/V2Renewal.h", "diff")),
        (3, "Version 2 group channels, signatures", "220", ours, diff("src/helpers/v2/V2Group.h", "diff")),
        (4, "Native packets", "700", ours, diff("src/Mesh.cpp", "routing") + ", " + diff("src/helpers/v2/V2Repeaters.h", "conditions")),
            ]
    return "".join(f'<tr><td>{part}</td><td>{a}</td><td class="n">about {n}</td><td>{who}</td><td>{link}</td></tr>' for part, a, n, who, link in rows)


def airtime(size):
    """Seconds on air for a packet of so many bytes, at SF8, 62.5 kHz and coding rate 4/5."""
    symbol = 2 ** 8 / 62500
    return (36.25 + 8 + 5 * math.ceil((8 * size - 32 + 44) / 32)) * symbol


def map_size(links):
    return 2 + 8 + 4 * min(links, 24) + 64


def big(size, kind, field, group="large", level="quiet"):
    """From the simulations of growing networks. group 'large': a larger area, 'denser': more repeaters in the same area."""
    return percent(ROWS[group, f"{size}/{level}/{kind}"][field])


AUTO, AUTO_HOPS = "all + first hop, automatic", "1 + first hop, automatic"


def lists_air(kind):
    return percent(ROWS["lists", f"dense, 40/{kind}"]["airtime_per_hour_s"] / ROWS["lists", "dense, 40/today"]["airtime_per_hour_s"])


def growth_problem():
    return (f"In the simulation, 200 people in a network of 500 repeaters kept the channel busy {big(500, 'today', 'channel_busy')} of the time, even though each person sent only one group message "
            "every two hours, plus the usual other traffic.")


def growth_today():
    for group in ("large", "denser"):
        for field in ("local_reach", "near_in_30s"):
            assert ROWS[group, "1000/quiet/today"][field] < ROWS[group, "125/quiet/today"][field], (group, field)
    return (f"With the current firmware, a network of 1,000 repeaters spread over a larger area had a channel use of {big(1000, 'today', 'channel_busy')}, compared with {big(125, 'today', 'channel_busy')} "
            f"for 125 repeaters, although nobody sent more. Group messages reached {big(1000, 'today', 'local_reach')} of nearby people instead of {big(125, 'today', 'local_reach')}. "
            f"When the 1,000 repeaters were packed into the area of the first 125, the channel use was {big(1000, 'today', 'channel_busy', 'denser')}, and group messages reached "
            f"{big(1000, 'today', 'local_reach', 'denser')} of nearby people. About {big(1000, 'today', 'flood_air_from_far')} of the airtime spent on relaying group messages and adverts went to floods "
            "that came from outside the nearby area.")


def growth_hops():
    return (f"In the simulated networks with 1,000 repeaters over a larger area, even the two repeaters furthest apart had only {ROWS['large', '1000/quiet/today']['diameter']:.0f} other repeaters between them.")


def growth_regions():
    a, b = "today", "today, regions"
    return (f"In the simulation of 1,000 repeaters with the current firmware, regions of a suitable size raised the percentage of nearby people who received a group message from {big(1000, a, 'local_reach')} "
            f"to {big(1000, b, 'local_reach')}, and lowered the channel use from {big(1000, a, 'channel_busy')} to {big(1000, b, 'channel_busy')}. The drawback is that two people in different regions "
            "can't find each other with a flood.")


def flood_split():
    r = ROWS["large", "1000/quiet/today"]
    assert r["reach_nobody"] + r["reach_everybody"] > .93
    return (f"In the simulated networks with 1,000 repeaters and the current firmware, {percent(r['reach_nobody'])} of group messages reached fewer than a tenth of all people, "
            f"and {percent(r['reach_everybody'])} reached more than nine tenths. Almost none were in between.")


def resend_effect():
    r, c = ROWS["large", "1000/quiet/today"], ROWS["large", "1000/quiet/companions"]
    return (f"Flood resend helps even when only companions have it. With flood resend in the companions and the current firmware in all repeaters, group messages reached {percent(c['local_reach'])} "
            f"of nearby people instead of {percent(r['local_reach'])}, and {percent(c['near_in_30s'])} of private messages between nearby people were confirmed within 30 seconds, instead of {percent(r['near_in_30s'])}.")


LOSSES = {(r["set"], r["rule"]): {k: float(v) for k, v in r.items() if k not in ("set", "rule")} for r in csv.DictReader(open(Path(__file__).resolve().parents[2] / "simulator/results/frontier.csv"))}


def frontier_caption():
    return ("Average of 26 networks of 8 kinds, with 125 to 1,000 repeaters and a channel use between 6% and 80% with the current firmware. Each line runs from a strict limit on the right to a loose one on the left. "
            "“No limit” is a separate point. The point marked “Proposed” is the rule in [[limit]].")


def frontier_text():
    p, n, d, h, best = (LOSSES["check", k] for k in ("proposed", "no limit", "draft 12, distance", "draft 12, hops", "distance 60%"))
    for k in ("cost_10", "cost_30"):
        assert p[k] < min(n[k], d[k], h[k]), k
    assert p["cost_3"] < n["cost_3"] * 1.05 and best["cost_3"] < p["cost_3"] and abs(best["cost_10"] - p["cost_10"]) < .01 and p["cost_30"] < best["cost_30"]
    group = [percent(1 - (r["nearby"] + r["everybody"]) / 2) for r in (p, best)]
    personal = [percent((2 - r["confirmed"] - r["answered"] + (r["confirmed"] - r["in_30s"]) / 3) / 2) for r in (p, best)]
    return (f"<p>Without any limit, {percent(1 - n['confirmed'])} of private messages were never confirmed. With the proposed limit, {percent(1 - p['confirmed'])} were never confirmed, "
            f"but group messages reached {percent(p['everybody'])} of all people instead of {percent(n['everybody'])}. When a lost private message counts as much as 10 or 30 lost group messages, "
            "the proposed limit loses less than no limit, and less than the limits of draft 12, which were stricter and left airtime unused. When it counts as much as 3, having no limit is just as good.</p>"
            f"<p>With the proposed limit, the busiest tenth of the repeaters heard the channel in use {percent(p['busiest_tenth'])} of the time on average. Above that level, collisions caused more losses "
            "than the extra floods prevented.</p>"
            "<p><b>Hops or distance.</b> A flood could also be limited by the distance from its sender instead of by hops. "
            f"A limit by distance lost fewer group messages ({group[1]} instead of {group[0]}), but more private messages and requests ({personal[1]} instead of {personal[0]}). "
            "It was better when a lost private message counted as much as 3 group messages, equal at 10, and worse at 30. "
            f"In networks with 1,000 repeaters over a larger area, it was clearly better: with little traffic, group messages reached {big(1000, 'all + first hop, by position', 'group_reach')} of all people "
            f"instead of {big(1000, AUTO, 'group_reach')}, and just as many private messages were confirmed. However, the simulation assumed that every repeater knows the positions of all the others.</p>"
            "<p>This proposal uses hops for now, because hops work in every packet that is sent today. Distance could be added later without a new packet field. The path of a flood contains the ID of "
            "the first repeater, and that repeater's advert contains its position. A repeater that knows this position could use the distance, and use hops otherwise. This hasn't been simulated yet.</p>")


def growth_results():
    kinds = ("today", AUTO_HOPS, AUTO)
    rows = ""
    for group, what in (("large", "Larger area"), ("denser", "Denser area")):
        for field, label in (("local_reach", "group messages reach nearby people"), ("near_in_30s", "private messages between nearby people confirmed within 30 s"), ("answered", "requests answered")):
            rows += f"<tr><td>{what}: {label}</td>" + "".join(f'<td class="n">{big(1000, k, field, group)}</td>' for k in kinds) + "</tr>"
    far = [percent(ROWS["large", f"1000/quiet/{k}"]["far_confirmed"]) for k in ("today", AUTO)]
    a = [[big(n, k, "group_reach") for k in ("today", AUTO)] for n in (125, 1000)]
    return (f"<p>{resend_effect()}</p>"
            "<p>The table below shows the results for 1,000 repeaters with little traffic, when flood resend and the flood limit are added to part 1 alone or to all four parts.</p>"
            '<table class="keep"><thead><tr><th>1,000 repeaters</th><th class="n">Current firmware</th><th class="n">Part 1</th><th class="n">All four parts</th></tr></thead><tbody>'
            + rows + "</tbody></table>"
            f"<p>Private messages to people far away were confirmed in {far[1]} of all cases, compared with {far[0]} today. Across the whole network, group messages reached {a[1][1]} of all people "
            f"instead of {a[1][0]} with 1,000 repeaters over a larger area. This is the price of the limit. With 125 repeaters, where the limit rarely applies, the values were {a[0][1]} and {a[0][0]}.</p>"
            "<p>The <a href=\"https://github.com/jasonkresch/meshcore-v2-proposal/blob/main/docs/large-networks.md\">repository</a> has results for more traffic, other shapes of network, and other limits.</p>")


def growth_extreme():
    a, b = (ROWS["denser", f"1000/medium/{k}"] for k in ("today", AUTO))
    return (f"With 1,000 repeaters in the area of the first 125 and four times the traffic, the channel was still in use {percent(b['channel_busy'])} of the time with the limit "
            f"({percent(a['channel_busy'])} today), and group messages reached {percent(b['local_reach'])} of nearby people ({percent(a['local_reach'])} today).")


def growth_half():
    r = [percent(ROWS["large", f"1000/quiet/{k}"]["local_reach"]) for k in ("today", AUTO + ", half", AUTO)]
    return f"With half of all nodes updated, group messages reached {r[1]} of nearby people, compared with {r[0]} today and {r[2]} when everybody has updated."


def svg(name):
    return (HERE / name).read_text()


def number(html):
    """Numbers the headings and figures, and fills in references: [[id]] gives "section 3.4", [[^id]] "Section 3.4", [[#id]] "3.4"."""
    found, entries, count = {}, [], {"h2": 0, "h3": 0, "appendix": 0, "figure": 0}

    def heading(m):
        tag, attrs, title = m[1], m[2], m[3]
        if "front" in attrs:
            entries.append(("front", re.search(r'id="([^"]+)"', attrs)[1], title))
            return m[0]
        if tag == "h2" and "appendix" in attrs:
            count["appendix"] += 1
            num = "ABCDEFGH"[count["appendix"] - 1]
            kind, label = "appendix", f"Appendix {num}. "
        elif tag == "h2":
            count["h2"] += 1
            count["h3"] = 0
            num = str(count["h2"])
            kind, label = "section", f"{num}. "
        else:
            count["h3"] += 1
            num = f"{count['h2']}.{count['h3']}"
            kind, label = "section", f"{num}. "
        ident = re.search(r'id="([^"]+)"', attrs)
        if not ident:
            attrs += f' id="s{num}"'
        ident = ident[1] if ident else f"s{num}"
        found[ident] = (kind, num)
        entries.append((tag, ident, label + title))
        return f"<{tag}{attrs}>{label}{title}</{tag}>"

    def figure(m):
        count["figure"] += 1
        found[m[1]] = ("figure", str(count["figure"]))
        return f'<p class="ft" id="{m[1]}">Figure {count["figure"]}. '

    def ref(m):
        style, ident = m[1], m[2]
        kind, num = found[ident]
        text = num if style == "#" else f"{kind.capitalize() if style == '^' else kind} {num}"
        return f'<a href="#{ident}">{text}</a>'

    html = re.sub(r"<(h2|h3)([^>]*)>(.*?)</\1>", heading, html)
    html = re.sub(r'<p class="ft" id="([^"]+)">', figure, html)
    html = re.sub(r"\[\[([#^]?)([\w-]+)\]\]", ref, html)
    assert "[[" not in html
    return html, entries


def contents(entries, pages):
    """The table of contents, with page numbers from an earlier rendering, or placeholders of the same width."""
    rows = ""
    for tag, ident, title in entries:
        if tag == "front":
            continue
        page = pages.get(htmllib.unescape(re.sub("<[^>]+>", "", title)), "00")
        rows += f'<p class="toc-{tag}"><a href="#{ident}"><span class="t">{title}</span><span class="dots"></span><span class="pg">{page}</span></a></p>'
    return rows


def outline_pages(path):
    """The page of each heading, from the bookmarks that Chrome writes into the PDF."""
    from pypdf import PdfReader
    reader, pages = PdfReader(path), {}

    def walk(items):
        for item in items:
            if isinstance(item, list):
                walk(item)
            else:
                pages[item.title.strip()] = reader.get_destination_page_number(item) + 1
    walk(reader.outline)
    return pages


def typography(html):
    """Curly apostrophes in the text, but not inside tags."""
    return re.sub(r">([^<]+)<", lambda m: ">" + m[1].replace("'", "’") + "<", html)


FOOTER = ('<div style="font-family:Liberation Sans,Arial;font-size:8px;color:#777;width:100%;padding:0 .85in;display:flex;justify-content:space-between">'
          "<span>MeshCore: routing improvements and version 2 · Draft 17 · Community proposal</span>"
          '<span><span class="pageNumber"></span> / <span class="totalPages"></span></span></div>')


def render(html):
    from playwright.sync_api import sync_playwright
    page_file = HERE / "filled.html"
    page_file.write_text(html)
    chrome = os.environ.get("CHROME") or shutil.which("google-chrome") or shutil.which("chromium")
    with sync_playwright() as p:
        browser = p.chromium.launch(executable_path=chrome, args=["--no-sandbox"])
        page = browser.new_page()
        page.goto(page_file.as_uri())
        page.wait_for_timeout(600)
        page.pdf(path=str(OUT), format="Letter", display_header_footer=True, header_template="<span></span>", footer_template=FOOTER,
                 margin=dict(top=".8in", bottom=".85in", left=".85in", right=".85in"), print_background=True, tagged=True, outline=True)
        browser.close()
    page_file.unlink()


def main():
    check_claims()
    html = re.sub(r"\{\{(.*?)\}\}", lambda m: eval(m[1]), (HERE / "proposal.html").read_text())
    html, entries = number(typography(html))
    if (HERE / "fonts.css").exists():                            # optional, not in the repository: @font-face rules for Inter
        html = html.replace("</head>", '<link rel="stylesheet" href="fonts.css"></head>')
    marker = '<div class="toc"></div>'
    pages = {}
    for _ in range(3):                       # the first rendering tells on which page each heading is
        render(html.replace(marker, f'<div class="toc">{contents(entries, pages)}</div>'))
        found = outline_pages(OUT)
        if found == pages:
            break
        pages = found
    missing = [t for tag, _, t in entries if tag != "front" and htmllib.unescape(re.sub("<[^>]+>", "", t)) not in pages]
    assert not missing, missing
    print("written:", OUT)


if __name__ == "__main__":
    main()
