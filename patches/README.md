# Patches

This folder contains the code of the proposal as patches for MeshCore. It is written for firmware developers. There are two kinds of patches:

- The first ten are small, separate changes for MeshCore's `dev` branch. They don't depend on anybody else's work.
- The eleventh, in [`prototype/`](prototype), is the whole [prototype firmware](https://github.com/jasonkresch/MeshCore/tree/v2-prototype) in one piece.

## Small changes for `dev`

The small patches were made against commit [`aec6b463`](https://github.com/meshcore-dev/MeshCore/commit/aec6b46357bd71f87cb352bf63fb631b4411fb89) of MeshCore's `dev` branch, of December 30, 2026. They can be applied one by one, in any order that respects the column "Needs". For example:

```
cd MeshCore
git checkout aec6b46357bd71f87cb352bf63fb631b4411fb89
git apply ../meshcore-v2-proposal/patches/0002-private-first-listen-before-sending.patch
```

The column "Part" refers to the [four parts of the proposal](../README.md#the-four-parts). Each patch except 0010 does nothing unless the firmware is built with the options in the last column. 0010 has no build option, because it only changes how an existing limit is measured.

| Patch | Part | Lines of code | What it does | Needs | Build options |
|---|---|---|---|---|---|
| 0001 take turns, leave out covered relays | 2 | +904 -2 | Repeaters exchange neighbor maps. The repeater that reaches the most others relays first. A repeater leaves out a relay if all of its neighbors have probably received the packet and nobody depends on it. As the channel fills up, unneeded relays of group messages are left out sooner | | `-D NEIGHBOUR_MAPS -D ADAPTIVE_RELAY` |
| 0002 private messages first, listen before sending | 1 | +37 | Group messages and adverts wait behind private messages. Turns on channel sensing (`cad`) once, after the update | | `-D PRIVATE_FIRST -D CHANNEL_SENSING` |
| 0003 relay newer versions | 1 | +52 -4 | Forwards packets of a newer version without reading them, and treats them like group messages | | `-D RELAY_NEWER_VERSIONS` |
| 0004 advert capability bits | 2 | +11 -2 | Lets a node state in its adverts which packet versions it can read and forward | | `-D ADV_CAPABILITIES=...` |
| 0005 reserve v2 carrier marker | 3 | | Reserves the marker for wrapped version 2 messages. Changes documentation only | | |
| 0006 tell the home repeater | 2 | +205 | Companions, room servers and sensors that hear few repeaters tell the best of them that they depend on it, so that it never leaves out a relay | 0001 | `-D TELL_HOME_REPEATER` |
| 0007 antenna height and gain in adverts | 2 | +81 -4 | Lets a repeater, room server or sensor state the height and gain of its antenna, for maps. With GPS, the altitude is sent automatically | 0004 | `-D ADVERT_ANTENNA` |
| 0008 limit floods by load | 1 | +152 | The flood limit. A repeater measures how much of the time the channel is in use. The busier the channel, the fewer repeaters a flood may have crossed. Private messages may travel further than group messages. Adds the commands `flood.auto` and `flood.busy` | | `-D AUTO_FLOOD_LIMIT` |
| 0009 send unheard floods again | 1 | +121 -1 | Flood resend. If no repeater is heard relaying a flood, the node sends the same packet again: at most twice for the node that started the flood, and once for a repeater that heard it directly from the sender. Adds the command `flood.resend` | 0008 | `-D FLOOD_RESEND` |
| 0010 queue age from the time a packet is due | 1 | +12 -9 | MeshCore drops a packet that is still in the send queue 60 seconds after it was queued ([#3394](https://github.com/meshcore-dev/MeshCore/pull/3394)). This patch counts the 60 seconds from the time the packet is due to be sent instead. A delay that was planned when the packet was queued then doesn't count. Without this patch, the planned waits of 0001 and 0009 can make a packet too old to send when the radio settings are slow, such as SF12 | | |

The line counts leave out documentation. Every patch that adds a command or a packet also describes it in MeshCore's `docs/` folder.

**Which patch to propose first:** 0003. It is small, and it changes nothing until somebody sends packets of a newer version. But every repeater that is installed without it [makes later versions harder to introduce](../docs/stage-2.md#forwarding-packets-of-newer-versions).

**0010** is a small correction to a limit that MeshCore added on December 30, 2026. It can be proposed at any time, independently of the rest of this proposal.

Hop retries are left out on purpose, because [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670) and [#2980](https://github.com/meshcore-dev/MeshCore/pull/2980) already cover them.

### How the patches changed

- **The first version of 0001** left out a relay after hearing two or three copies. That rule is simpler, but around well-connected repeaters it [left people without messages](../docs/real-networks.md), so please don't use it. The current 0001 decides by neighbor maps instead, and since December 28, 2026, it has [better rules for neighbors with older firmware](../docs/real-networks.md#step-7-old-and-new-repeaters-side-by-side).
- **0002** no longer leaves out relays that somebody still needs. Since December 28, 2026, it no longer needs 0001, so that part 1 can be used without any new message.
- **0003** had a separate limit on the airtime of packets of newer versions until draft 15. The limit was removed, because these packets already pass through `flood.max` and the flood limit like group messages.
- **0006 and 0007** were added later.
- **0008 and 0009** were added on December 29, 2026. They come from the simulations of [large networks](../docs/large-networks.md). 0009 can be used without 0008, but it takes the measured channel use from 0008, and it shouldn't be used without it. Otherwise, more floods get out, and the channel gets fuller.
- **All patches** were brought up to date with MeshCore's `dev` of December 30, 2026, on the same day. That `dev` drops packets that have waited in the send queue for more than 60 seconds. When 0001 or 0009 put a packet back into the queue to wait again, they now move this limit later by the length of the wait. 0010 does the same for the delay that a packet gets when it is first queued.

## The whole prototype

[`prototype/v2-prototype.patch`](prototype/v2-prototype.patch) contains everything that the prototype adds to MeshCore. That is the changes above, detours, the new timeouts in companions, version 2 for private messages with key renewal, version 2 group channels, and native version 2 packets for private messages where the repeaters can forward them. It applies on top of `dev` at the same commit **with #2670 merged**. This is the branch [`v2-base`](https://github.com/jasonkresch/MeshCore/tree/v2-base) of the fork. #2670 doesn't merge into this `dev` without conflicts. The message of the merge commit on `v2-base` says how they were resolved:

```
git clone --branch v2-base https://github.com/jasonkresch/MeshCore.git
cd MeshCore
git apply ../meshcore-v2-proposal/patches/prototype/v2-prototype.patch
```

The changes are easier to read [on GitHub](https://github.com/jasonkresch/MeshCore/compare/v2-base...v2-prototype), where the tests are included too. The patch is here so that this repository is complete by itself. It is far too big for a pull request.

## What has been tested

The changes in `src/` have been compiled from the real sources and tested on a PC, with a simulated radio. To repeat these tests, run `tests/run.sh <path to a MeshCore clone> patches`. The script also checks that nothing changes when the build options are missing.

The lines in `examples/` that connect the changes to the firmware can't be tested in that way. Here, they have only been checked by a compiler. But the prototype, which has nearly the same lines, passes [tests of whole simulated networks](https://github.com/jasonkresch/MeshCore/tree/v2-prototype/test/v2_network) with old and new nodes. The "Firmware builds" workflow in this repository's Actions tab builds MeshCore with all patches for real boards: the Heltec V3 and the RAK4631 as repeater and as companion, and the RAK4631 as room server and as sensor. [All six builds succeed](https://github.com/jasonkresch/meshcore-v2-proposal/actions/runs/52454019126).

**None of the patches has run on a radio yet.**

Known gaps:

- With 0001, a repeater has to learn who is around before it leaves out any relay. So in the first 15 hours after a start, it relays everything.
- People with older firmware who rarely transmit [can be missed](../docs/stage-1.md#home-repeaters).
- Somebody who can copy a neighbor's packets and signal strength can make a repeater believe that all of its neighbors are covered. The effect is limited to the range of one transmitter.
- If #2670 is merged as well, 0003 needs one more change: `SimpleMeshTables` must check the version before it treats a packet of type 3 as an ACK. The prototype has this change.
- 0008 depends on how well a radio notices that the channel is in use. [This has only been tested on a PC](../docs/large-networks.md#in-the-firmware).
- 0002 and 0008 don't know version 2, so they treat a wrapped version 2 message as a group message. The prototype looks inside.
- 0009 and #2670 change the same few lines in `Dispatcher::loop()`. The prototype has both.
- If #2670 is merged as well, its waits before a resend should not count towards the 60-second limit of the send queue either. With slow radio settings, three resends can take more than 60 seconds. The prototype moves the limit later by each of these waits.

## Effect in the simulator

The table below shows a network with hubs and medium traffic, with all the kinds of traffic that real networks carry. Higher is better in every column. The simulator follows the patches closely, but it doesn't run their code. The effect of 0008 and 0009 is described in [Large networks](../docs/large-networks.md).

<!-- table: alone -->
| Added to the current firmware | People reached by a group message | Worst-served tenth | Private messages confirmed within 30 s | Private messages confirmed | Requests answered | Airtime efficiency | Nobody worse off |
|---|---:|---:|---:|---:|---:|---:|---:|
| *Nothing* | 70% | 63% | 42% | 59% | 48% | 12% |  |
| Hop retries ([#2670](https://github.com/meshcore-dev/MeshCore/pull/2670)) | 71% | 63% | 46% | 65% | 52% | 12% | 99% |
| Hop retries and detours | 69% | 62% | 43% | 56% | 54% | 12% | 95% |
| New timeouts | 70% | 63% | 37% | 66% | 54% | 12% | 94% |
| Relay order, leaving out relays, home repeaters (patches 0001, 0006) | 73% | 67% | 57% | 74% | 55% | 15% | 100% |
| The same, with private messages first and listening before transmitting (0001, 0002, 0006) | 76% | 69% | 60% | 82% | 57% | 16% | 100% |
| The same, on half of the nodes | 72% | 66% | 50% | 66% | 51% | 13% | 99% |
| Everything except the new timeouts | 74% | 67% | 60% | 78% | 65% | 15% | 100% |
| **All of parts 1 and 2** | 75% | 68% | 56% | 83% | 72% | 16% | 100% |
<!-- end -->

## Before you open a pull request

MeshCore has its own rules for contributions, in `CONTRIBUTING.md`, `AGENTS.md` and `docs/agents/pull_requests.md` on its `dev` branch. These rules matter most here:

1. Open an issue first. This applies to every patch in this folder, because each one changes the protocol, a default, timing, or flooding.
2. Make one change per pull request, on a branch from `dev`. Look for earlier attempts, and link to them.
3. Read the code, build it, and test it on hardware yourself. Say which boards it ran on, and which boards it was only compiled for.
4. Say that an AI agent wrote the code. These patches were written by Claude, an AI model made by Anthropic.
