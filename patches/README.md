# Patches

There are two kinds here. The first nine are small, separate changes for MeshCore's `dev` branch. They don't depend on anybody else's work. The tenth, in [`prototype/`](prototype), is the whole [prototype firmware](https://github.com/jasonkresch/MeshCore/tree/v2-prototype) in one piece.

## Small changes for `dev`

They were made against commit [`61aefad5`](https://github.com/meshcore-dev/MeshCore/commit/61aefad54656615e5579dcf56665e03741a9abdd) of 26 December 2026. They can be applied one by one, in any order that respects the column "Needs":

```
cd MeshCore
git checkout 61aefad54656615e5579dcf56665e03741a9abdd
git apply ../meshcore-v2-proposal/patches/0002-private-first-listen-before-sending.patch
```

"Part" refers to the [four parts of the proposal](../README.md#the-four-parts).

| Patch | Part | Lines of code | What it does | Needs | Off unless built with |
|---|---|---|---|---|---|
| 0001 take turns, leave out covered relays | 2 | +902 -2 | Repeaters exchange neighbour maps. The one that reaches the most others relays first. A relay is left out if every neighbour has probably heard the packet, and nobody depends on this repeater. Needless relays of group messages are left out sooner as the channel fills | | `-D NEIGHBOUR_MAPS -D ADAPTIVE_RELAY` |
| 0002 private messages first, listen before sending | 1 | +37 | Group messages and adverts wait behind private ones. Turns on channel sensing (`cad`) once after the update | | `-D PRIVATE_FIRST -D CHANNEL_SENSING` |
| 0003 relay newer versions | 4 | +60 -4 | Passes on packets of a newer version unread, for up to a tenth of the airtime | | `-D RELAY_NEWER_VERSIONS` |
| 0004 advert capability bits | 2 | +11 -2 | Lets a node say what it can do | | `-D ADV_CAPABILITIES=...` |
| 0005 reserve v2 carrier marker | 3 | | Changes documentation only | | |
| 0006 tell the home repeater | 2 | +205 | Companions, room servers and sensors that hear few repeaters tell the best one, so that it leaves out nothing | 0001 | `-D TELL_HOME_REPEATER` |
| 0007 antenna height and gain in adverts | 2 | +81 -4 | Lets a repeater, room server or sensor state where its antenna is, for maps. With GPS, the altitude is sent by itself | 0004 | `-D ADVERT_ANTENNA` |
| 0008 limit floods by load | 1 | +152 | A repeater measures how much of the time the channel is in use. The busier it is, the fewer repeaters a flood may have crossed. Private messages may travel further than group messages. Commands `flood.auto` and `flood.busy` | | `-D AUTO_FLOOD_LIMIT` |
| 0009 send unheard floods again | 1 | +120 -1 | Sends the same packet again if no repeater is heard passing on a flood: twice at most for whoever starts it, once for the repeaters that heard the sender. Command `flood.resend` | 0008 | `-D FLOOD_RESEND` |

The line counts leave out documentation. Every patch that adds a command or a packet also describes it in MeshCore's `docs/`.

**What changed since the first version of these patches:** the old 0001 dropped a relay after hearing two or three copies. That is simpler, but around well-connected repeaters it [left people without messages](../docs/real-networks.md), so please don't use it. The new 0001 goes by neighbour maps instead. 0002 no longer thins out relays that somebody still needs. 0003 got its limit on airtime. 0006 and 0007 are new. Since 28 December 2026, 0002 no longer needs 0001, so that part 1 can be used without any new message, and 0001 has [better rules for old neighbours](../docs/real-networks.md#step-7-old-and-new-repeaters-side-by-side).

On 29 December 2026, 0008 and 0009 were added. They come from the simulations of [large networks](../docs/large-networks.md). 0009 can be used without the limit, but it takes the measure of the channel's use from 0008, and it should not come without it: otherwise more floods succeed, and the channel gets fuller.

**Which one to propose first:** 0003 is small and changes nothing today, but every repeater that is installed without it [limits later versions](../docs/stage-2.md#contents).

Hop retries are missing on purpose, because [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670) and [#2980](https://github.com/meshcore-dev/MeshCore/pull/2980) already cover them.

## The whole prototype

[`prototype/v2-prototype.patch`](prototype/v2-prototype.patch) contains everything that the prototype adds to MeshCore: the changes above, detours, companion timers, version 2 for private messages with key renewal, version 2 group channels, and native version 2 packets for private messages where the repeaters can forward them. It goes on top of `dev` at the same commit **with #2670 merged**, which is the branch [`v2-base`](https://github.com/jasonkresch/MeshCore/tree/v2-base) of the fork:

```
git clone --branch v2-base https://github.com/jasonkresch/MeshCore.git
cd MeshCore
git apply ../meshcore-v2-proposal/patches/prototype/v2-prototype.patch
```

It's easier to read [on GitHub](https://github.com/jasonkresch/MeshCore/compare/v2-base...v2-prototype), where the tests are included too. The patch is here so that this repository is complete by itself. It is far too big for a pull request.

## What has been tested

The changes in `src/` have been compiled from the real sources and tested on a PC, with a fake radio. To repeat that, run `tests/run.sh <path to a MeshCore clone> patches`. It also checks that nothing changes when the build options are missing.

The lines in `examples/` that connect them to the firmware can't be tested that way. They have only been checked by a compiler here, but the prototype, which has nearly the same lines, passes [tests of whole networks](https://github.com/jasonkresch/MeshCore/tree/v2-prototype/test/v2_network) with old and new nodes. The "Firmware builds" workflow on this repository's Actions tab builds MeshCore with all patches for real boards: Heltec V3 and RAK4631 as repeater and companion, and RAK4631 as room server and sensor. [All six builds succeed](https://github.com/jasonkresch/meshcore-v2-proposal/actions/runs/52454019126).

**None of it has run on a radio.**

Known gaps:

- 0001 has to learn who is around before it leaves out anything, so in the first 15 hours after a start it relays everything.
- People with older firmware who rarely send anything [can be missed](../docs/stage-1.md#home-repeaters).
- Somebody who can copy a neighbour's packets and signal strength can make a repeater believe that everybody is covered. The effect is limited to what one transmitter can reach.
- If #2670 is merged as well, 0003 needs one more change: `SimpleMeshTables` must look at the version before it takes a packet of type 3 for an ACK. The prototype has it.
- 0008 depends on how well a radio notices that the channel is in use. [That has only been tried on a PC](../docs/large-networks.md#in-the-firmware).
- 0002 and 0008 take a version 2 message inside a version 1 packet for a group message, as they don't know version 2. The prototype looks inside.
- 0009 and #2670 change the same few lines in `Dispatcher::loop()`. The prototype has both.

## Effect in the simulator

A network with hubs and medium traffic, everything that real networks carry included. Higher is better in every column. The simulator follows the patches closely, but it doesn't run their code. The effect of 0008 and 0009 is in [Large networks](../docs/large-networks.md).

<!-- table: alone -->
| Added to today's firmware | Group messages reach | Worst served | Private, confirmed in 30 s | Private, confirmed | Requests answered | Airtime efficiency | Nobody worse off |
|---|---:|---:|---:|---:|---:|---:|---:|
| *Nothing* | 70% | 63% | 42% | 59% | 48% | 12% |  |
| Hop retries ([#2670](https://github.com/meshcore-dev/MeshCore/pull/2670)) | 71% | 63% | 46% | 65% | 52% | 12% | 99% |
| Hop retries and detours | 69% | 62% | 43% | 56% | 54% | 12% | 95% |
| New retry timers | 70% | 63% | 37% | 66% | 54% | 12% | 94% |
| Taking turns, leaving out relays, home repeaters (patches 0001, 0006) | 73% | 67% | 57% | 74% | 55% | 15% | 100% |
| The same, private first, listening before sending (0001, 0002, 0006) | 76% | 69% | 60% | 82% | 57% | 16% | 100% |
| The same, on half of the nodes | 72% | 66% | 50% | 66% | 51% | 13% | 99% |
| Everything but the new timers | 74% | 67% | 60% | 78% | 65% | 15% | 100% |
| **All of Stage 1** | 75% | 68% | 56% | 83% | 72% | 16% | 100% |
<!-- end -->

## Before you open a pull request

MeshCore has its own rules, in `CONTRIBUTING.md`, `AGENTS.md` and `docs/agents/pull_requests.md` on its `dev` branch. The ones that matter most here:

1. Open an issue first. That goes for every patch in this folder, since each one changes the protocol, a default, timing or flooding.
2. One change per pull request, branched from `dev`. Look for earlier attempts and link to them.
3. Read the code, build it, and try it on hardware yourself. Say which boards it ran on, and which it was only compiled for.
4. Say that an AI agent wrote it. These patches were written by Claude, by Anthropic.
