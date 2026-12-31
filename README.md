# MeshCore: routing improvements and version 2

This repository contains a community proposal for [MeshCore](https://github.com/meshcore-dev/MeshCore). MeshCore is firmware for small LoRa radios that form a mesh network without the internet or a cellular network. The proposal has two aims:

- to deliver more messages in large and busy networks, and
- to make the encryption of messages stronger.

The [full proposal](proposal/MeshCore-v2-migration-proposal.pdf) is a PDF. This page is a short summary of it. The proposal is written for MeshCore's maintainers and firmware developers, for people who run repeaters, for app developers, and for cryptographers. The section [Where to read more](#where-to-read-more) lists the documents for each of them.

> **Status: draft for discussion.** This is a community proposal, not an official MeshCore document. The prototype firmware has been tested on a PC, together with the code of older MeshCore releases. **It has not been tested on radios yet.** The version 2 encryption has not been reviewed by an independent cryptographer. The analysis, the simulator, the prototype firmware and the text were produced with Claude, an AI model made by Anthropic, under the author's direction.

## Contents

- [How MeshCore delivers messages today](#how-meshcore-delivers-messages-today)
- [What goes wrong](#what-goes-wrong)
- [The four parts](#the-four-parts)
- [Results from the simulator](#results-from-the-simulator)
- [Large networks](#large-networks)
- [Where to read more](#where-to-read-more)
- [What has been built](#what-has-been-built)
- [Remaining work](#remaining-work)
- [Contents of this repository](#contents-of-this-repository)
- [How you can help](#how-you-can-help)
- [How this proposal was made](#how-this-proposal-was-made)

## How MeshCore delivers messages today

The radios in a MeshCore network are called nodes. There are three kinds:

- A **companion** is a radio that a person carries. It is usually paired with a phone app.
- A **repeater** is a fixed radio, often on a roof, a tower or a hill. It passes other people's packets on.
- **Room servers** and **sensors** are fixed nodes that people log in to or read data from.

All nodes in an area share one radio channel. Each packet occupies the channel for some time, which is called its **airtime**. The fraction of time during which the channel is busy is called the **channel use**.

A radio can send a packet in two ways:

- As a **flood**. Every repeater that receives the flood for the first time sends it again, once. Sending a received packet again is called **relaying**. Each repeater adds its short ID to the path in the packet, so the path records which repeaters the packet has crossed.
- As a **direct** packet along a known **route**. The route is a list of repeater IDs, and only the repeaters on that list pass the packet on.

The first private message to a person is sent as a flood. When it arrives, the recipient sends back a **receipt**, together with the path that the flood took. Later messages use this path as their route. If the sender doesn't receive a receipt, it tries again, up to four times in total, and the last attempt is a flood.

Group messages are sent to a group channel, whose members share a key. Group messages have no receipts. Nodes announce their name and public key in **adverts**. The **neighbors** of a repeater are the other repeaters that it can exchange packets with directly.

Every packet starts with a version number. All current firmware sends version 1. In this proposal, **version 2** means the new messages and packet formats of parts 3 and 4, which are described below.

## What goes wrong

MeshCore works well in small networks. In larger and busier networks, it has these weaknesses:

- A repeater that forwards a packet along a route doesn't check whether the next repeater received it. If one link fails, the whole attempt is lost.
- Every repeater relays every flood, even where many repeaters cover the same area. Most of these relays are not needed, and they cause collisions.
- Floods travel to the edge of the network. So the traffic on every channel grows with the number of people in the whole network, not only with the number of people nearby.
- Repeaters drop every packet whose version number they don't know. This makes it hard to introduce any new packet format.
- The encryption of version 1 has known weaknesses. For example, its integrity check is only 2 bytes long, and equal blocks of text are encrypted in the same way. These weaknesses have been discussed in public since [#259](https://github.com/meshcore-dev/MeshCore/issues/259).

Repeaters belong to many different people. Many of them are installed in places that are hard to reach, and some of them will never be updated. So every change has to work while old and new firmware share a network, and it should not make things worse for people who don't update.

## The four parts

The changes are divided into four parts. The division follows one question: who has to update before a change takes effect, and what happens to the nodes that don't?

| Part | What changes | Who has to update | Nodes with older firmware | Aim |
|---|---|---|---|---|
| **1. Better logic in each node** | [Retries at each hop](docs/stage-1.md#hop-retries). [Private messages before group messages, and listening before transmitting](docs/stage-1.md#private-messages-first-and-channel-sensing). [Resending floods](docs/large-networks.md#the-four-parts-with-flood-resend) that no repeater picked up. [A limit on how far floods travel](docs/large-networks.md#the-flood-limit) when the channel is busy. [Forwarding packets of newer versions](patches/0003-relay-newer-versions.patch) instead of dropping them | Only the node itself | Not affected | Delivery |
| **2. New messages alongside version 1** | Repeaters tell their neighbors which other repeaters they hear ([neighbor maps](docs/stage-1.md#neighbor-maps)). With the maps, repeaters [take turns](docs/stage-1.md#relay-order), [leave out relays](docs/stage-1.md#leaving-out-relays) that nobody needs, and send a packet around a repeater that has failed. Companions tell a repeater that they depend on it ([home repeaters](docs/stage-1.md#home-repeaters)). Adverts get two new fields: [capability bits](docs/stage-2.md#capability-bits) and the [height and gain of the antenna](docs/stage-2.md#height-and-gain-of-the-antenna) | The nodes that use the new messages | They ignore the new messages | Delivery, less airtime |
| **3. Version 2 messages** | [New encryption](docs/v2-spec.md#4-encryption) with a longer integrity check, built from standard functions that MeshCore and its library already have (HMAC-SHA-256 and AES). [Receipts](docs/v2-spec.md#5-receipts) that others can't forge. [Counters](docs/v2-spec.md#6-counters) against replayed messages. [New keys from time to time](docs/v2-spec.md#7-key-renewal). [Secure group channels](docs/v2-spec.md#10-groups) | The two people in a conversation, or all members of a group channel. No repeater | [Repeaters forward these messages](docs/stage-2.md#how-old-repeaters-treat-new-packets) without reading them. People with older firmware keep receiving version 1 | Security |
| **4. Version 2 packets** (optional) | Repeaters record the quality of each link in the packet. The recipient keeps a [second route, and the sender is told when a route breaks](docs/v2-spec.md#8-delivery) | Every repeater on the way | Repeaters drop these packets, so [the next attempt is sent as version 1](docs/stage-2.md#when-to-use-native-packets) | Delivery |

Parts 1 and 2 don't change the version 1 protocol. Parts 3 and 4 make up version 2. Each part can be adopted without the parts that follow it. Part 3 needs only the capability bits from part 2. Part 4 needs part 3, and from part 2 it needs the capability bits and the neighbor maps.

**Wrapped and native.** A version 2 message of part 3 is sent inside an ordinary version 1 "group data" packet. The proposal calls this a **wrapped** message. Repeaters with older firmware forward it like any other group data packet. This was tested with the code of all 37 repeater releases since March 2025. Part 4 sends version 2 packets without a version 1 packet around them. The proposal calls these **native** packets. Repeaters can add information to a native packet on the way, but repeaters with older firmware drop it. So the sender decides for each contact which form to use. If a native attempt isn't confirmed, the next attempt is wrapped.

**Why a new protocol version is needed.** Most of the delivery problems can be solved within version 1, and parts 1 and 2 do that. The security problems can't. Version 1 has no room for a longer integrity check, for a counter, or for a receipt that requires the shared key. Nodes with older firmware couldn't read a packet in which any of these was different. Part 3 changes only what the two ends of a conversation have to understand. Part 4 also changes what repeaters have to understand. Its only benefit is better delivery, so it should be decided last, after tests with radios.

**One change should be merged first,** even if nothing else is accepted. With this change, a repeater forwards packets of a version that it doesn't know, instead of dropping them. It reads only the parts of the packet that every version keeps the same, and it treats these floods like group messages. Repeaters that are already installed can't be changed remotely, and some of them will never be updated. Every repeater that is installed without this change makes later versions harder to introduce. The change is about 50 lines long ([patch 0003](patches/0003-relay-newer-versions.patch)), and it does nothing until somebody sends such packets.

## Results from the simulator

The changes were tested with a simulator that was written for this proposal. It models radio links, collisions, and the timing rules of the current firmware (v1.19). Three kinds of network were simulated:

- **Networks with hubs.** A few repeaters on high sites hear many others (about 22 each), and most repeaters hear only a few (about 3). Real networks look like this.
- **Dense networks**, in which every repeater hears about 24 others.
- **Sparse networks**, in which every repeater hears about 4 others.

The networks have 80 to 150 repeaters and 60 people. The traffic consists of group messages, private messages, adverts, and requests to repeaters, in the proportions that [public analyzers show](docs/real-networks.md#what-real-networks-look-like).

The results use these measures. For all of them, higher is better.

- **People reached by a group message:** the average percentage of people who receive a group message.
- **Worst-served tenth:** the 10% of people who receive the fewest group messages. For them, the measure is the average percentage of group messages that they receive.
- **Private messages confirmed:** the percentage of private messages for which the sender receives a receipt, either within 30 seconds or at any time.
- **Requests answered:** the percentage of requests for which the answer arrives.
- **Airtime efficiency:** the airtime that would be needed in the best case, divided by the airtime that was actually used. The simulator's README explains [how it is computed](simulator/README.md#airtime-efficiency).

![Six charts, one for each measure. Each chart has one line for networks with hubs, one for dense networks and one for sparse networks, from the current firmware to all four parts](docs/figures/four-parts.png)

Each point is the average of 8 random networks of each kind, with medium traffic, after every node has been updated.

<details><summary>The same results as a table</summary>

<!-- table: four_parts -->
| Firmware | People reached by a group message | Worst-served tenth | Private messages confirmed within 30 s | Private messages confirmed | Requests answered | Airtime efficiency |
|---|---:|---:|---:|---:|---:|---:|
| **Networks with hubs,** current firmware | 67% | 60% | 33% | 51% | 42% | 11% |
| Part 1 | 70% | 64% | 36% | 59% | 53% | 11% |
| Parts 1 and 2 | 73% | 66% | 35% | 79% | 72% | 15% |
| Parts 1 to 3 | 73% | 66% | 33% | 79% | 68% | 15% |
| All four parts | 72% | 65% | 42% | 86% | 70% | 14% |
| **Dense networks,** current firmware | 83% | 80% | 63% | 82% | 63% | 6% |
| Part 1 | 85% | 81% | 63% | 91% | 74% | 6% |
| Parts 1 and 2 | 88% | 83% | 62% | 96% | 84% | 7% |
| Parts 1 to 3 | 88% | 86% | 60% | 96% | 86% | 7% |
| All four parts | 87% | 84% | 62% | 98% | 86% | 7% |
| **Sparse networks,** current firmware | 82% | 76% | 40% | 77% | 54% | 22% |
| Part 1 | 84% | 78% | 47% | 83% | 61% | 22% |
| Parts 1 and 2 | 85% | 79% | 42% | 92% | 81% | 23% |
| Parts 1 to 3 | 85% | 80% | 38% | 93% | 81% | 24% |
| All four parts | 86% | 79% | 50% | 96% | 81% | 23% |
<!-- end -->

</details>

What the results show:

- **Parts 1 and 2 bring most of the gain in messages confirmed and requests answered.** On networks with hubs, 79% of private messages were confirmed instead of 51%, and 72% of requests were answered instead of 42%.
- **Part 3 brings security,** which a simulation can't show. It costs about 1 percentage point of the messages confirmed within 30 seconds, because receipts and returned routes are a few bytes longer.
- **Part 4 confirms more messages within 30 seconds** on networks with hubs and on sparse networks, after enough repeaters have been updated.
- **Disadvantages.** Group messages take longer to arrive, because repeaters wait for their turn to relay: 7 seconds on average instead of 4.9 with medium traffic, and 11 seconds instead of 6.5 on a busy network. On a network with more traffic than its channel can carry, fewer private messages are confirmed within 30 seconds, although more are confirmed in total.
- **Real networks will probably gain less.** On real networks, links can stay poor for longer than in the model, repeaters are not always well placed, and the retry behavior of the phone apps couldn't be checked. The [simulator's README](simulator/README.md) describes what the model includes and what it leaves out.

### While only some repeaters have been updated

![Four charts: private messages confirmed within 30 seconds and at any time, requests answered, and people reached by a group message, by the percentage of repeaters that have been updated](docs/figures/mixed.png)

In these simulations, every person's radio had the same firmware as the updated repeaters. The dashed lines show parts 1 and 2. The solid lines show all four parts.

- **No minimum number of updated repeaters is needed.** With only a quarter of the repeaters updated, more private messages were confirmed, more requests were answered, and group messages reached more people than today, on all three kinds of network.
- **Dense networks are slower during the update.** While the update is under way, between 58% and 63% of private messages are confirmed within 30 seconds, compared with 63% today. After a full update, the value is 62%.
- **Native packets (part 4) are useful once about half of the repeaters have been updated.** Below that, the radios quickly learn to use wrapped messages instead, and nothing is lost.

Support for version 1 stays. Ending it is not part of this proposal.

### An example

Ann sends a private message to Ben. There are three repeaters on the route, and the second one has failed.

- **Current firmware:** The first repeater forwards the message, and it doesn't notice that nobody received it. Ann's radio sends the message along the same route three times, and then it sends the message a fourth time as a flood.
- **Part 1:** The first repeater listens for the second one to forward the message. It doesn't hear this, so it sends the message up to two more times. This helps if the link was only disturbed, but not if the repeater has failed.
- **Part 2:** The first repeater looks in its neighbor maps for another repeater that can reach the third one, and it sends the message there. The third repeater and Ben's radio can have older firmware.
- **Part 3:** Forwarding works in the same way. If Ann and Ben have both updated, the text is encrypted with version 2 and wrapped in a version 1 packet.
- **Part 4:** If every repeater on the route can forward native packets, the message is sent as a native packet. Because the message took a detour, Ben's radio reports the new route to Ann. If a native attempt isn't confirmed, Ann's radio sends the next attempt wrapped.

## Large networks

A flood uses airtime everywhere it goes. If every flood goes everywhere, the channel at each place has to carry the traffic of everybody in the whole network. In the simulation, a network of 1,000 repeaters spread over a larger area had a channel use of 34%, compared with 6% for a network of 125 repeaters, although nobody sent more messages. Group messages reached 56% of the people nearby, instead of 88%. The four parts alone don't solve this.

![Eight charts: channel use, group messages and private messages in networks of 125 to 1,000 repeaters, once for a larger area and once for a denser one](docs/figures/growth.png)

For this reason, part 1 includes two more changes. Both are in the prototype.

- **Flood limit.** Each repeater measures how much of the last minute the channel was in use. The busier the channel, the fewer repeaters a flood may already have crossed if this repeater is to relay it. Private messages may travel three times as far as group messages. In a quiet network, no flood gets as far as the limit, and nothing changes. The limit was chosen by [what gets lost](docs/large-networks.md#how-strict-should-the-limit-be), and not by how much airtime it saves, because airtime that nobody uses is wasted.
- **Flood resend.** A node that starts a flood listens for a repeater to relay it. If it hears none, it sends the same packet again after about 5 seconds, and it does this at most twice. Several forks of MeshCore already do this.

With 1,000 repeaters over a larger area and little traffic, these two changes and the four parts together raised the percentage of nearby people who received a group message from 56% to 79%. Private messages between nearby people were confirmed within 30 seconds in 90% of cases, instead of 52%. The price is that group messages from far away reach fewer people when the channel is busy. Across the whole network, group messages reached 33% of all people instead of 53%. This can't be avoided with one shared channel. [Large networks](docs/large-networks.md) describes the rule, its settings, and more results.

## Where to read more

| If you... | Read |
|---|---|
| maintain MeshCore or write firmware | The [full proposal](proposal/MeshCore-v2-migration-proposal.pdf), the guides to [parts 1 and 2](docs/stage-1.md) and [parts 3 and 4](docs/stage-2.md), the [version 2 specification](docs/v2-spec.md), and the [patches](patches) |
| run a repeater | The [guide for repeater owners](docs/operators.md). In short, no settings have to be changed |
| write an app | The [register of settings](docs/settings.md), which also lists what the apps would have to add |
| review cryptography | [Sections 3 to 7 of the specification](docs/v2-spec.md#3-keys), and the [review notes](docs/crypto-review.md) |
| want to know how far floods travel, and what that costs | [Large networks](docs/large-networks.md) |
| want to check the results | [Networks shaped like real ones](docs/real-networks.md), its list of [cases that need care](docs/real-networks.md#other-cases-that-need-care), and the [simulator](simulator) |
| want to test the firmware | The [test guide](https://github.com/jasonkresch/MeshCore/blob/v2-prototype/docs/v2_test_guide.md) for the [prototype firmware](https://github.com/jasonkresch/MeshCore/tree/v2-prototype) for the RAK4631. Please read [How you can help](#how-you-can-help) first |

## What has been built

The [prototype firmware](https://github.com/jasonkresch/MeshCore/tree/v2-prototype) contains every function in the table below. Each part has its own build options. The [patches](patches) are smaller, separate versions of the same functions for MeshCore's `dev` branch.

| Part | Function | Code |
|---|---|---|
| 1 | Hop retries | By Florian Sager in [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670), with one addition |
| 1 | Private messages first, and listening before transmitting | [Patch 0002](patches) |
| 1 | Flood limit | [Patch 0008](patches) |
| 1 | Flood resend | [Patch 0009](patches) |
| 1 | Forwarding packets of newer versions | [Patch 0003](patches) |
| 1 | Planned waits don't count towards MeshCore's 60-second limit for the send queue | [Patch 0010](patches) |
| 2 | Neighbor maps, relay order, leaving out relays | [Patch 0001](patches) |
| 2 | Home repeaters | [Patches 0001 and 0006](patches) |
| 2 | Detours, timeouts | Prototype only |
| 2 | Capability bits, height and gain of the antenna | [Patches 0004 and 0007](patches) |
| 3 | Version 2 private messages, new keys from time to time, group channels | Prototype, and [sample code](reference) in Python and C++. [Patch 0005](patches) reserves the marker for wrapped messages |
| 4 | Native packets for private messages | Prototype only |

## Remaining work

**Required:**

| Item | Why it isn't done yet | Needed before |
|---|---|---|
| Tests on real radios | Until now, only a PC and a compiler were available. The tests will be done in two steps. The first step is on a frequency that the local network doesn't use. The second step is on the live network, with the agreement of the owners of nearby repeaters. The tests include checking how well a radio [measures the channel use](docs/large-networks.md#in-the-firmware) | Any part is submitted |
| A run in a simulator that executes the real firmware | Not done yet | Part 2 |
| People with older firmware who rarely transmit | Found in the last review of old releases. A repeater only learns that such a person depends on it when the person transmits. A [possible solution](docs/stage-1.md#home-repeaters) is described | Part 2 |
| Review of the cryptography, and an independent implementation | This has to be done by a cryptographer who didn't write the code | Part 3 is released |
| Agreement on reserved values | The marker byte, the capability bits, the antenna field, the two control messages, and the last version number have to be agreed with the MeshCore maintainers | Parts 2 to 4 |
| Builds for other boards | Lack of time, and of boards to test on. Version 2 has only been built for the RAK4631. The separate patches also build for the Heltec V3 | Part 3 is released |

**Can follow later:**

| Item | Why it isn't done yet |
|---|---|
| Version 2 for logins, requests and telemetry | Not designed yet. These packets carry passwords and commands, and they need rules of their own |
| Reliable deletion of old keys | Flash memory keeps old copies until a page is erased. This matters if a device is stolen and its memory is read |
| A flood limit by distance | In very large networks, [a limit by distance](docs/large-networks.md#hops-or-distance) did better for group messages. This needs the position of the first repeater on the path, and it hasn't been simulated yet |
| Longer neighbor lists | A neighbor map has room for 24 repeaters. [A simulation](docs/large-networks.md#neighbor-lists-with-a-limit) shows a benefit from longer lists in dense networks |
| Several routes for each contact | A radio now keeps the best route and a second one. Keeping more needs more memory, and a simulation first |
| Choosing version 1 or 2 for a single message, and heights and links on public maps | These need support in the apps and the map applications |
| Messages for people who are offline | This is a separate function, see [#3519](https://github.com/meshcore-dev/MeshCore/issues/3519) |
| Small security changes in version 1 | These change the rules of version 1, which is best decided by the MeshCore maintainers |

## Contents of this repository

| Folder | Contents | State |
|---|---|---|
| [`proposal/`](proposal) | The full proposal as a PDF, and its source | Draft 17 |
| [`docs/`](docs) | The guides to [parts 1 and 2](docs/stage-1.md) and [parts 3 and 4](docs/stage-2.md), the [guide for repeater owners](docs/operators.md), the [register of settings](docs/settings.md), the [version 2 specification](docs/v2-spec.md), and [review notes on its cryptography](docs/crypto-review.md) | Draft |
| [`patches/`](patches) | Ten small patches for MeshCore's `dev` branch, and the whole prototype as one patch | Tested on a PC, and built for two boards. Not yet run on radios |
| [`reference/`](reference) | Version 2 in Python and C++, with test vectors. Also counters, key renewal, neighbor maps, and the rules for choosing between version 1 and version 2 | Tested on a PC. Not reviewed |
| [`tests/`](tests) | Tests that run MeshCore's own packet code, including the code of all 37 repeater releases | Passing |
| [`simulator/`](simulator) | The network model, every experiment, and [all results](simulator/results) | Not yet compared with a real network |

To run the checks yourself:

```
git clone https://github.com/meshcore-dev/MeshCore.git
tests/run.sh MeshCore                                   # older releases, and the patches
make -C reference/cpp test                              # C++ sample code
(cd reference/python && python3 -m unittest)            # Python sample code; needs: pip install cryptography
make -C simulator && simulator/meshsim mode=1 seed=1    # one simulated network
```

## How you can help

You can send information and comments by [opening an issue](https://github.com/jasonkresch/meshcore-v2-proposal/issues) in this repository.

- **Repeater owners:** please tell us how many neighbors your repeater has, how much of the time its channel is in use, and how many repeaters are in your network.
- **Users:** please tell us how often your app shows that no repeater relayed a group message.
- **Firmware developers:** please check the statements about older releases, and run the prototype in a [simulator that executes the real firmware](simulator/README.md#other-simulators).
- **Owners of spare RAK4631 radios:** please test the prototype together with older firmware, first on a frequency that nobody else uses.
- **Cryptographers:** please review [sections 3 to 7 of the specification](docs/v2-spec.md#3-keys). The [review notes](docs/crypto-review.md) list every difference from a standard and every known weakness.
- **MeshCore maintainers:** please give your opinion on each of the four parts. Three reservations would keep the way open for version 2, even if everything else changes: the [capability bits](docs/stage-2.md#capability-bits), the [marker for wrapped messages](docs/v2-spec.md#9-inside-a-version-1-packet), and the [rules for later versions](docs/v2-spec.md#1-rules-for-every-version-after-1).

Please don't open pull requests on MeshCore directly from this repository. The MeshCore project asks for an issue before each change, for small pull requests, and for somebody who has read the code and tried it. [patches/README.md](patches/README.md#before-you-open-a-pull-request) has the details.

If you have found a security problem in MeshCore itself, please report it privately, as described in [SECURITY.md](SECURITY.md).

## How this proposal was made

[Jason Resch](https://github.com/jasonkresch) started this proposal with questions about MeshCore's encryption and about how MeshCore behaves on busy channels. His later questions led to neighbor maps, home repeaters, simulations of networks that are similar to real ones, the flood limit, and the division into four parts. The analysis, the simulator, the prototype firmware and the text were produced with Claude, an AI model made by Anthropic, under his direction.

The proposal builds on the work of others:

- the security discussion in [#259](https://github.com/meshcore-dev/MeshCore/issues/259), and the version 2 drafts in [#1450](https://github.com/meshcore-dev/MeshCore/pull/1450) and [#1677](https://github.com/meshcore-dev/MeshCore/pull/1677)
- hop retries in [#1342](https://github.com/meshcore-dev/MeshCore/issues/1342), [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670) and [#2980](https://github.com/meshcore-dev/MeshCore/pull/2980)
- leaving out relays in [#4178](https://github.com/meshcore-dev/MeshCore/issues/4178) and [#3019](https://github.com/meshcore-dev/MeshCore/pull/3019)
- [UMSH](https://umsh.dev/docs/protocol/meshcore-comparison.html), a separate protocol that began as an idea for a "MeshCore 2.0"

This repository uses the [MIT license](LICENSE), the same license as MeshCore.
