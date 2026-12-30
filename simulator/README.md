# Simulator

This folder contains the simulator that produced the results of the proposal. It is written for people who want to check the results, or run their own experiments.

The program `meshsim.c` models a LoRa mesh network. The nodes run the current MeshCore firmware, the changes of parts 1 and 2, or version 2. (The source code calls parts 1 and 2 "stage 1", the name that earlier drafts used.) A simulated hour takes about two seconds.

```
make
./meshsim mode=0 neighbours=8 group_rate=5 seed=1      # mode: 0 current firmware, 1 parts 1 and 2, 2 version 2
```

The program prints JSON. The options are listed at the top of the source file. To repeat the experiments behind the proposal:

```
python3 experiments.py      # skips runs that are already in results/raw.jsonl.gz
python3 summarise.py        # writes results/summary.csv
python3 tables.py           # fills in the result tables in the Markdown files
python3 figures.py          # draws docs/figures; needs matplotlib
python3 ../proposal/source/build.py     # builds the PDF; needs playwright and Chrome
```

Everything is in this repository. Every run is in [`results/raw.jsonl.gz`](results/raw.jsonl.gz), as one line of JSON with its options. The averages are in [`results/summary.csv`](results/summary.csv), and the charts are in [`docs/figures`](../docs/figures). The settings of parts 1 and 2 and of version 2 were tuned on other random networks than the ones reported, so the reported results aren't flattered by the tuning.

<!-- table: totals -->
| Simulated so far |  |
|---|---:|
| Runs | 7,544 |
| Hours of network time | 21,544 |
| Messages followed from sender to recipients | 5.8 million |
<!-- end -->

## The groups of experiments

The experiments in `experiments.py` are organized in groups. These groups matter for the proposal:

- `mixed`: each part of the proposal, on three kinds of network, with 25% to 100% of the repeaters updated.
- `where`: repeaters updated at random, the best-connected ones first or last, or in one area only.
- `final`: three levels of traffic.
- `vary`: other networks and other habits of use.
- `update`: repeaters and people updated together.
- `alone`: each change by itself.
- `change`: what happens after repeaters fail or people move.

The other groups led up to these.

Four newer groups are described in [Large networks](../docs/large-networks.md):

- `large`: 125 to 1,000 repeaters.
- `shapes`: other kinds of networks with 1,000 repeaters.
- `start`: senders that send a flood again if nobody relays it (flood resend).
- `lists`: neighbor lists with a limit of 24 entries.

[`frontier.py`](frontier.py) compares flood limits by what gets lost. These groups use `meshsim_large`, which is the same program with room for 1,500 nodes. It leaves out signals that are more than 25 dB too weak to be received.

## What the model covers

- **Network.** In the results of the proposal, 150 repeaters and 60 people at random places. The older groups have 80 repeaters. At the start, everybody can reach everybody. People write to each other in 30 fixed pairs.
- **Traffic.** Group messages, private messages with their receipts and returned routes, adverts, and requests to repeaters with their answers (logins, status, telemetry). In the groups listed above, all of these have the proportions that [two public analyzers show](../docs/real-networks.md#what-real-networks-look-like). The older groups only have group messages and private messages.
- **Radio.** The airtime follows the Semtech formula, for SF8, 62.5 kHz and coding rate 4/5, unless set otherwise. The signal falls by 35 dB for every tenfold increase in distance, with 6 dB of random variation between links. It also varies by 2.5 dB from packet to packet, and drifts by 3 dB over minutes. People's radios transmit 3 dB less than repeaters. A packet survives a collision if it is 3 dB stronger than everything else together. A node can't receive while it transmits.
- **Links that differ by direction.** Every place has its own noise level, so the two directions of a link differ by about 2 dB on average, and by more than 5 dB on one link in 20. In one variation (`loud`), a quarter of the repeaters also transmit 8 dB louder than the others.
- **The current firmware.** Delays, timeouts, the rules for a busy channel, 1-byte IDs, the queue size and the handling of duplicates are taken from the v1.19 source code.
- **Senders.** With `policy=0`, a sender makes up to 4 attempts, and the last one is a flood. This follows MeshCore's FAQ. With `policy=1`, which follows `docs/agents/sending_packets.md`, a sender makes 4 attempts on a known route and then floods once, or floods at most twice if it has no route.
- **Hubs.** With `terrain`, some repeaters stand in much better places than others. This gives a few hubs and many repeaters with few links, [as in real networks](../docs/real-networks.md). The best-connected repeaters have about 22 neighbors, and a typical one has 3. With `per_person=1`, the output shows the results for each person. `salt` repeats a network with different random events.
- **The recommended design** is `AS_BUILT` in `experiments.py`. It follows the prototype firmware, and it only uses what a repeater can know: relay order (`useful_first`, `window_each`, `extend`), leaving out relays by neighbor (`cover`), home repeaters (`regard`), and the roll call. `RECOMMENDED` is the design before the firmware was written. `AS_BUILT_NATIVE` sends all packets as native version 2 packets, with all repeaters updated. The design has changed since then: only private messages may be native. So the results of `AS_BUILT_NATIVE` are an upper limit that no real network will reach, and they are not shown any more.
- **The four parts** are `FOUR_PARTS` in `experiments.py`. `mixed=1` is part 3: private messages between people with new firmware are wrapped version 2 messages, and everybody else uses version 1. `native_floods=3` is part 4, with the [rules of the prototype](../docs/stage-2.md#when-to-use-native-packets). Native packets are only forwarded by updated repeaters, and each sender learns for each contact whether they arrive. `layout` puts the updated repeaters on one side of the area, or in two opposite quarters.
- **Networks in which only some nodes have been updated:** `upgraded`, `people_upgraded`, and `upgrade_order` for updating the best-connected repeaters first.
- **Other variations:** people who hear only one repeater (`homes`), bursts of answers (`poisson`, `chat`), and 1-byte IDs in paths (`short_ids`).
- **Neighbor maps.** They are sent as real packets, and a repeater only uses what it has been told. In the older groups, a map lists all neighbors, even if there are more than the 24 that fit in the packet. `map_cap=24` applies the limit.

## Airtime efficiency

How good is good enough? "Less airtime than today" doesn't answer this, because a network that delivers less also uses less airtime. So the simulator also works out what a perfect planner would need. The perfect planner knows every link, picks the fewest repeaters that reach everybody, never causes a collision, and never has to send anything twice. Only what was really delivered counts. If a group message reached 80% of the people, the planner gets 80% of the airtime that it would need to reach all of them.

**Airtime efficiency** is this ideal airtime, divided by the airtime that was actually used. At 100%, no transmission would be wasted. No real network gets near that. Repeaters don't know everything, a lost packet has to be sent again, and neighbor maps, adverts and receipts also take airtime. The ideal includes the adverts, requests and receipts that arrived, but not the maps.

The measure says nothing about the size of headers and encryption, because the planner uses the same packets.

## What the model leaves out

- Duty-cycle limits, regions, real terrain, battery use, and other networks on the same frequency.
- What the phone apps really do, because that isn't in the firmware source code.
- The limit of 160 entries in the firmware's list of packets that it has seen.
- Links that stay poor for hours. Leaving these out probably makes the results look better than they would be in the field.

## Other simulators

There are several simulators for MeshCore, and in some ways they are better than this one:

- [MeshBench](https://github.com/MeshBench/meshbench), [MCSim](https://github.com/Brent-A/mcsim) and [meshcore_simv2](https://github.com/stachuman/meshcore_simv2) run MeshCore's **real firmware**, over real terrain. MeshBench can even model the radio waves themselves. This simulator has its own model of the firmware's rules.
- The author of meshcore_simv2 also searched for better delays, with [2,304 runs](https://github.com/meshcore-dev/MeshCore/discussions/2053) on one network of 185 repeaters. With the default settings, 46% of the group messages and 38% of the private messages arrived. That is a different network with different traffic, but the picture is the same as here: the current firmware loses many messages once a network is busy.
- For Meshtastic, there is [Meshtasticator](https://github.com/GUVWAF/Meshtasticator).

This simulator is small and fast, so that whole designs can be compared on hundreds of random networks for hours, person by person. **Running the prototype firmware in one of the other simulators is the best check that is possible without radios.** This hasn't been done yet.

## Can you trust it?

Up to a point:

- The airtime formula gives 56.58 ms for the usual reference case (SF7, 125 kHz, 20 bytes), which matches the published value.
- The ranking of the current firmware, parts 1 and 2, and version 2 stays the same when the assumptions about fading, noise, collisions or channel sensing change. See the `assumptions` rows in `results/summary.csv`.
- Hop retries help in the model, as they did in the hardware test of [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670), where they raised delivery over weak links from 81 to 96 messages out of 100. The model is more optimistic than that test.

**The model has been wrong three times already:**

1. Evenly spread networks hid that the first design of parts 1 and 2 did harm around hubs. Numbers of neighbors from real networks brought this to light.
2. Up to draft 7, only group messages and private messages were simulated. With all of the traffic, group messages gain less than those drafts said, and private messages and requests gain more.
3. Up to draft 10, networks in which only some repeaters had been updated were simulated only with hubs. This hid that updated repeaters among repeaters with older firmware made [dense networks slower than today](../docs/real-networks.md#step-7-old-and-new-repeaters-side-by-side).

[Real links](../docs/real-networks.md#what-would-make-this-solid) would help more than anything else.
