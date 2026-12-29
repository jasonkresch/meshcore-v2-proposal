# MeshCore: routing improvements and version 2

This repository contains a proposal for [MeshCore](https://github.com/meshcore-dev/MeshCore), a firmware for LoRa mesh networks. It has four parts, separated by one question: **who has to update before a change works, and what happens to nodes that do not?**

> **This is a draft for discussion.** It is a community proposal and not an official MeshCore project. It is based on the source of the firmware and on simulations. **It has not been tested on radios**, and the version 2 design has not been reviewed by an independent cryptographer. The analysis, code and text were produced with an AI model (Claude, by Anthropic).

The [proposal (PDF)](proposal/MeshCore-v2-migration-proposal.pdf) contains the full description. This page is a summary.

## The four parts

| Part | Contents | Who must update | Effect on existing nodes | Purpose |
|---|---|---|---|---|
| **1. Better logic** | [Retries at each hop](docs/stage-1.md#hop-retries), [private messages first, listening before sending](docs/stage-1.md#priorities-when-it-is-busy) | Only the node itself | None. Nothing that is sent changes | Delivery |
| **2. New messages next to version 1** | [Lists of neighbours](docs/stage-1.md#neighbour-map), used for detours, [relay order](docs/stage-1.md#taking-turns), [fewer relays](docs/stage-1.md#leaving-out-needless-relays) and [timeouts](docs/stage-1.md#retry-timers). [Home repeaters](docs/stage-1.md#home-repeaters). Fields in adverts for [capabilities](docs/stage-2.md#capability-bits) and the [antenna](docs/stage-2.md#height-and-gain-of-the-antenna) | The nodes that use them | They ignore the new messages | Delivery, less airtime, planning |
| **3. Version 2 messages** | [New encryption](docs/v2-spec.md#4-encryption), [receipts](docs/v2-spec.md#5-receipts), [counters](docs/v2-spec.md#6-counters), [key renewal](docs/v2-spec.md#7-key-renewal), [secure groups](docs/v2-spec.md#10-groups) | Both people, or all members of a group. No repeater | [Every release forwards them](docs/stage-2.md#how-old-repeaters-treat-new-packets), because they are carried inside version 1 packets. People with version 1 receive version 1 | Security |
| **4. Version 2 packets** (optional) | [Link quality collected on the way, a second route, notice of a broken route](docs/v2-spec.md#8-delivery) | Every repeater on the way | Existing repeaters drop these packets. [The next attempt is carried inside version 1](docs/stage-2.md#when-to-use-native-packets) | Delivery |

Parts 1 and 2 do not change the version 1 protocol. Parts 3 and 4 are version 2. Each part can be accepted without the later ones. Part 3 needs only the capability bits from part 2, and part 4 needs parts 2 and 3.

**Why a version 2 is needed.** Most of the delivery problems can be solved in version 1. The security problems cannot: version 1 has a 2-byte integrity check at a fixed place, encrypts equal blocks of text equally, and has no room for a counter or for a receipt that needs a key. An existing node could not read a packet in which any of this was different. Much of this has been discussed in public, beginning with [#259](https://github.com/meshcore-dev/MeshCore/issues/259). Part 3 changes only what the two ends of a conversation have to understand. Part 4 also changes what repeaters have to understand. It has to be justified by better delivery alone, so it should be decided last.

**One small change should be merged first,** even if nothing else is accepted: repeaters should [forward packets with a newer version number](docs/stage-2.md#contents) instead of dropping them. Every repeater that is installed without this limits later versions.

## Results

The simulated networks have 80 to 150 repeaters and 60 people. The traffic consists of group messages, private messages, adverts, and requests to repeaters, in the proportions that [public analyzers show](docs/real-networks.md#what-real-networks-look-like).

![Six charts, each with one line for networks with hubs, dense networks and sparse networks, from today's firmware to each of the four parts](docs/figures/four-parts.png)

<details><summary>The same data as a table</summary>

<!-- table: four_parts -->
| Higher is better | Group messages reach | Worst served | Private, confirmed in 30 s | Private, confirmed | Requests answered | Airtime efficiency |
|---|---:|---:|---:|---:|---:|---:|
| **With hubs,** today | 67% | 60% | 33% | 51% | 42% | 11% |
| Part 1 | 70% | 64% | 36% | 59% | 53% | 11% |
| Parts 1 and 2 | 73% | 66% | 35% | 79% | 72% | 15% |
| Parts 1 to 3 | 73% | 66% | 33% | 79% | 68% | 15% |
| All four parts | 72% | 65% | 42% | 86% | 70% | 14% |
| **Dense,** today | 83% | 80% | 63% | 82% | 63% | 6% |
| Part 1 | 85% | 81% | 63% | 91% | 74% | 6% |
| Parts 1 and 2 | 88% | 83% | 62% | 96% | 84% | 7% |
| Parts 1 to 3 | 88% | 86% | 60% | 96% | 86% | 7% |
| All four parts | 87% | 84% | 62% | 98% | 86% | 7% |
| **Sparse,** today | 82% | 76% | 40% | 77% | 54% | 22% |
| Part 1 | 84% | 78% | 47% | 83% | 61% | 22% |
| Parts 1 and 2 | 85% | 79% | 42% | 92% | 81% | 23% |
| Parts 1 to 3 | 85% | 80% | 38% | 93% | 81% | 24% |
| All four parts | 86% | 79% | 50% | 96% | 81% | 23% |
<!-- end -->

</details>

- "Worst served" means the 10% of people who receive the fewest group messages. *Airtime efficiency* is the minimum airtime that is needed for the same deliveries, divided by the airtime that was used. The simulator's README describes [how it is computed](simulator/README.md#airtime-efficiency).
- The benefit of part 3 is security, which is not visible in a simulation. It costs about 1 percentage point of the messages confirmed within 30 seconds, because receipts and returned routes are a little longer.
- **Disadvantages:** group messages take longer to arrive, about 2 seconds more with medium traffic and 4 to 5 seconds more on a busy network. On a network with more traffic than its channel can carry, fewer private messages are confirmed within 30 seconds, although more are confirmed in total.
- The improvements on real networks will probably be smaller. The model has produced misleading results several times. The [simulator's README](simulator/README.md) describes what it includes, what it leaves out, and which other simulators could be used to check it.

### While only some repeaters have been updated

![Four charts: private messages confirmed, requests answered and group messages received, by share of updated repeaters](docs/figures/mixed.png)

Solid lines: all four parts. Dashed lines: parts 1 and 2. No minimum number of updated repeaters is needed: with a quarter of them updated, more messages are confirmed, more requests are answered, and group messages reach more people than today. In dense networks, though, fewer messages are confirmed *within 30 seconds* while the update is under way (as low as 58% instead of 63%). Drafts up to number 10 had a fault here: in dense areas where most repeaters but not all were updated, private messages became slower than today, because new repeaters waited for old ones that do not wait themselves. The rules were changed after these simulations.

Version 1 is not switched off automatically.

### Example

Ann sends a message to Ben. There are three repeaters on the route, and the second one has failed.

- **Current firmware:** The first repeater forwards the message and does not notice that nobody received it. Ann's radio tries the same route up to three times in total and then floods the message.
- **Part 1:** The first repeater does not hear the second one forward the message, and sends it twice more. This helps if the link was only disturbed, but not if the repeater has failed.
- **Part 2:** The first repeater finds in its neighbour map another repeater that can reach the third one, and sends the message there. The third repeater and Ben's radio can have existing firmware.
- **Part 3:** Forwarding works in the same way. If Ann and Ben have both updated, the text is encrypted with version 2 and carried inside a version 1 packet.
- **Part 4:** If all repeaters on the way are ready, the message is sent as a version 2 packet. Ben's radio reports the new route to Ann. If the message is not confirmed, Ann's radio sends it again inside a version 1 packet.

## What happens when the network grows

A flood uses airtime everywhere it goes. If all floods go everywhere, each channel has to carry the traffic of everybody in the whole network, and it fills up as more people join. In simulations of today's firmware with 1,000 repeaters, group messages reached 56% of the people nearby, against 88% with 125 repeaters. The four parts do not solve this by themselves.

![Eight charts: channel use, group messages and private messages with 125 to 1,000 repeaters, in a larger area and in a denser one](docs/figures/growth.png)

The proposal therefore adds two things. Both belong to part 1 and are in the prototype:

- **An automatic limit for floods.** The busier the channel, the fewer repeaters a flood may have crossed if the next one is to pass it on. Private messages may travel three times as far as group messages. In a quiet network, nothing changes: unused airtime would be wasted. The limit was chosen by [what gets lost](docs/large-networks.md#how-strict-should-the-limit-be), not by how much airtime it saves.
- **A better start.** Whoever starts a flood sends the same packet again if no repeater is heard passing it on. Several forks of MeshCore already do this.

In a network that keeps growing, group messages then reach the people around you, and no longer a whole region. That happens gradually, and it can't be avoided with one shared channel. [Large networks](docs/large-networks.md) describes the rule, its settings and the results.

## Where to read more

| If you... | Read |
|---|---|
| run a repeater | [Guide for repeater owners](docs/operators.md) |
| write an app | [Register of settings](docs/settings.md) |
| write firmware | [Parts 1 and 2](docs/stage-1.md), [parts 3 and 4](docs/stage-2.md), and the [version 2 specification](docs/v2-spec.md) |
| want to know how far floods travel, and what that costs | [Large networks](docs/large-networks.md) |
| want to check the results | [Simulated networks and real networks](docs/real-networks.md), and [known limitations](docs/real-networks.md#other-cases-that-need-care) |
| want to test | [Test guide](https://github.com/jasonkresch/MeshCore/blob/v2-prototype/docs/v2_test_guide.md) for the [prototype firmware](https://github.com/jasonkresch/MeshCore/tree/v2-prototype) for the RAK4631. It has been tested on a PC, but **not on radios**. Use it only on a frequency that nobody else uses |

## Status

Everything in this table is in the [prototype](https://github.com/jasonkresch/MeshCore/tree/v2-prototype).

| Part | Function | Code |
|---|---|---|
| 1 | Hop retries | by Florian Sager, with one addition ([#2670](https://github.com/meshcore-dev/MeshCore/pull/2670)) |
| 1 | Private messages first, listening before sending | [patch 0002](patches) |
| 1 | Automatic limit for floods | [patch 0008](patches) |
| 1 | Better start for floods | [patch 0009](patches) |
| 2 | Neighbour maps, relay order, leaving out relays | [patch 0001](patches) |
| 2 | Home repeaters | [patches 0001 and 0006](patches) |
| 2 | Detours, timeouts | prototype |
| 2 | Capability bits; height and gain of the antenna | [patches 0004 and 0007](patches) |
| 3 | Version 2 private messages, key renewal, groups | prototype, [sample code](reference). The marker is reserved by [patch 0005](patches) |
| 4 | Native version 2 for private messages | prototype |
| 4 | Forwarding of newer versions | [patch 0003](patches) |

## Remaining work

**Required:**

| Item | Why it is missing | Needed before |
|---|---|---|
| Test on real radios, also of how well they [measure the use of the channel](docs/large-networks.md#in-the-firmware) | Only a PC and a compiler were available so far | anything is submitted |
| Run in a simulator that executes real firmware | Not done yet | part 2 |
| People with older firmware who rarely transmit and depend on one updated repeater | Found in the last review of old releases. A solution is [described](docs/stage-1.md#home-repeaters) | part 2 |
| Review of the cryptography, and an independent implementation | Has to be done by a specialist who did not write it | part 3 is released |
| Agreement on the marker byte, the advert fields, the two control messages and the last version number | Decision of the MeshCore maintainers | parts 2 to 4 |
| Builds of version 2 for boards other than the RAK4631 | Lack of time and of boards for testing | part 3 is released |

**Can follow later:**

| Item | Why it is missing |
|---|---|
| Version 2 for logins, requests and telemetry | Not designed yet. These packets carry passwords and commands and need rules of their own |
| Reliable deletion of old keys from flash memory | Technically difficult, because flash memory keeps old copies |
| Several routes for each contact, with a record of how often each one succeeds | Needs more memory, and a simulation first |
| Lists of more than 24 neighbours, for dense networks | A [simulation](docs/large-networks.md#neighbour-lists-with-a-limit) shows a benefit. Not in the prototype yet |
| Choice of version 1 or 2 for a single message; heights and links on public maps | Need support in the apps |
| Messages for people who are offline | A separate function, see [#3519](https://github.com/meshcore-dev/MeshCore/issues/3519) |
| Small security changes in version 1 | Best decided by the MeshCore maintainers |

## Contents of this repository

| Folder | Contents | State |
|---|---|---|
| [`proposal/`](proposal) | The full proposal as a PDF for sharing, and its source | Draft 14 |
| [`docs/`](docs) | [Parts 1 and 2](docs/stage-1.md), [parts 3 and 4](docs/stage-2.md), the [guide for repeater owners](docs/operators.md), the [register of settings](docs/settings.md), the version 2 specification, and [review notes on its cryptography](docs/crypto-review.md) | Draft |
| [`patches/`](patches) | Nine small patches for MeshCore's `dev` branch, and the whole prototype as one | Tested on a PC, and built for two boards. Not yet run on radios |
| [`reference/`](reference) | Version 2 in Python and C++, with test vectors, and counters, key renewal, neighbour maps and the rules that decide between version 1 and 2 | Tested on a PC. Not reviewed |
| [`tests/`](tests) | Tests that run MeshCore's own packet code, including all 37 repeater releases | Passing |
| [`simulator/`](simulator) | The network model, every experiment, and [all results](simulator/results) | Not yet compared with a real mesh |

To run the checks yourself:

```
git clone https://github.com/meshcore-dev/MeshCore.git
tests/run.sh MeshCore                                   # old firmware, and the patches
make -C reference/cpp test                              # C++ sample code
(cd reference/python && python3 -m unittest)            # Python sample code; needs: pip install cryptography
make -C simulator && simulator/meshsim mode=1 seed=1    # one simulated network
```

## How you can help

- **Repeater owners:** please report how many repeaters yours hears, and how much of the time its channel is in use.
- **Owners of spare radios:** please test the [prototype](https://github.com/jasonkresch/MeshCore/blob/v2-prototype/docs/v2_test_guide.md) together with existing firmware, on a frequency that nobody else uses.
- **Users of a [simulator that runs real firmware](simulator/README.md#other-simulators):** please run the prototype in it.
- **Firmware developers:** please check the statements about existing releases, and give an opinion on each of the four parts.
- **Cryptographers:** please review [sections 3 to 7 of the specification](docs/v2-spec.md#3-keys). The [review notes](docs/crypto-review.md) list every difference from a standard and every known weakness.
- **MeshCore maintainers:** three reservations would keep this path possible even if everything else changes: the [capability bits](docs/stage-2.md#capability-bits), the [carrier marker](docs/v2-spec.md#9-inside-a-version-1-packet), and the [rules for later versions](docs/v2-spec.md#1-rules-for-every-version-after-1).

Please don't open pull requests on MeshCore straight from this repository. The project asks for an issue first, for small changes, and for somebody who has read the code and tried it. [patches/README.md](patches/README.md#before-you-open-a-pull-request) has the details.

If you've found a security problem in MeshCore itself, please [report it privately](SECURITY.md).

## Origin

The proposal began with questions by [@jasonkresch](https://github.com/jasonkresch) about MeshCore's use of ECB mode, its 2-byte integrity check, and its behaviour on busy channels. His later questions led to neighbour maps, home repeaters, simulations with networks that are similar to real ones, the choice of the form of a flood by its receipts, and the division into four parts.

It builds on work by others:

- the security discussion in [#259](https://github.com/meshcore-dev/MeshCore/issues/259), and the version 2 drafts in [#1450](https://github.com/meshcore-dev/MeshCore/pull/1450) and [#1677](https://github.com/meshcore-dev/MeshCore/pull/1677)
- hop retries in [#1342](https://github.com/meshcore-dev/MeshCore/issues/1342), [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670) and [#2980](https://github.com/meshcore-dev/MeshCore/pull/2980), and leaving out relays in [#4178](https://github.com/meshcore-dev/MeshCore/issues/4178) and [#3019](https://github.com/meshcore-dev/MeshCore/pull/3019)
- [UMSH](https://umsh.dev/docs/protocol/meshcore-comparison.html), a separate protocol that began as a "MeshCore 2.0" idea

The licence is [MIT](LICENSE), the same as MeshCore's.
