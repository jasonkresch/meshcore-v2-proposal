# Simulator

`meshsim.c` models a LoRa mesh running today's MeshCore firmware, the stage 1 fixes, or version 2. One simulated hour takes about a second.

```
make
./meshsim mode=0 neighbours=8 group_rate=5 seed=1      # mode: 0 today, 1 stage 1, 2 version 2
```

It prints JSON. All options are listed at the top of the source. The experiments behind the proposal:

```
python3 experiments.py      # skips runs already in results/raw.jsonl.gz
python3 summarise.py        # writes results/summary.csv
python3 tables.py           # fills the result tables in the Markdown files
python3 figures.py          # draws docs/figures; needs matplotlib
```

`results/` holds all runs. Settings were tuned on other random networks (seeds) than those reported.

## What is modelled

- **Network:** 80 repeaters and 60 people at random places. "Sparse" means about 8 neighbours per repeater, "dense" about 25. Everybody can reach everybody at the start.
- **Radio:** airtime by the Semtech formula, for SF8, 62.5 kHz and coding 4/5 unless set otherwise. Signal falls by 35 dB per tenfold distance, with 6 dB of random variation between links, different noise at each place, 2.5 dB of variation from packet to packet, and 3 dB that drifts over minutes. A packet survives a collision if it is 3 dB stronger than everything else. Nodes cannot hear while they send.
- **Today's firmware:** delays, timers, busy-channel rules, 1-byte IDs, queue size and duplicate handling, from the v1.19 source.
- **Senders:** up to 4 tries, the last one a flood (`policy=0`, from the FAQ), or 4 routed tries and 1 flood, or 2 floods without a route (`policy=1`, from `docs/agents/sending_packets.md`).

## What is not

- Adverts and neighbour maps. The maps would add an estimated 1 to 3% to today's traffic.
- Duty-cycle limits, regions, real terrain, battery use, and other networks on the frequency.
- The phone apps' real behaviour, which is not in the firmware source.
- The 160-entry limit of the duplicate list.
- Links that stay bad for hours. Expect smaller gains in the field.

## Does it make sense?

- The airtime formula gives 56.58 ms for the usual reference case (SF7, 125 kHz, 20 bytes), as published.
- The order of the results does not change when the assumptions do: see the `assumptions` rows in `results/summary.csv`.
- Hop retries help in the model as they did in [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670)'s hardware test, where delivery over weak links rose from 81 to 96 of 100. The model is more optimistic than that test.

Nobody has checked it against a real mesh yet. Traffic and neighbour counts from real repeaters would help most.
