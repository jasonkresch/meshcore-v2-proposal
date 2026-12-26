# Patches

These are five small, separate changes to MeshCore's `dev` branch, made against commit [`61aefad5`](https://github.com/meshcore-dev/MeshCore/commit/61aefad54656615e5579dcf56665e03741a9abdd) of 26 December 2026. Each one applies by itself, or together with the others in any order:

```
cd MeshCore
git checkout 61aefad54656615e5579dcf56665e03741a9abdd
git apply ../meshcore-v2-proposal/patches/0001-cancel-redundant-relays.patch
```

| Patch | Stage | Lines | What it does | Off unless built with |
|---|---|---|---|---|
| 0001 cancel redundant relays | 1 | +73 | Drops a queued relay after 2 or 3 further copies, and waits longer so that there is time to hear them | `-D ADAPTIVE_RELAY` |
| 0002 direct first, thin group floods | 1 | +57 | Sends direct messages before group messages and adverts, and relays fewer group floods as the channel fills | `-D ADAPTIVE_RELAY` |
| 0003 relay newer versions | 2 | +53 -4 | Passes on packets of a newer version unread | `-D RELAY_NEWER_VERSIONS` |
| 0004 advert capability bits | 2 | +22 -3 | Lets a node say what it can do | `-D ADV_CAPABILITIES=...` |
| 0005 reserve v2 carrier marker | 2 | +10 | Changes documentation only | |

Hop retries are missing on purpose, because [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670) and [#2980](https://github.com/meshcore-dev/MeshCore/pull/2980) already cover them.

## What has been tested

The changes in `src/` have been compiled from the real sources and tested on a PC, with a fake radio. To repeat that, run `tests/run.sh <path to a MeshCore clone> patches`.

Firmware with all five patches also builds for the Heltec V3 and the RAK4631, both as a repeater and as a companion radio. You can repeat that with the "Firmware builds" workflow on this repository's Actions tab.

That firmware has not been run yet. The few lines in `examples/simple_repeater` that switch the changes on are not covered by the tests on a PC, so they have only been compiled and read.

There are three known gaps:

- Patch 0001 needs the repeater's neighbour list. Six Ikoka repeater builds don't define `MAX_NEIGHBOURS`, and there it does nothing.
- Patch 0003 has no limit on the airtime that unknown versions may use.
- If 0001 and 0003 are used together, floods of a newer version are passed on, but not cancelled when enough neighbours have relayed them.

## Effect in the simulator

These results use the retry rules from MeshCore's `docs/agents/sending_packets.md`. The simulator follows the patches closely, but it doesn't run their code.

<!-- table: patches -->
| Busy network | Never confirmed | Confirmed in 30 s | Group reach | Airtime |
|---|---:|---:|---:|---:|
| Today's firmware, sparse | 27% | 53% | 82% | 100% |
| Today's firmware, dense | 23% | 63% | 81% | 100% |
| 0001 and 0002, sparse | 14% | 51% | 88% | 79% |
| 0001 and 0002, dense | 4.6% | 65% | 95% | 47% |
| 0001 and 0002, with `set cad on`, sparse | 10% | 51% | 90% | 79% |
| 0001 and 0002, with `set cad on`, dense | 1.6% | 67% | 96% | 45% |
| 0001 and 0002 on half of the nodes, sparse | 18% | 53% | 85% | 90% |
| 0001 and 0002 on half of the nodes, dense | 9.8% | 65% | 88% | 72% |
<!-- end -->

In dense networks, the two patches together save about half of the airtime, and far fewer receipts go missing. Sparse networks gain less. With only half of the nodes updated, both kinds of network still come out ahead.

Don't expect messages to be confirmed faster, though. The share confirmed within 30 seconds barely moves, and in the sparse network it even drops by about 2 points. For speed, you need hop retries as well.

There was a sixth patch, which only lengthened the timer for flood receipts. It was dropped after the simulator showed that it [didn't help](../docs/stage-1.md#what-was-tried-and-dropped).

## Before you open a pull request

MeshCore has its own rules, in `CONTRIBUTING.md`, `AGENTS.md` and `docs/agents/pull_requests.md` on its `dev` branch. The ones that matter most here:

1. Open an issue first. That goes for every patch in this folder, since each one changes the protocol, a default, timing or flooding.
2. One change per pull request, branched from `dev`. Look for earlier attempts and link to them.
3. Read the code, build it, and try it on hardware yourself. Say which boards it ran on, and which it was only compiled for.
4. Say that an AI agent wrote it. These patches were written by Claude, by Anthropic.
