#!/usr/bin/env python3
"""Runs every experiment behind the proposal. Finished runs are kept in results/raw.jsonl.gz and skipped next time.

    python3 experiments.py            # all; about 6,500 runs, roughly 8 hours on 2 cores if started from nothing
    python3 experiments.py load mix   # some groups only
"""
import gzip
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

HERE = Path(__file__).parent
RAW = HERE / "results/raw.jsonl.gz"
SEEDS_FROM = 101                         # settings were tuned on other seeds
SPARSE, DENSE = 8, 25                    # neighbours per repeater
TODAY, STAGE1, V2 = 0, 1, 2

# Stage 1 with everything switched off, which behaves like today's firmware. PARTS then adds one thing at a time.
OFF = dict(cancel=0, scale_wait=0, sense=0, direct_first=0, thin=0, group_max_age=1e9, hop_retry=0, detour=0, map_routes=0,
           strong_first=0, timers=0, load_timers=0)
PARTS = {
    "cancel": dict(cancel=1), "window": dict(scale_wait=1), "cad": dict(sense=1), "path": dict(strong_first=1), "timer": dict(timers=1),
    "shed": dict(direct_first=1, thin=1, group_max_age=6), "map": dict(map_routes=1), "hop": dict(hop_retry=1),
    "hopmap": dict(hop_retry=1, detour=1, map_routes=1),
    "flow": dict(sense=1, cancel=1, scale_wait=1, direct_first=1, thin=1, group_max_age=6),
    "flowtimer": dict(sense=1, cancel=1, scale_wait=1, direct_first=1, thin=1, group_max_age=6, timers=1, load_timers=1),
}
# What if the model is wrong about something? Each of these changes one assumption for all three kinds of firmware.
ASSUMPTIONS = {
    "fade0": dict(slow_fade=0), "fade6": dict(slow_fade=6), "sir1": dict(capture=1), "sir6": dict(capture=6), "noise4": dict(noise_spread=4),
    "loud": dict(strong_share=.25, strong_gain=8),
    "cad50": dict(sense_prob=.5), "poisson": dict(poisson=1), "bursts": dict(poisson=1, chat=.7), "sf7": dict(sf=7), "cr8": dict(cr=8), "nr160": dict(repeaters=140), "tmo2": dict(timer_scale=2),
}
# Patches 0001 and 0002 as written: no channel sensing (that is `set cad on`), and today's busy-channel rules
PATCHES = dict(OFF, cancel=1, scale_wait=1, backoff=0, direct_first=1, thin=1)
# The prototype firmware, and what is still missing from it, added step by step
PROTOTYPE = dict(PATCHES, hop_retry=1)
STEPS = {
    "as built": {}, "+maps": dict(detour=1, map_routes=1), "+maps+timers": dict(detour=1, map_routes=1, timers=1, load_timers=1),
    "+timers": dict(timers=1, load_timers=1), "+timers+detours": dict(timers=1, load_timers=1, detour=1),
    "+timers+detours+cad": dict(timers=1, load_timers=1, detour=1, sense=1, backoff=1),
    "+timers+detours+strong": dict(timers=1, load_timers=1, detour=1, strong_first=1),
    "+timers+detours+cad+strong": dict(timers=1, load_timers=1, detour=1, sense=1, backoff=1, strong_first=1),
    "+timers+detours+cad+age": dict(timers=1, load_timers=1, detour=1, sense=1, backoff=1, group_max_age=6),
    "+timers+age": dict(timers=1, load_timers=1, group_max_age=6),
    "+timers+detours+backoff": dict(timers=1, load_timers=1, detour=1, backoff=1),
    **{f"pr2670 waits, {k} on route{name}": dict(timers=1, load_timers=1, detour=1, group_max_age=6, pr2670_waits=1, route_tries=k, **more)
       for k in (1, 2, 3) for name, more in (("", {}), ("+cad", dict(sense=1, backoff=1)))},
    **{f"pr2670 waits, alternating{name}": dict(timers=1, load_timers=1, detour=1, group_max_age=6, pr2670_waits=1, alternate=1, **more)
       for name, more in (("", {}), ("+cad", dict(sense=1, backoff=1)))},
    "+maps+timers+cad": dict(detour=1, map_routes=1, timers=1, load_timers=1, sense=1, backoff=1),
}


# The prototype firmware as it is, on 26 December 2026, and the design that is to replace it: a repeater leaves out a relay only if the maps
# say that every neighbour has probably heard the packet, and well-connected repeaters wait least.
CURRENT = dict(PROTOTYPE, timers=1, load_timers=1, detour=1, group_max_age=6, pr2670_waits=1, alternate=1, mode=STAGE1)
REVISED = dict(CURRENT, pr2670_waits=0, cover=1, cover_any=1, cover_link=.05, hubs_first=1, regard=1, regard_below=3, flood_k=25, sense=1, backoff=1)
# ... and with repeaters taking turns, the one that reaches the most others first
IN_TURN = dict(REVISED, useful_first=3, window_min=1, window_each=1, extend=1)
# ... and whoever hears at most 3 repeaters well has one that never leaves out a relay
HOME_REPEATER = dict(IN_TURN, regard_others=2)
# The recommended design of draft 7. In addition, repeaters take care of people with old firmware who are within reach of few others, and new
# companions keep today's timers until at least half of the repeaters around them are new.
RECOMMENDED = dict(HOME_REPEATER, regard=4, timers_blend=2)
NATIVE = dict(RECOMMENDED, mode=V2, strong_first=1)
# What the prototype firmware really does since 27 December 2026. It goes only by what a repeater can know, keeps the tested waits of pull
# request 2670 and today's rule for a busy channel, and counts 1-byte IDs in paths, which are still the default, as weak evidence.
# Version 2 packets have 2-byte IDs.
AS_BUILT = dict(RECOMMENDED, as_built=1, pr2670_waits=1, group_max_age=1e9, person_wait=3, byte_trust=.6, roll_call=1, short_ids=1, backoff=0, group_stretch=0)
# The same since 28 December 2026: what an old neighbour has heard is estimated from the maps of those who hear it, and repeaters take turns
# only if at least 80% of those around them are new. With new repeaters only, this changes nothing.
AS_BUILT_MIXED = dict(AS_BUILT, cover_old=.15, turns_from=.8)
# All of the following packets are native, and all repeaters pass them on: more than any real network will do
AS_BUILT_NATIVE = dict(AS_BUILT, mode=V2, strong_first=1, short_ids=0)
# Parts of it, added to today's firmware
NOTHING = dict(AS_BUILT, cancel=0, cover=0, cover_any=0, useful_first=0, extend=0, scale_wait=0, regard=0, roll_call=0, sense=0, backoff=0, direct_first=0, thin=0,
               hop_retry=0, detour=0, timers=0, load_timers=0, timers_blend=0)
TURNS, FIRST, RETRIES, DETOURS, TIMERS = ({k: AS_BUILT[k] for k in keys.split()} for keys in (
    "cancel cover cover_any useful_first extend scale_wait regard roll_call", "sense direct_first thin", "hop_retry", "hop_retry detour", "timers load_timers timers_blend"))
ALONE = {
    "retries": RETRIES, "retries, detours": DETOURS, "turns": TURNS, "turns, first": TURNS | FIRST, "turns, first, half": TURNS | FIRST | dict(upgraded=.5),
    "turns, first, retries": TURNS | FIRST | DETOURS, "timers": TIMERS,
}
# The four parts of the proposal, one on top of the other. LOGIC needs no new kind of packet, so nobody knows how new the repeaters
# around are, and the timers stay as they are.
LOGIC = dict(NOTHING, sense=1, direct_first=1, hop_retry=1)
FOUR_PARTS = {
    "1 logic": LOGIC, "2 maps": AS_BUILT_MIXED, "3 messages": dict(AS_BUILT_MIXED, mixed=1),
    "4 packets": dict(AS_BUILT_MIXED, mixed=1, native_floods=3, learn_from=0, learn_to=5, learn_share=.5, learn_both=1),
}
# Networks shaped like the one in Belgium, where few repeaters have many links and most have few (see README.md)
HUBS = dict(neighbours=5, terrain=6, repeaters=150)
NETWORKS = {
    "hubs, quiet": dict(HUBS, group_rate=.5), "hubs, medium": dict(HUBS, group_rate=2), "hubs, busy": dict(HUBS, group_rate=5),
    "hubs, homes": dict(HUBS, group_rate=2, homes=.15), "hubs, bursts": dict(HUBS, group_rate=2, poisson=1, chat=.7),
    "even 4": dict(neighbours=4, group_rate=1), "even 8": dict(neighbours=8, group_rate=5), "even 25": dict(neighbours=25, group_rate=5),
}
RELAY_ALL = dict(REVISED, cancel=0, cover=0, cover_any=0, thin=0, group_max_age=1e9)     # the same, but nobody leaves out a relay
FIRST_SEED = {"hubs": 301, "airtime": 301, "guard": 401, "best": 501, "final": 801, "vary": 801, "update": 801, "alone": 801, "change": 801, "ready": 801, "tried": 801, "mixed": 901, "where": 901, "start": 901, "large": 1001, "denser": 1001, "shapes": 1001, "lists": 1001}               # REVISED was tuned on 101 to 104


def traffic(group_rate):
    """Everything that real networks carry, in the proportions that two public analyzers show (docs/real-networks.md). Shares of airtime with
    today's firmware: group messages 35%, requests, logins and their answers 37%, adverts 19%, private messages 9%."""
    return dict(group_rate=group_rate, direct_rate=.07 * group_rate, request_rate=.45 * group_rate, advert_rate=.33 * group_rate, per_person=1)


LEVELS = {"quiet": .5, "medium": 2, "busy": 5}                 # group messages a minute. The channel is busy 8%, 24% and 40% of the time today
VARIED = {
    "hubs": {}, "15% live below their own repeater": dict(homes=.15), "answers in bursts": dict(poisson=1, chat=.7),
    "half as many repeaters": dict(repeaters=75, neighbours=2.5), "twice as many repeaters": dict(repeaters=300, neighbours=10, map_cap=24),
    "slow radio setting": dict(sf=9), "fast radio setting": dict(sf=7), "1 in 4 repeaters louder": dict(strong_share=.25, strong_gain=8),
    "2-byte IDs": dict(short_ids=0),
    "evenly spread, 4 neighbours": dict(neighbours=4, terrain=0, repeaters=80), "evenly spread, 8": dict(neighbours=8, terrain=0, repeaters=80),
    "evenly spread, 25": dict(neighbours=25, terrain=0, repeaters=80, map_cap=24),
}


# Where repeaters have many neighbours, it matters that a map lists only 24 of them
SHAPES = {"hubs": HUBS, "dense": dict(neighbours=25, repeaters=80, map_cap=24), "sparse": dict(neighbours=4, repeaters=80)}
# People who write to each other now and then all day, so most of the time a route is known, which may have become a bad one
CONTACTS = dict(direct_rate=.6, active_pairs=12, hours=5)
WHERE = {"anywhere": {}, "hubs first": dict(upgrade_order=1), "hubs last": dict(upgrade_order=-1), "one side": dict(layout=1), "two quarters": dict(layout=2)}

# Networks of different sizes with the same density, and the same traffic from each person. Most pairs and most requests are local. What lies
# within 10 times the usual range of a link counts as local. Neighbour maps list at most 24 repeaters.
LARGE = dict(neighbours=5, terrain=6, aspect=2, local_radius=10, near_pairs=.8, near_requests=.9, ideal=0, hours=1)
ALL_PARTS = dict(FOUR_PARTS["4 packets"], map_cap=24)
REGIONS = dict(radius=15, radius_all=1)                        # nobody's floods go further than this, as if everybody used a region of their own
NEAR_FIRST = dict(near_first=10)                               # private messages and requests look for the other end nearby first
# The busier the channel, the shorter the distance from which a repeater passes floods on, but never less than 'local'
BY_DISTANCE = dict(budget=2, budget_from=.05, budget_to=.2, far_from=10)
# What the proposal recommends. Every repeater measures for how much of the last minute the channel was in use. The number of repeaters that a flood may
# have crossed is 1.8 divided by that: 18 at 10%, 3 at 60%, 2 at 90%, and at least 1. Requests may have crossed twice as many, private messages and
# their answers three times, and repeaters' adverts a quarter. See frontier.py for how this was chosen
AUTOMATIC = dict(steer=1, steer_power=1, steer_full=1, far_hops=3, steer_to=.6, reach_most=100, reach_adverts=.25, reach_requests=2, reach_private=3)
# The best rule found that goes by distance. It needs positions in packets
BY_POSITION = dict(steer=2, steer_power=3, steer_full=1, steer_to=.6, reach_count=50, near_auto=1, reach_most=100, reach_adverts=.25, reach_requests=8, reach_private=8)
# Whoever starts a flood sends the same packet again if no repeater is heard passing it on, and so do repeaters that got it straight from there
BETTER_START = dict(first_hop=2, second_hop=1)
# ... in companions only, while all repeaters have today's firmware
COMPANIONS = dict(NOTHING, upgraded=0, people_upgraded=1, first_hop=2)
GROWTH = {"today": dict(mode=TODAY), "1 logic": FOUR_PARTS["1 logic"], "2 maps": dict(FOUR_PARTS["2 maps"], map_cap=24), "4 packets": ALL_PARTS,
          "companions": COMPANIONS, "1 + first hop": FOUR_PARTS["1 logic"] | BETTER_START, "all + first hop": ALL_PARTS | BETTER_START,
          "today, regions": dict(REGIONS, mode=TODAY), "companions, regions": COMPANIONS | REGIONS, "all + first hop, regions": ALL_PARTS | BETTER_START | REGIONS,
          "all + first hop, by distance": ALL_PARTS | BETTER_START | NEAR_FIRST | BY_DISTANCE,
          "1 + first hop, automatic": FOUR_PARTS["1 logic"] | BETTER_START | AUTOMATIC, "all + first hop, automatic": ALL_PARTS | BETTER_START | AUTOMATIC,
          "all + first hop, by position": ALL_PARTS | BETTER_START | BY_POSITION}
REMEDIES = {"at most 8 hops": dict(hop_limit=8), "at most 5 hops": dict(hop_limit=5)}


def large(repeaters, level):
    rate = LEVELS[level] * repeaters / 150
    return dict(LARGE, repeaters=repeaters, people=.4 * repeaters, active_pairs=int(repeaters / 25), **traffic(rate)) | dict(direct_rate=.15 * rate, per_person=0)


# Which neighbours to list in a map if there are too many
CROWDED = {"dense, 25": dict(neighbours=25, repeaters=80), "dense, 40": dict(neighbours=40, repeaters=80), "hubs, 10": dict(HUBS, neighbours=10)}
LISTS = {"no limit": {}, "24 strongest": dict(map_cap=24), "48 in two packets": dict(map_cap=48), "24 strongest, total": dict(map_cap=24, map_total=1), "24 in the new order": dict(map_cap=24, map_total=1, map_order=1)}


def experiments():
    """Yields (group, name, how many seeds, options)."""
    # What happens as a network grows, and what helps?
    for level in LEVELS:
        for size, seeds in ((125, 24), (250, 12), (500, 8), (1000, 6 if level == "quiet" else 4)):
            if level == "busy" and size > 250:
                continue
            for name, o in GROWTH.items():
                if level == "quiet" or name not in ("1 logic", "2 maps"):
                    yield "large", f"{size}/{level}/{name}", seeds, large(size, level) | o
            if size == 1000:
                for name, o in REMEDIES.items():
                    yield "large", f"{size}/{level}/all + first hop, {name}", seeds, large(size, level) | ALL_PARTS | BETTER_START | o
                yield "large", f"{size}/{level}/all + first hop, automatic, half", seeds, large(size, level) | GROWTH["all + first hop, automatic"] | dict(upgraded=.5)
    # The same, but the area stays the same while more and more repeaters and people move in. 'Local' is always the distance that has as many repeaters in it
    for level, all_seeds in (("quiet", (16, 12, 6, 4)), ("medium", (8, 6, 4, 3))):
        for size, seeds in zip((125, 250, 500, 1000), all_seeds):
            for name in ("today", "all + first hop", "all + first hop, by distance", "1 + first hop, automatic", "all + first hop, automatic", "all + first hop, by position"):
                yield "denser", f"{size}/{level}/{name}", seeds, large(size, level) | GROWTH[name] | dict(neighbours=5 * size / 125, local_radius=10 * (125 / size) ** .5, hours=.5)
    # What do the four parts add if floods get a better start?
    for shape, network in SHAPES.items():
        base = dict(network, **traffic(2)) | CONTACTS
        yield "start", f"{shape}/companions", 8, base | COMPANIONS
        for part, o in FOUR_PARTS.items():
            yield "start", f"{shape}/{part}", 8, base | o | BETTER_START | dict(people_upgraded=1)
    for shape, o in {"3 neighbours": dict(neighbours=3), "10 neighbours": dict(neighbours=10), "even, 5": dict(terrain=1), "even, 10": dict(terrain=1, neighbours=10)}.items():
        for name in ("today", "all + first hop", "all + first hop, automatic"):
            far = 10 * (5 / o.get("neighbours", 5)) ** .5 * 10 ** (2 * (o.get("terrain", 6) - 6) / 35)     # a circle with as many repeaters as in the others
            yield "shapes", f"{shape}/{name}", 3, large(1000, "quiet") | GROWTH[name] | o | dict(local_radius=far)
    for name, network in CROWDED.items():
        base = dict(network, hours=3, **traffic(2)) | dict(direct_rate=1)
        yield "lists", f"{name}/today", 6, dict(base, mode=TODAY)
        for kind, o in LISTS.items():
            yield "lists", f"{name}/{kind}", 6, base | FOUR_PARTS["2 maps"] | o
        for kind in ("no limit", "24 strongest", "24 in the new order"):
            yield "lists", f"{name}/{kind}, half", 6, base | FOUR_PARTS["2 maps"] | LISTS[kind] | dict(upgraded=.5)
    # Old and new repeaters side by side, with private messages between people who all have new firmware
    for shape, network in SHAPES.items():
        base = dict(network, **traffic(2)) | CONTACTS
        yield "mixed", f"{shape}/today", 8, dict(base, mode=TODAY)
        for part, o in FOUR_PARTS.items():
            for share in (.5, 1):
                yield "mixed", f"{shape}/{share:g}/{part}", 8, base | o | dict(upgraded=share, people_upgraded=1)
        for part in ("2 maps", "3 messages", "4 packets"):
            for share in (.25, .75, .9):
                yield "mixed", f"{shape}/{share:g}/{part}", 8, base | FOUR_PARTS[part] | dict(upgraded=share, people_upgraded=1)
        for share in (.25, .5, .75):
            yield "mixed", f"{shape}/{share:g}/draft 10", 8, base | AS_BUILT | dict(upgraded=share, people_upgraded=1)
    for shape in ("hubs", "sparse"):
        base = dict(SHAPES[shape], **traffic(2)) | CONTACTS
        yield "where", f"{shape}/today", 8, dict(base, mode=TODAY)
        for share in (.25, .5):
            for where, o in WHERE.items():
                if where != "two quarters" or share == .5:
                    for part in ("3 messages", "4 packets"):
                        yield "where", f"{shape}/{share:g}/{where}/{part}", 8, base | FOUR_PARTS[part] | dict(upgraded=share, people_upgraded=1) | o
    # The results that the proposal shows
    for level, rate in LEVELS.items():
        for kind, o in {"today": dict(mode=TODAY), "chance": dict(mode=TODAY, salt=7), "stage 1": AS_BUILT, "native": AS_BUILT_NATIVE, "v2": FOUR_PARTS["4 packets"]}.items():
            yield "final", f"{level}/{kind}", 12, dict(HUBS, hours=6, **traffic(rate)) | o
    for name, network in VARIED.items():
        for kind, o in {"today": dict(mode=TODAY), "stage 1": AS_BUILT}.items():
            yield "vary", f"{name}/{kind}", 8, dict(HUBS, hours=4, **traffic(2)) | o | network
    yield "update", "0%/today", 8, dict(HUBS, hours=4, **traffic(2), mode=TODAY)
    for name, o in {"25%": dict(upgraded=.25), "25%, hubs first": dict(upgraded=.25, upgrade_order=1), "50%": dict(upgraded=.5), "75%": dict(upgraded=.75),
                    "100%": {}, "repeaters only": dict(people_upgraded=0), "people only": dict(upgraded=0, people_upgraded=1)}.items():
        yield "update", name, 8, dict(HUBS, hours=4, **traffic(2)) | (AS_BUILT if name == "100%" else AS_BUILT_MIXED) | o
    for name, o in ALONE.items():
        yield "alone", name, 8, dict(HUBS, hours=4, **traffic(2)) | NOTHING | o
    for event, o in {"vanish": dict(fail_share=.15, event_at=7200), "move": dict(move_share=.5, event_at=7200)}.items():
        for kind, more in {"today": dict(mode=TODAY), "stage 1": AS_BUILT, "native": AS_BUILT_NATIVE, "v2": FOUR_PARTS["4 packets"]}.items():
            yield "change", f"{event}/{kind}", 12, dict(HUBS, hours=3, **traffic(2)) | dict(direct_rate=1) | more | o
    for level in ("medium", "busy"):
        for name, o in {"today": dict(mode=TODAY), "as built": AS_BUILT, "growing back-off": AS_BUILT | dict(backoff=1), "never on top of others": AS_BUILT | dict(backoff=2),
                        "groups wait longer when busy": AS_BUILT | dict(group_stretch=2), "half the turn for private floods": AS_BUILT | dict(urgent_turn=.5),
                        "requests behind private messages": AS_BUILT | dict(requests_later=1), "timers that ignore the load": AS_BUILT | dict(load_timers=0)}.items():
            yield "tried", f"{level}/{name}", 8, dict(HUBS, hours=4, **traffic(LEVELS[level])) | o
    # Everything below led up to it
    for name, network in NETWORKS.items():
        yield "hubs", f"{name}/today", 6, dict(network, mode=TODAY, per_person=1)
        yield "hubs", f"{name}/chance", 6, dict(network, mode=TODAY, per_person=1, salt=7)      # today again, with other random events
        yield "hubs", f"{name}/prototype", 6, dict(network, **CURRENT, per_person=1)
        yield "hubs", f"{name}/revised", 6, dict(network, **REVISED, per_person=1)
        yield "hubs", f"{name}/in turn", 6, dict(network, **IN_TURN, per_person=1)
    # Does it pay to leave out relays? What do collisions cost? And do more repeaters in the same area help?
    quiet = dict(group_rate=.1, direct_rate=.1, hours=8)
    for name, network in {"hubs 0.1": dict(HUBS, **quiet), "even8 0.1": dict(neighbours=8, **quiet), "hubs 0.5": dict(HUBS, group_rate=.5), "hubs 2": dict(HUBS, group_rate=2),
                          "hubs 5": dict(HUBS, group_rate=5), "even25 5": dict(neighbours=25, group_rate=5), "75 repeaters": dict(HUBS, group_rate=2, repeaters=75, neighbours=2.5),
                          "300 repeaters": dict(HUBS, group_rate=2, repeaters=300, neighbours=10)}.items():
        for kind, o in {"today": dict(mode=TODAY), "harmless": dict(mode=TODAY, capture=-200), "revised": REVISED, "relay all": RELAY_ALL}.items():
            if kind != "harmless" or name in ("hubs 0.1", "even8 0.1", "hubs 2", "hubs 5", "even25 5"):
                yield "airtime", f"{name}/{kind}", 4, dict(network, relock=.7, per_person=1) | o
    for name, o in {"6 dB": dict(capture=6), "1 dB": dict(capture=1), "15% of the preamble": dict(relock=.15)}.items():
        yield "airtime", f"{name}/today", 4, dict(HUBS, group_rate=2, relock=.7, mode=TODAY, per_person=1) | o
        yield "airtime", f"{name}/revised", 4, dict(HUBS, group_rate=2, relock=.7, per_person=1) | REVISED | o
    for share in (.25, .5):
        yield "hubs", f"hubs, medium/prototype on {share}", 6, dict(HUBS, group_rate=2, upgraded=share, **CURRENT, per_person=1)
        yield "hubs", f"hubs, medium/revised on {share}", 6, dict(HUBS, group_rate=2, upgraded=share, **REVISED, per_person=1)
        yield "hubs", f"hubs, medium/in turn on {share}", 6, dict(HUBS, group_rate=2, upgraded=share, **IN_TURN, per_person=1)
    for name in ("hubs, quiet", "hubs, medium", "hubs, bursts", "even 25"):
        for kind, o in {"today": dict(mode=TODAY), "chance": dict(mode=TODAY, salt=7), "in turn": IN_TURN, "home repeater": HOME_REPEATER, "everybody": dict(IN_TURN, regard_others=999)}.items():
            yield "guard", f"{name}/{kind}", 6, dict(NETWORKS[name], **o, per_person=1)
    # The recommended design on networks that were used for nothing else
    medium = dict(HUBS, group_rate=2)
    cases = {"hubs, very quiet": dict(HUBS, group_rate=.1, direct_rate=.1, hours=8), **{k: v for k, v in NETWORKS.items()},
             "75 repeaters": dict(medium, repeaters=75, neighbours=2.5), "300 repeaters": dict(medium, repeaters=300, neighbours=10),
             "SF8, CR8": dict(medium, sf=8, cr=8), "loud": dict(medium, strong_share=.25, strong_gain=8),
             "vanish": dict(medium, fail_share=.15, event_at=7200, direct_rate=2), "move": dict(medium, move_share=.5, event_at=7200, direct_rate=2)}
    for name, network in cases.items():
        yield "best", f"{name}/today", 6, dict(network, mode=TODAY, per_person=1)
        yield "best", f"{name}/recommended", 6, dict(network, **RECOMMENDED, per_person=1)
        if name in ("hubs, quiet", "hubs, medium", "hubs, busy", "even 8", "even 25", "vanish", "move"):
            yield "best", f"{name}/native", 6, dict(network, **NATIVE, per_person=1)
        if name in ("hubs, quiet", "hubs, medium", "hubs, busy", "hubs, bursts", "even 4"):
            yield "best", f"{name}/chance", 6, dict(network, mode=TODAY, per_person=1, salt=7)
        if name == "hubs, medium":
            for kind, o in {"25%": dict(upgraded=.25), "50%": dict(upgraded=.5), "75%": dict(upgraded=.75), "25%, hubs first": dict(upgraded=.25, upgrade_order=1),
                            "repeaters only": dict(people_upgraded=0), "people only": dict(upgraded=0, people_upgraded=1),
                            "1-byte IDs": dict(short_ids=1)}.items():
                yield "best", f"{name}/{kind}", 6, dict(network, **RECOMMENDED, per_person=1) | o
    yield "best", "hubs, medium/today, December rules", 6, dict(medium, mode=TODAY, policy=1, per_person=1)
    for share in (.2, .4, .6, .8, .9, .95):
        yield "best", f"hubs, medium/native, {share} ready", 6, dict(medium, **NATIVE, native_ready=share, per_person=1)
    # How long to wait before relaying (IN_TURN was chosen from these)
    for name, network in {"hubs 0.5": dict(HUBS, group_rate=.5), "hubs 3": dict(HUBS, group_rate=3), "even25 5": dict(neighbours=25, group_rate=5)}.items():
        yield "window", f"{name}/today", 4, dict(network, mode=TODAY, per_person=1)
        for kind, o in {"fixed 1": dict(window_min=1, window_each=0), "fixed 2.5": dict(window_min=2.5, window_each=0), "fixed 10": dict(window_min=10, window_each=0),
                        "by neighbours": dict(hubs_first=0), "hubs first": {}, "in turn": IN_TURN}.items():
            yield "window", f"{name}/{kind}", 4, dict(network, per_person=1) | REVISED | o
    for n in (SPARSE, DENSE):
        for rate in (.5, 2, 5, 10):
            for mode in (TODAY, STAGE1, V2):
                yield "load", f"{n}/{rate}/{mode}", 10, dict(neighbours=n, group_rate=rate, mode=mode)
        for share in (.1, .25, .5, .75):
            yield "mix", f"{n}/{share}", 10, dict(neighbours=n, group_rate=5, mode=STAGE1, upgraded=share)
        for mode in (TODAY, STAGE1, V2):
            yield "fail", f"{n}/{mode}", 14, dict(neighbours=n, mode=mode, fail_share=.15, event_at=7200, direct_rate=2)
            yield "move", f"{n}/{mode}", 14, dict(neighbours=n, mode=mode, move_share=.5, event_at=7200, direct_rate=2)
        yield "timer", f"{n}", 12, dict(neighbours=n, mode=TODAY, max_attempts=1, no_routes=1, group_rate=0, direct_rate=.6)
        for tenth in range(1, 11):
            yield "native", f"{n}/{tenth * 10}", 7, dict(neighbours=n, mode=V2, native_ready=tenth / 10 if tenth < 10 else 1, direct_rate=0, group_rate=1)
        for part, on in PARTS.items():
            yield "parts", f"{n}/{part}", 8, dict(dict(OFF, **on), neighbours=n, group_rate=5, mode=STAGE1)
        for rate in (2, 5):
            for mode in (TODAY, STAGE1, V2):
                yield "policy", f"{n}/{rate}/{mode}", 10, dict(neighbours=n, group_rate=rate, mode=mode, policy=1)
            yield "patches", f"{n}/{rate}/long flood timer only", 10, dict(neighbours=n, group_rate=rate, mode=TODAY, policy=1, long_flood_timer=1)
            yield "patches", f"{n}/{rate}/0001+0002", 10, dict(PATCHES, neighbours=n, group_rate=rate, mode=STAGE1, policy=1)
            yield "patches", f"{n}/{rate}/0001+0002+cad", 10, dict(PATCHES, neighbours=n, group_rate=rate, mode=STAGE1, policy=1, sense=1)
            yield "patches", f"{n}/{rate}/0001+0002 on half", 10, dict(PATCHES, neighbours=n, group_rate=rate, mode=STAGE1, policy=1, upgraded=.5)
        for step, more in STEPS.items():
            if step.startswith("pr2670"):
                yield "prototype", f"{n}/fail/{step}", 10, dict(dict(PROTOTYPE, **more), neighbours=n, mode=STAGE1, fail_share=.15, event_at=7200, direct_rate=2)
            yield "prototype", f"{n}/{step}", 10, dict(dict(PROTOTYPE, **more), neighbours=n, group_rate=5, mode=STAGE1)
        # people who depend on one repeater, their own, which may stand high up and hear many others
        final = dict(PROTOTYPE, timers=1, load_timers=1, detour=1, group_max_age=6, pr2670_waits=1)
        for name, o in {"today": dict(mode=TODAY), "nothing special": dict(final, mode=STAGE1), "relays all": dict(final, mode=STAGE1, home_copy=1),
                        "quiet copy": dict(final, mode=STAGE1, home_copy=2), "quiet copy from all": dict(final, mode=STAGE1, home_copy=3)}.items():
            for share in (0, .15, .5):
                yield "homes", f"{n}/{share}/{name}", 8, dict(o, neighbours=n, group_rate=5, homes=share)
    for name, change in ASSUMPTIONS.items():
        for mode in (TODAY, STAGE1, V2):
            yield "assumptions", f"{name}/{mode}", 6, dict(dict(neighbours=SPARSE, group_rate=5, mode=mode), **change)


def key(options):
    """The options as the simulator reads them, always in the same order. Also identifies a run in results/raw.jsonl.gz."""
    return " ".join(f"{k}={float(v):g}" for k, v in sorted(options.items()))


def load_finished():
    done = {}
    if RAW.exists():
        with gzip.open(RAW, "rt") as f:
            for line in f:
                row = json.loads(line)
                done[row["options"]] = row["result"]
    return done


def run(options):
    out = subprocess.run([str(HERE / ("meshsim_large" if "local_radius" in options else "meshsim"))] + key(options).split(), capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def main():
    wanted = set(sys.argv[1:])
    done = load_finished()
    todo = {}
    for group, _, seeds, options in experiments():
        if not wanted or group in wanted:
            for s in range(seeds):
                o = dict(options, seed=FIRST_SEED.get(group, SEEDS_FROM) + s)
                if key(o) not in done:
                    todo[key(o)] = o
    print(f"{len(done)} runs finished before, {len(todo)} to do")
    RAW.parent.mkdir(exist_ok=True)
    with ThreadPoolExecutor(os.cpu_count()) as pool:
        for i, (k, result) in enumerate(zip(todo, pool.map(run, todo.values())), 1):
            with gzip.open(RAW, "at") as f:        # one complete piece per run, so an interrupted batch loses nothing
                f.write(json.dumps(dict(options=k, result=result), separators=(",", ":")) + "\n")
            if i % 50 == 0:
                print(f"{i} of {len(todo)}", flush=True)


if __name__ == "__main__":
    main()
