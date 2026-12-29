# Simulator

`meshsim.c` models a LoRa mesh that runs today's MeshCore firmware, the changes of parts 1 and 2 (called stage 1 in the code), or version 2. A simulated hour takes about two seconds.

```
make
./meshsim mode=0 neighbours=8 group_rate=5 seed=1      # mode: 0 today, 1 stage 1, 2 version 2
```

It prints JSON. The options are listed at the top of the source. To repeat the experiments behind the proposal:

```
python3 experiments.py      # skips runs that are already in results/raw.jsonl.gz
python3 summarise.py        # writes results/summary.csv
python3 tables.py           # fills in the result tables in the Markdown files
python3 figures.py          # draws docs/figures; needs matplotlib
python3 ../proposal/source/build.py     # builds the PDF; needs playwright and Chrome
```

Everything is in this repository: every run in [`results/raw.jsonl.gz`](results/raw.jsonl.gz) (one line of JSON each, with its options), the averages in [`results/summary.csv`](results/summary.csv), and the charts in [`docs/figures`](../docs/figures). The settings of stage 1 and version 2 were tuned on other random networks than the ones reported, so the results aren't flattered by that.

<!-- table: totals -->
| Simulated so far |  |
|---|---:|
| Runs | 7,544 |
| Hours of network time | 21,544 |
| Messages followed from sender to recipients | 5.8 million |
<!-- end -->

The groups in `experiments.py` that matter for the proposal are `mixed` (each part of the proposal, on three kinds of networks, with 25 to 100% of the repeaters updated), `where` (updated at random, the best-connected ones first or last, or in one area only), `final` (three levels of traffic), `vary` (other networks and habits), `update` (repeaters and people updated together), `alone` (each change by itself) and `change` (after repeaters vanish or people move). The others led up to them.

Four newer groups are described in [Large networks](../docs/large-networks.md): `large` (125 to 1,000 repeaters), `shapes` (other networks of 1,000), `start` (senders that repeat a flood if nobody passes it on) and `lists` (neighbour lists with a limit). [`frontier.py`](frontier.py) compares limits for floods by what gets lost. These use `meshsim_large`, the same program with room for 1,500 nodes. It leaves out signals that are more than 25 dB too weak to be received.

## What the model covers

- **Network.** 150 repeaters and 60 people at random places in the results of the proposal, 80 repeaters in the older groups. At the start, everybody can reach everybody. People write to each other in 30 fixed pairs.
- **Traffic.** Group messages, private messages with their receipts and returned routes, adverts, and requests to repeaters with their answers (logins, status, telemetry). In the groups named above, all of these have the proportions that [two public analyzers show](../docs/real-networks.md#what-real-networks-look-like). The older groups only have group and private messages.
- **Radio.** Airtime follows the Semtech formula, for SF8, 62.5 kHz and coding rate 4/5 unless set otherwise. The signal falls by 35 dB for every tenfold distance, with 6 dB of random variation between links. It also varies by 2.5 dB from packet to packet and drifts by 3 dB over minutes. People's radios have 3 dB less than repeaters. A packet survives a collision if it is 3 dB stronger than everything else, and a node can't hear while it sends.
- **Lopsided links.** Every place has its own noise level, so the two directions of a link differ by about 2 dB on average, and by more than 5 dB on one link in 20. In one variation (`loud`), a quarter of the repeaters also transmit 8 dB louder than the rest.
- **Today's firmware.** Delays, timers, busy-channel rules, 1-byte IDs, queue size and duplicate handling are taken from the v1.19 source.
- **Senders.** Up to 4 tries, of which the last is a flood (`policy=0`, from the FAQ). With `policy=1`, from `docs/agents/sending_packets.md`, a sender makes 4 tries on a known route and then floods once, or floods at most twice if it has no route.
- **Hubs.** With `terrain`, some repeaters stand much better than others, which gives a few hubs and many repeaters with few links, [as in real networks](../docs/real-networks.md). The best-connected ones have about 22 neighbours and a typical one 3. With `per_person=1`, the output shows how each person fares, and `salt` repeats a network with other random events.
- **The recommended design** is `AS_BUILT` in `experiments.py`, which follows the prototype firmware and only uses what a repeater can know: taking turns (`useful_first`, `window_each`, `extend`), leaving out relays by neighbour (`cover`), home repeaters (`regard`) and the roll call. `AS_BUILT_NATIVE` sends all packets as native version 2, with all repeaters updated. The design has since changed: only private messages may be native. So its results are an upper limit that no real network will reach. They are not shown any more. `RECOMMENDED` is the design before the firmware was written.
- **The four parts** are `FOUR_PARTS` in `experiments.py`. `mixed=1` is part 3: private messages between people with new firmware are version 2 messages inside version 1 packets, and everybody else uses version 1. `native_floods=3` is part 4, with the [rules of the prototype](../docs/stage-2.md#when-to-use-native-packets): native packets are only passed on by updated repeaters, and each sender learns for each contact whether they arrive. `layout` puts the updated repeaters on one side of the area, or in two opposite quarters.
- **While only some have updated:** `upgraded`, `people_upgraded`, and `upgrade_order` for the best-connected repeaters first.
- **People who hear only one repeater** (`homes`), bursts of answers (`poisson`, `chat`), and 1-byte IDs in paths (`short_ids`).
- **Neighbour maps.** They are sent as real packets, and a repeater only uses what it has been told. In the older groups, though, a map tells about all neighbours, even if there are more than the 24 that fit. `map_cap=24` applies the limit.

## Airtime efficiency

How good is good enough? "Less airtime than today" doesn't say, because a network that delivers less also uses less. So the simulator also works out what an all-knowing planner would need: one who knows every link, picks the fewest repeaters that reach everybody, never collides, and never has to send anything twice. Only what was really delivered counts. If a group message reached 80% of the people, the planner gets 80% of the airtime for reaching all of them.

*Airtime efficiency* is that ideal airtime, divided by the airtime that was really used. At 100%, no transmission would be wasted. No real network gets near that: repeaters don't know everything, a lost packet has to be sent again, and neighbour maps, adverts and receipts for reliability take airtime too. The ideal includes adverts, requests and receipts that arrived, but not the maps.

It says nothing about the size of headers and encryption, because the planner uses the same packets.

## What it leaves out

- Duty-cycle limits, regions, real terrain, battery use, and other networks on the same frequency.
- What the phone apps really do, since that isn't in the firmware source.
- The limit of 160 entries in the firmware's list of packets it has seen.
- Links that stay bad for hours. This one probably makes the results look better than they would be in the field.

## Other simulators

There are several for MeshCore, and in some ways they are better than this one:

- [MeshBench](https://github.com/MeshBench/meshbench), [MCSim](https://github.com/Brent-A/mcsim) and [meshcore_simv2](https://github.com/stachuman/meshcore_simv2) run MeshCore's **real firmware**, over real terrain. MeshBench can even model the radio waves themselves. This one has its own model of the firmware's rules.
- The author of meshcore_simv2 also searched for better delays, with [2,304 runs](https://github.com/meshcore-dev/MeshCore/discussions/2053) on one network of 185 repeaters. With default settings, 46% of its group messages and 38% of the private ones arrived. That is a different network with different traffic, but it is the same picture as here: today's firmware loses a lot once a network is busy.
- For Meshtastic, there is [Meshtasticator](https://github.com/GUVWAF/Meshtasticator).

This one is small and fast, so that whole designs can be compared on hundreds of random networks for hours, person by person. **Running the prototype firmware in one of the others is the best check that is possible without radios.** That hasn't been done yet.

## Can you trust it?

Up to a point. The airtime formula gives 56.58 ms for the usual reference case (SF7, 125 kHz, 20 bytes), as published. The ranking of today's firmware, stage 1 and version 2 stays the same when assumptions about fading, noise, collisions or channel sensing change; see the `assumptions` rows in `results/summary.csv`. Hop retries help in the model as they did in [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670)'s hardware test, where they raised delivery over weak links from 81 to 96 out of 100, though the model is more optimistic than that test.

**It has been wrong three times already.** Evenly spread networks hid that the first design of stage 1 does harm around hubs. Neighbour counts from real networks brought that to light. Until draft 7, only group and private messages were simulated. With all of the traffic, group messages gain less than those drafts said, and private messages and requests more. And until draft 10, partly updated networks were simulated only with hubs, which hid that new repeaters among old ones made [dense networks slower than today](../docs/real-networks.md#step-7-old-and-new-repeaters-side-by-side). [Real links](../docs/real-networks.md#what-would-make-this-solid) would help more than anything else.
