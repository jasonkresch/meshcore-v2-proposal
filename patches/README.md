# Patches

Five small, separate changes to MeshCore's `dev` branch, commit [`61aefad5`](https://github.com/meshcore-dev/MeshCore/commit/61aefad54656615e5579dcf56665e03741a9abdd) (26 December 2026). Each applies alone, or with the others in any order:

```
cd MeshCore
git checkout 61aefad54656615e5579dcf56665e03741a9abdd
git apply ../meshcore-v2-proposal/patches/0001-cancel-redundant-relays.patch
```

| Patch | Stage | Lines | What it does | Off unless |
|---|---|---|---|---|
| 0001 cancel redundant relays | 1 | +69 | Drops a queued relay after 2 or 3 further copies, and widens the wait so that copies can be heard | `-D ADAPTIVE_RELAY` |
| 0002 direct first, thin group floods | 1 | +46 | Sends direct messages before group messages, and relays fewer group floods as the channel fills | `-D ADAPTIVE_RELAY` |
| 0003 relay newer versions | 2 | +50 -3 | Relays packets of a newer version unread | `-D RELAY_NEWER_VERSIONS` |
| 0004 advert capability bits | 2 | +22 -3 | Lets a node state what it can do | `-D ADV_CAPABILITIES=...` |
| 0005 reserve v2 carrier marker | 2 | +10 | Documentation only | |

There is no patch for hop retries. [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670) and [#2980](https://github.com/meshcore-dev/MeshCore/pull/2980) already cover them.

## What has been tested, and what has not

- **Tested natively:** the changes in `src/`, compiled from the real sources with a fake radio. Run `tests/run.sh <path to a MeshCore clone> patches`.
- **Only read, never compiled:** the few lines in `examples/simple_repeater` that switch the changes on. The "Firmware builds" workflow in this repository compiles them for one board of each kind. It has not run yet.
- **Not tested on any radio.**

## Effect in the simulator

These use the retry policy in MeshCore's `docs/agents/sending_packets.md`. The model is close to the patches but not the same code.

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

In dense networks, the two patches together save about half of the airtime, and far fewer receipts go missing. Sparse networks gain less. With only half of the nodes updated, both kinds of network still gain on the first, third and fourth columns. The share confirmed within 30 seconds hardly changes (it drops by about 2 points in the sparse network with every node updated), and late receipts take a few seconds longer. Faster confirmation takes hop retries, which are not in these patches.

A sixth patch, with a longer timer for flood receipts, was written, simulated and dropped. See [docs/stage-1.md](../docs/stage-1.md#what-was-tried-and-dropped).

## Before opening a pull request

MeshCore has its own rules. Please follow `CONTRIBUTING.md`, `AGENTS.md` and `docs/agents/pull_requests.md` in its `dev` branch. In short:

1. **Open an issue first.** This applies to every patch here, because each changes the protocol, a default, timing or flooding.
2. **One change per pull request**, branched from `dev`. Search for earlier attempts and link them.
3. **Read it, build it and try it on hardware yourself.** Say which boards it ran on and which it was only compiled for.
4. **Say that an AI agent wrote it.** These patches were written by Claude (Anthropic).
