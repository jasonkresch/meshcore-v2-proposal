# MeshCore: routing improvements and version 2

This repository contains a proposal for [MeshCore](https://github.com/meshcore-dev/MeshCore), a firmware for LoRa mesh networks. It proposes two things:

1. **Changes to the way repeaters forward packets.** They reduce the number of lost messages and work together with existing firmware.
2. **A version 2 of the packet format,** with authenticated encryption, receipts that only the recipient can create, and replay protection.

> **This is a draft for discussion.** It is a community proposal and not an official MeshCore project. It is based on the source of the firmware and on simulations. **It has not been tested on radios**, and the version 2 design has not been reviewed by an independent cryptographer. The analysis, code and text were produced with an AI model (Claude, by Anthropic).

The [proposal (PDF)](proposal/MeshCore-v2-migration-proposal.pdf) contains the full description. This page is a summary.

**Advantages:**

- More private messages are confirmed, and more requests to repeaters are answered. The same deliveries need less airtime.
- Updated and existing nodes work together. Existing phone apps continue to work, and no settings have to be changed.
- Private messages between two updated people use version 2, even if the repeaters between them have not been updated.

**Disadvantages:**

- Group messages take longer to arrive: about 2 seconds more with medium traffic, and 4 to 5 seconds more on a busy network.
- On a busy network, fewer private messages are confirmed within 30 seconds, although more are confirmed in total.

| If you... | Read |
|---|---|
| run a repeater | [Guide for repeater owners](docs/operators.md) |
| write an app | [Register of settings](docs/settings.md) |
| write firmware | [Stage 1](docs/stage-1.md), [stage 2](docs/stage-2.md), and the [version 2 specification](docs/v2-spec.md) |
| want to check the results | [Simulated networks and real networks](docs/real-networks.md), and [known limitations](docs/real-networks.md#other-cases-that-need-care) |

There is [prototype firmware](https://github.com/jasonkresch/MeshCore/tree/v2-prototype) for the RAK4631. It has been tested on a PC together with the message code of v1.19, but **not on radios**. Use it only on a frequency that nobody else uses. The [test guide](https://github.com/jasonkresch/MeshCore/blob/v2-prototype/docs/v2_test_guide.md) describes how to install and test it.

## Problems in the current firmware

MeshCore floods the first message to a person, learns the route that it took, and sends later messages along that route. This works well while there is little traffic and links are reliable. The following problems occur on larger and busier networks:

- If one hop on a route fails, the message is lost, and no repeater detects this.
- Every repeater relays every flood, even if all its neighbours have already received it. The order is random.
- The first route that arrives is used, even if its links are weak.
- Messages are encrypted with AES in ECB mode and have a 2-byte integrity check. Replay protection is incomplete, and a receipt can confirm a guess about the text of a message. Much of this has been discussed in public, beginning with [#259](https://github.com/meshcore-dev/MeshCore/issues/259).

Most of the delivery problems can be solved without a change to the packet format. The security problems need a new format. Existing repeaters drop packets with a version number that they do not know, but they forward a version 2 message that is carried inside a version 1 packet. This was tested with [all 37 repeater releases](docs/stage-2.md#how-old-repeaters-treat-new-packets) since March 2025.

## Simulation results

The simulated networks have 150 repeaters and 60 people. They have a few repeaters with many neighbours and many with few, like the networks that [public analyzers show](docs/real-networks.md#what-real-networks-look-like). The traffic consists of group messages, private messages, adverts, and requests to repeaters. "Quiet", "medium" and "busy" mean 0.5, 2 and 5 group messages per minute, and other traffic in proportion.

![Six charts, each with one line for quiet, medium and busy networks, from the current firmware to stage 1 to native version 2](docs/figures/by-traffic.png)

<details><summary>The same data as a table</summary>

<!-- table: final -->
| Higher is better | Quiet: today | Stage 1 | Native v2 | Medium: today | Stage 1 | Native v2 | Busy: today | Stage 1 | Native v2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| People reached by a group message | 88% | 91% | 91% | 72% | 74% | 76% | 54% | 54% | 54% |
| Worst-served tenth of people | 78% | 82% | 82% | 65% | 67% | 69% | 48% | 48% | 49% |
| Private messages confirmed within 30 s | 57% | 71% | 75% | 42% | 51% | 55% | 27% | 20% | 18% |
| Private messages confirmed at any time | 69% | 86% | 96% | 57% | 82% | 92% | 44% | 63% | 64% |
| Requests to repeaters answered | 60% | 86% | 96% | 45% | 72% | 84% | 26% | 49% | 55% |
| Airtime efficiency (100% = ideal) | 12% | 15% | 17% | 13% | 16% | 17% | 14% | 16% | 15% |
<!-- end -->

</details>

"Native v2" is an upper limit. In these simulations, all packets were native version 2 packets, and all repeaters could forward them. In the present design, only private messages can be native. Carried messages have the results of stage 1.

"Worst-served tenth" means the 10% of people who receive the fewest group messages. *Airtime efficiency* is the minimum airtime that is needed for the same deliveries, divided by the airtime that was used. The simulator's README describes [how it is computed](simulator/README.md#airtime-efficiency).

![Share of all group messages that each person receives, from the lowest to the highest](docs/figures/everybody.png)

Most of the improvement comes from stage 1. Version 2 adds the security functions.

The busy network has more traffic than the channel can carry: the channel is in use 36% of the time. This is more than on the busiest real networks that we found. On such a network, the changes do not increase the number of people who receive a group message.

The improvements on real networks will probably be smaller than in the simulation. The model has produced misleading results twice. The first version did not include repeaters with many neighbours and [did not show a problem of the first design](docs/real-networks.md). A later version did not include most of the traffic. The [simulator's README](simulator/README.md) describes what the model includes, what it leaves out, and which other simulators could be used to check it.

## Stages

| | Stage 1: forwarding | Stage 2: introducing version 2 | Stage 3: native version 2 (optional) |
|---|---|---|---|
| Contents | Hop retries, neighbour maps, relay order, fewer relays, home repeaters | Version 2 for private messages and group channels, carried inside version 1 packets. Forwarding of unknown versions | No new firmware. Private messages are sent as native version 2 packets where the repeaters can forward them |
| Works with existing nodes | Yes, from the first update | Yes | Yes. Group messages are always carried, and version 1 is still forwarded |
| Repeater owners | [Update. No settings have to be changed](docs/operators.md) | Update. The owner can decide that the repeater does not take part in stage 3 | Nothing to do |
| People with a radio | Fewer lost messages | Private messages use version 2 when both people have updated | Better routes for private messages |
| Complete when | Field tests that include existing repeaters show an improvement | The cryptography has been reviewed, and two independent implementations agree | No fixed end |
| Details | [docs/stage-1.md](docs/stage-1.md) | [docs/stage-2.md](docs/stage-2.md) | [docs/stage-2.md](docs/stage-2.md#when-an-area-switches-over) |

Of all changes, the [forwarding of unknown versions](docs/stage-2.md#contents) should be merged first. Every repeater that is installed without it limits later versions.

### Example

Ann sends a message to Ben. There are three repeaters on the route, and the second one has failed.

- **Current firmware:** The first repeater forwards the message and does not notice that nobody received it. Ann's radio tries the same route up to three times in total and then floods the message.
- **Stage 1:** The first repeater does not hear the second one forward the message. It sends the message twice more. Then it finds in its neighbour map another repeater that can reach the third one, and sends the message there. The third repeater and Ben's radio can have existing firmware.
- **Stage 2:** Forwarding works as in stage 1. If Ann and Ben have both updated, the text is encrypted with version 2 and carried inside a version 1 packet.
- **Stage 3:** The message is sent as a version 2 packet. Ben's radio reports the new route to Ann. If the message is not confirmed, Ann's radio sends it again inside a version 1 packet.

### Old repeaters

Some repeaters will never be updated, so the design does not depend on them being updated:

- **Group messages are always carried** inside version 1 packets, which every release forwards.
- **Private messages** are carried as well, unless every repeater on a known route can forward native packets, or nearly all repeaters that the sender has heard can do so. If a native message is not confirmed, the next attempt is carried.
- **Repeaters** leave out a relay only if every neighbour has received the packet. A neighbour with older firmware is included in this.

The [stage 2 document](docs/stage-2.md) describes the rules, the tests with old releases, and the problems that these tests found. One problem is open: a person with older firmware who [rarely transmits](docs/stage-1.md#home-repeaters) and depends on a single updated repeater can miss group messages.

Version 1 is not switched off automatically.

## Status

Everything in this table is in the [prototype](https://github.com/jasonkresch/MeshCore/tree/v2-prototype) and has been tested on a PC, but not on radios.

| Function | Purpose | Code |
|---|---|---|
| [Hop retries](docs/stage-1.md#hop-retries) | Send a lost packet again from the repeater where it was lost | by Florian Sager, with one addition ([#2670](https://github.com/meshcore-dev/MeshCore/pull/2670)) |
| [Neighbour maps and detours](docs/stage-1.md#neighbour-map) | Send a packet around a repeater that does not respond | maps in [patch 0001](patches), detours in the prototype |
| [Relay order](docs/stage-1.md#taking-turns) | The repeater that reaches the most others relays first | [patch 0001](patches) |
| [Leaving out relays](docs/stage-1.md#leaving-out-needless-relays) | Less airtime and fewer collisions | [patch 0001](patches) |
| [Home repeaters](docs/stage-1.md#home-repeaters) | Continue to relay for people who hear few repeaters | [patches 0001 and 0006](patches) |
| [Priority](docs/stage-1.md#priorities-when-it-is-busy) | Send private messages and requests before group messages and adverts | [patch 0002](patches) |
| [Timeouts](docs/stage-1.md#retry-timers) | Adjust the time that a companion waits for a receipt to distance and traffic | prototype |
| [Capability bits](docs/stage-2.md#capability-bits), [forwarding of newer versions](docs/v2-spec.md#1-rules-for-every-version-after-1) | Prepare repeaters for version 2 and later versions | [patches 0003 to 0005](patches) |
| [Version 2 private messages](docs/v2-spec.md#9-inside-a-version-1-packet) inside version 1 packets | Encryption, receipts and replay protection between updated people | prototype |
| [Key renewal](docs/v2-spec.md#7-key-renewal), [counters based on the time](docs/v2-spec.md#6-counters) | A stolen key does not decrypt older messages. Two radios can use the same identity | prototype |
| [Version 2 group channels, optionally signed](docs/v2-spec.md#10-groups) | Authenticated encryption for groups, and proof of the sender | prototype |
| [Native version 2](docs/v2-spec.md#8-delivery) for private messages, [conditions for its use](docs/stage-2.md#when-an-area-switches-over) | Better routes, second routes, faster recovery. Optional | prototype |

**Not implemented,** and why:

| Item | Reason | Needed for the proposal? |
|---|---|---|
| Version 2 for logins, requests and telemetry | Not designed yet. These packets carry passwords and commands and need rules of their own. Repeaters would have to store keys and counters for each user | No, but before version 2 is complete |
| Reliable deletion of old keys from flash memory | Technically difficult, because flash memory keeps old copies. Matters if a device is stolen and its memory is read | No, but before key renewal is relied on |
| Builds of version 2 for boards other than the RAK4631 | Lack of time and of boards for testing. The six patches build for the Heltec V3 as well | Useful |
| Protection of people with older firmware who rarely transmit | Found in the last review. A solution is [described](docs/stage-1.md#home-repeaters) | Yes |
| Version 1's own security rules | Best decided by the MeshCore maintainers | No |

## Contents of this repository

| Folder | Contents | State |
|---|---|---|
| [`proposal/`](proposal) | The full proposal as a PDF for sharing, and its source | Draft 10 |
| [`docs/`](docs) | Stages 1 and 2, the [guide for repeater owners](docs/operators.md), the [register of settings](docs/settings.md), the version 2 specification, and [review notes on its cryptography](docs/crypto-review.md) | Draft |
| [`patches/`](patches) | Six small patches for MeshCore's `dev` branch, and the whole prototype as one | Tested on a PC, and the six built for two boards. Not yet run on radios |
| [`reference/`](reference) | Version 2 in Python and C++, with test vectors, and counters, key renewal, neighbour maps and the rules for native version 2 | Tested on a PC. Not reviewed |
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
- **Firmware developers:** please check the statements about existing releases, and look for ways to misuse the rules for native version 2.
- **Cryptographers:** please review [sections 3 to 7 of the specification](docs/v2-spec.md#3-keys). The [review notes](docs/crypto-review.md) list every difference from a standard and every known weakness.
- **MeshCore maintainers:** three reservations would keep this path possible even if everything else changes: the [capability bits](docs/stage-2.md#capability-bits), the [carrier marker](docs/v2-spec.md#9-inside-a-version-1-packet), and the [rules for later versions](docs/v2-spec.md#1-rules-for-every-version-after-1).

Please don't open pull requests on MeshCore straight from this repository. The project asks for an issue first, for small changes, and for somebody who has read the code and tried it. [patches/README.md](patches/README.md#before-you-open-a-pull-request) has the details.

If you've found a security problem in MeshCore itself, please [report it privately](SECURITY.md).

## Origin

The proposal began with questions by [@jasonkresch](https://github.com/jasonkresch) about MeshCore's use of ECB mode, its 2-byte integrity check, and its behaviour on busy channels. His later questions led to the staged introduction of version 2, neighbour maps, home repeaters, and simulations with networks that are similar to real ones.

It builds on work by others:

- the security discussion in [#259](https://github.com/meshcore-dev/MeshCore/issues/259), and the version 2 drafts in [#1450](https://github.com/meshcore-dev/MeshCore/pull/1450) and [#1677](https://github.com/meshcore-dev/MeshCore/pull/1677)
- hop retries in [#1342](https://github.com/meshcore-dev/MeshCore/issues/1342), [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670) and [#2980](https://github.com/meshcore-dev/MeshCore/pull/2980), and leaving out relays in [#4178](https://github.com/meshcore-dev/MeshCore/issues/4178) and [#3019](https://github.com/meshcore-dev/MeshCore/pull/3019)
- [UMSH](https://umsh.dev/docs/protocol/meshcore-comparison.html), a separate protocol that began as a "MeshCore 2.0" idea

The licence is [MIT](LICENSE), the same as MeshCore's.
