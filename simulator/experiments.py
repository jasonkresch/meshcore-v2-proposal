#!/usr/bin/env python3
"""Runs every experiment behind the proposal. Finished runs are kept in results/raw.jsonl.gz and skipped next time.

    python3 experiments.py            # all; about 1,300 runs, roughly an hour on 2 cores if started from nothing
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
# Networks shaped like the one in Belgium, where few repeaters have many links and most have few (see README.md)
HUBS = dict(neighbours=5, terrain=6, repeaters=150)
NETWORKS = {
    "hubs, quiet": dict(HUBS, group_rate=.5), "hubs, medium": dict(HUBS, group_rate=2), "hubs, busy": dict(HUBS, group_rate=5),
    "hubs, homes": dict(HUBS, group_rate=2, homes=.15), "hubs, bursts": dict(HUBS, group_rate=2, poisson=1, chat=.7),
    "even 4": dict(neighbours=4, group_rate=1), "even 8": dict(neighbours=8, group_rate=5), "even 25": dict(neighbours=25, group_rate=5),
}
RELAY_ALL = dict(REVISED, cancel=0, cover=0, cover_any=0, thin=0, group_max_age=1e9)     # the same, but nobody leaves out a relay
FIRST_SEED = {"hubs": 301, "airtime": 301, "guard": 401, "best": 501}               # REVISED was tuned on 101 to 104


def experiments():
    """Yields (group, name, how many seeds, options)."""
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
    out = subprocess.run([str(HERE / "meshsim")] + key(options).split(), capture_output=True, text=True, check=True).stdout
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
