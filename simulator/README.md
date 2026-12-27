# Simulator

`meshsim.c` models a LoRa mesh that runs today's MeshCore firmware, the stage 1 fixes, or version 2. A simulated hour takes a second or two.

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

All runs are in `results/`. The settings of stage 1 and version 2 were tuned on other random networks than the ones reported here, so the results aren't flattered by that.

`switching.c` is a second, much smaller model. It asks whether the [rules for switching an area over](../docs/stage-2.md#when-an-area-switches-over) can work at all, given how few adverts a node hears.

## What the model covers

- **Network.** 80 repeaters and 60 people at random places. "Sparse" means about 8 neighbours per repeater and "dense" about 25. At the start, everybody can reach everybody. People write to each other in 30 fixed pairs, one direct message a minute in total, on top of the group messages.
- **Radio.** Airtime follows the Semtech formula, for SF8, 62.5 kHz and coding rate 4/5 unless set otherwise. The signal falls by 35 dB for every tenfold distance, with 6 dB of random variation between links. It also varies by 2.5 dB from packet to packet and drifts by 3 dB over minutes. People's radios have 3 dB less than repeaters. A packet survives a collision if it is 3 dB stronger than everything else, and a node can't hear while it sends.
- **Lopsided links.** Every place has its own noise level, so the two directions of a link differ by about 2 dB on average, and by more than 5 dB on one link in 20. In one variation (`loud`), a quarter of the repeaters also transmit 8 dB louder than the rest.
- **Today's firmware.** Delays, timers, busy-channel rules, 1-byte IDs, queue size and duplicate handling are taken from the v1.19 source.
- **Senders.** Up to 4 tries, of which the last is a flood (`policy=0`, from the FAQ). With `policy=1`, from `docs/agents/sending_packets.md`, a sender makes 4 tries on a known route and then floods once, or floods at most twice if it has no route.
- **Hubs.** With `terrain`, some repeaters stand much better than others, which gives a few hubs and many repeaters with few links, [as in real networks](../docs/real-networks.md). With `per_person=1`, the output shows how each person fares, and `salt` repeats a network with other random events.
- **The recommended design** is `RECOMMENDED` in `experiments.py`: taking turns (`useful_first`, `window_each`, `extend`), leaving out relays by neighbour (`cover`), and home repeaters (`regard`). `NATIVE` adds native version 2.
- **While only some have updated:** `upgraded`, `people_upgraded`, and `upgrade_order` for the best-connected repeaters first.
- **People who hear only one repeater** (`homes`), bursts of answers (`poisson`, `chat`), and 1-byte IDs in paths (`short_ids`).
- **Neighbour maps.** They are sent as real packets, and a repeater only uses what it has been told.

## What it leaves out

- Requests, logins and telemetry, which together with adverts make up more than half of the airtime in two real networks.
- Adverts, duty-cycle limits, regions, real terrain, battery use, and other networks on the same frequency.
- What the phone apps really do, since that isn't in the firmware source.
- The limit of 160 entries in the firmware's list of packets it has seen.
- Links that stay bad for hours. This one probably makes the results look better than they would be in the field.

## Can you trust it?

Up to a point. The airtime formula gives 56.58 ms for the usual reference case (SF7, 125 kHz, 20 bytes), as published. The ranking of today's firmware, stage 1 and version 2 stays the same when the assumptions change; see the `assumptions` rows in `results/summary.csv`. Hop retries help in the model as they did in [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670)'s hardware test, where they raised delivery over weak links from 81 to 96 out of 100, though the model is more optimistic than that test.

**It has been wrong once already.** Evenly spread networks hid that the first design of stage 1 does harm around hubs. Neighbour counts from real networks brought that to light, and [real links and real traffic](../docs/real-networks.md#what-would-make-this-solid) would help more than anything else.
