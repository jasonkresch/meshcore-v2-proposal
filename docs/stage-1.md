# Parts 1 and 2: better logic, and new messages alongside version 1

This document describes parts 1 and 2 of the [proposal](../README.md#the-four-parts) in detail. It is written for firmware developers. If you run a repeater, the [guide for repeater owners](operators.md) is shorter. All settings are listed in the [register of settings](settings.md). (The file is called `stage-1.md` because earlier drafts called these two parts "stage 1".)

Parts 1 and 2 change when a node transmits, how often it transmits, and which route it writes into a packet. They don't change the version 1 packet format. Part 2 adds two small new messages, which go only to nodes in direct range. So nodes with old and new firmware can work side by side from the first update.

- **Part 1, better logic in each node,** needs nothing from other nodes. It contains [hop retries](#hop-retries), and [private messages first, with channel sensing](#private-messages-first-and-channel-sensing). Three more changes belong to part 1: the [flood limit](large-networks.md#the-flood-limit), [flood resend](large-networks.md#what-was-simulated), and [forwarding packets of newer versions](stage-2.md#forwarding-packets-of-newer-versions). They were added later, so the tables on this page don't include them.
- **Part 2, new messages alongside version 1,** adds [neighbor maps](#neighbor-maps) and the notice to a [home repeater](#home-repeaters). The maps make possible detours, [relay order](#relay-order), [leaving out relays](#leaving-out-relays), and the [new timeouts](#timeouts). The timeouts belong to part 2 because a companion uses the maps to see whether the repeaters around it have been updated.

This is the design that the proposal recommends, and it is the design in the [prototype firmware](https://github.com/jasonkresch/MeshCore/tree/v2-prototype). **It has two goals: more messages arrive on average, and nobody is noticeably worse off than today.** The second goal ruled out several ideas that looked good on average. [Networks shaped like real ones](real-networks.md) describes how the design was found.

Two symbols are used throughout this document:

- `t` is the airtime of the packet in question.
- The **load** is the fraction of the last minute during which the node heard packets.

## The design in short

1. **Hop retries.** A repeater that doesn't hear the next repeater pass a packet on sends the packet again, up to two more times.
2. **Neighbor maps.** Repeaters tell their neighbors which other repeaters they hear. If the next repeater on a route stays silent, the packet takes a detour around it.
3. **Relay order.** When a flood arrives, the repeater that can reach the most other repeaters relays first.
4. **Leaving out relays.** A repeater stays silent only if it knows that each of its neighbors has probably received the packet already.
5. **Home repeaters.** A radio that hears only a few repeaters tells the best of them that it depends on it. That repeater then never leaves out a relay.
6. **Private messages first** when the channel is busy.
7. **New timeouts** in companions, once the repeaters around them have been updated as well.

None of this needs a setting.

## What it brings

The table below shows the results on simulated networks that weren't used for choosing the design. The traffic contains everything that real networks carry: group messages, private messages, adverts, and requests to repeaters. **Higher is better in every column.** Each cell shows the value with the current firmware, and then the value with parts 1 and 2.

<!-- table: vary -->
| Current firmware → parts 1 and 2 | People reached by a group message | Worst-served tenth | Private messages confirmed within 30 s | Private messages confirmed | Requests answered | Airtime efficiency | Nobody worse off |
|---|---:|---:|---:|---:|---:|---:|---:|
| **Hubs, quiet traffic** | 88% → 91% | 78% → 82% | 57% → 71% | 69% → 86% | 60% → 86% | 12% → 15% | 99% |
| **Hubs, medium traffic** | 72% → 74% | 65% → 67% | 42% → 51% | 57% → 82% | 45% → 72% | 13% → 16% | 99% |
| **Hubs, busy traffic** | 54% → 54% | 48% → 48% | 27% → 20% | 44% → 63% | 26% → 49% | 14% → 16% | 100% |
| 15% live below their own repeater | 72% → 74% | 64% → 67% | 47% → 57% | 63% → 87% | 48% → 75% | 14% → 17% | 100% |
| Answers in bursts | 68% → 71% | 60% → 63% | 41% → 47% | 59% → 83% | 50% → 74% | 12% → 16% | 100% |
| Half as many repeaters | 71% → 75% | 62% → 66% | 46% → 57% | 61% → 76% | 49% → 67% | 23% → 27% | 100% |
| Twice as many repeaters | 69% → 73% | 64% → 69% | 39% → 50% | 57% → 85% | 45% → 76% | 6% → 8% | 100% |
| Slow radio setting | 61% → 63% | 54% → 58% | 22% → 26% | 56% → 78% | 40% → 63% | 12% → 15% | 100% |
| Fast radio setting | 81% → 83% | 73% → 76% | 57% → 69% | 57% → 84% | 54% → 77% | 12% → 16% | 100% |
| 1 in 4 repeaters louder | 70% → 73% | 65% → 68% | 36% → 50% | 50% → 77% | 47% → 73% | 9% → 13% | 100% |
| 2-byte IDs | 70% → 74% | 63% → 66% | 42% → 54% | 59% → 82% | 48% → 72% | 12% → 16% | 100% |
| Evenly spread, 4 neighbours | 84% → 87% | 78% → 81% | 74% → 79% | 88% → 97% | 59% → 83% | 24% → 26% | 100% |
| Evenly spread, 8 | 85% → 91% | 80% → 87% | 79% → 84% | 91% → 100% | 64% → 92% | 15% → 18% | 100% |
| Evenly spread, 25 | 84% → 90% | 80% → 87% | 82% → 82% | 92% → 99% | 68% → 88% | 6% → 7% | 100% |
<!-- end -->

The columns mean:

- **People reached by a group message:** the average percentage of people who receive a group message.
- **Worst-served tenth:** the 10% of people who receive the fewest group messages. For them, the measure is the average percentage of group messages that they receive.
- **Private messages confirmed:** the percentage of private messages for which the sender receives a receipt, either within 30 seconds or at any time.
- **Requests answered:** the percentage of logins, status requests and telemetry requests to repeaters that are answered.
- **Airtime efficiency:** the airtime that a perfect planner would need, divided by the airtime that was actually used. The perfect planner knows every link, never has to retry, and delivers the same messages to the same people. 100% would be ideal. The [simulator's README](../simulator/README.md#airtime-efficiency) explains how it is computed.
- **Nobody worse off:** the percentage of people who receive at most 5 percentage points fewer group messages than with the current firmware. For example, a person who receives 75% of the messages today counts as not worse off at 71%, but not at 69%. Chance alone moves some people by more than 5 points. When the current firmware is run twice on the same networks, the two runs differ by that much for 15% of people on the quiet network, where so few messages are sent that each one counts. On the other networks, they differ by that much for less than 1% of people.

**What gets worse.** Group messages take longer to arrive, because repeaters take turns. With medium traffic, they take about 7 seconds instead of 5. On the busy network, they take 11 seconds instead of 6.5. The busy network is overloaded with any firmware: its channel is in use 36% of the time. Parts 1 and 2 still get more private messages confirmed and more requests answered there. But fewer private messages are confirmed within 30 seconds, and group messages reach no more people than today. For comparison, the busiest repeaters in the United Kingdom [spend 23 to 24% of the day receiving](https://meshcore.co.uk/blog/damaged-packets.html), which is close to the medium level of traffic.

## Hop retries

After a repeater passes on a routed packet, it listens for the next repeater to pass it on as well. If it hears nothing, it sends the packet again.

- The packet counts as delivered once the repeater hears the same packet with fewer hops left. On the last link, the recipient's receipt also counts. Repeaters with firmware 1.7.4 to 1.15 pass on only the first 4 bytes of an ACK, so an ACK is recognized by these 4 bytes.
- The waiting times are those of [#2670](https://github.com/meshcore-dev/MeshCore/pull/2670), which were tuned on hardware: 1.5 s + 2`t`, with some random variation, and longer for the second retry. Shorter waits looked better in earlier drafts. In the model, they make no difference once the other changes are in place.
- A repeater sends at most two retries. If the next repeater did pass the packet on and only its echo was lost, the retry does no harm, because version 1 already ignores packets that a node has seen before.

This repository has no patch for hop retries, because #2670 and [#2980](https://github.com/meshcore-dev/MeshCore/pull/2980) already implement the idea, and #2670 has been tested on hardware.

## Neighbor maps

Today, a repeater keeps one signal reading for each repeater that it hears, and it uses the reading only for display. It doesn't know how well the other repeaters hear *it*, or which repeaters lie beyond them. Links often differ by direction, so this matters. For example, a repeater on a tower with a strong transmitter may reach you easily, but never hear your answer.

So each repeater sends its neighbors a short list of the repeaters that it hears. For each of them, the list gives two readings: how well this repeater hears it, and how well it hears this repeater, as it has reported in its own map. The list goes only to nodes in direct range, and it is never relayed.

| Bytes | Contents |
|---|---|
| 1 | `A0`, an unused subtype of the version 1 control packet. Nodes with older firmware ignore it |
| 1 | Number of links, at most 24 |
| 2 | ID of the sender |
| 4 | Time |
| 4 per link | ID of the neighbor (2 bytes), how well the sender hears it (1 byte), how well it hears the sender (1 byte) |
| 64 | Signature |

Both readings are given in dB above the weakest signal that the radio can decode, averaged over time. The second reading is −128 if the neighbor hasn't reported one, for example because it has older firmware.

Repeaters send a map about twice an hour, at random times. Each repeater spends about 0.04% of its time on this, which is about a second and a half per hour. All results for parts 1 and 2 and for version 2 include this airtime. Flooding the same maps to the whole network would take each repeater more than 40 times as long.

A repeater uses the maps that it receives for three things: detours, relay order, and leaving out relays.

**Detours.** When all retries have failed, the repeater looks for a neighbor that meets three conditions: it hears this repeater, it is heard by the repeater after the silent one, and both links have more than 3 dB to spare. The repeater writes that neighbor into the path in place of the silent repeater, and it sends the packet there. Repeaters with version 1 firmware accept this, because they recognize repeated packets by their payload, not by their path. A repeater that failed to respond three times is removed from the map until it is heard from again. A [native version 2 packet](stage-2.md#when-to-use-native-packets) is only sent through a repeater that can forward it.

**A repeater without a clock.** A map must have a later time than the map before it, so that nobody can replay an old recording. A repeater without a clock starts at a time in the past after a restart. Its maps are accepted again once its last map has expired, after 100 minutes.

**Bridges.** Maps and notices don't cross a bridge, because they describe radio links.

[`mcv2_neighbour_map.h`](../reference/cpp/mcv2_neighbour_map.h) contains the encoding and the search for a detour, with tests.

**Which signals count.** A repeater measures its links from maps, from adverts, and from the relays of repeaters with older firmware. If one signal fits several neighbors because they have the same short ID, it counts for none of them. Every repeater relays a flood only once. So if two copies with the same 1-byte ID arrive by different ways, two repeaters share that ID, and the second one is added to the neighbors. This matters for a neighbor with older firmware whose adverts don't arrive. A repeater keeps up to 40 neighbors. If it hears more than that, it goes back to relaying everything.

## Relay order

When a flood arrives, every repeater that hears it wants to relay it. Today, each repeater waits a random time of up to 2.5`t`. Which repeater relays first is a matter of luck.

With this change, each repeater works out how many other repeaters it could still reach: the repeaters that hear it and that the sender doesn't reach. From the maps, it also knows this number for its neighbors. It waits one `t` for each neighbor that could reach more, up to 8`t`, plus a random time of up to 1`t`.

If another copy arrives during the wait, but some neighbors are still not covered, the repeater waits once more, because another repeater may cover them too.

**A repeater does this only if at least 80% of the repeaters around it send maps.** Repeaters with older firmware don't wait for anybody, so waiting for them costs time and saves nothing. In simulated dense networks with half of the repeaters updated, an earlier version without this rule made messages slower than today.

Without maps, or if it isn't clear which neighbor sent the first copy, the repeater waits a random time, as it does today. For a packet heard directly from a person, the repeater waits only half as long, because no repeater can know who else has heard that person.

So a repeater on a hill relays first, without anybody configuring it. This is the opposite of a common piece of advice today, which is to give repeaters on high sites a longer `txdelay`. See the [guide for repeater owners](operators.md#what-changes).

## Leaving out relays

While a flood waits in the send queue, the repeater notes which repeaters have sent a copy: every repeater in the paths of the copies that it hears. A neighbor counts as **covered** if it has probably received one of these copies, according to its own map. More exactly, the chance that it has missed all of them must be below 5% for each link that it has, and never above 50%. A neighbor with only one link can't be left to chance. A neighbor with ten links will hear the packet from somebody else.

The repeater leaves out the relay only if **every** neighbor is covered. Otherwise, it relays the packet. If the maps are missing, old, or doubtful, it also relays the packet.

- **Neighbors with older firmware** send no map, but they appear in the maps of the repeaters that hear them. From these maps, the repeater estimates how well such a neighbor hears each sender, with an allowance of 3 dB, because the two directions of a link differ. The neighbor counts as covered if the chance that it has missed all copies is below 15%, or if it has been heard relaying the packet itself. If no repeater that sends maps hears it, it counts as not covered.
- **IDs of 1 byte are weak evidence.** Most networks use 1-byte IDs in paths, and several repeaters can have the same one. So a copy with such an ID counts as only 60% certain. In dense networks, this makes a large difference.
- **A copy counts only if it is plausible.** It must come from a known neighbor, and its signal must be within 10 dB of the usual signal of that neighbor. This makes it harder to silence a repeater with forged copies, but not impossible. Somebody who imitates the signal of a neighbor can still do it, within the range of one transmitter.
- **Bridges** receive every packet, whether or not the radio leaves out the relay.
- This applies to all floods: messages, requests, logins and adverts.

[#3019](https://github.com/meshcore-dev/MeshCore/pull/3019) by Florian Sager follows the same idea by other means. A simpler rule, which counts the copies that a repeater hears, is described in [#4178](https://github.com/meshcore-dev/MeshCore/issues/4178) and was in the first version of patch 0001. Counting copies does harm around hubs, and it should not be released.

## Home repeaters

The maps show repeaters, not people. A person who hears two or three repeaters can be forgotten by all of them, because the *repeaters* around that person are covered. Also, many people have a repeater on their roof and a small radio in the house below, which hears nothing else.

So each radio that isn't a repeater (companions, room servers and sensors) counts how many repeaters it hears well, with at least 3 dB to spare. If there are three or fewer, it tells the best of them: "you are my home repeater". A home repeater never leaves out a relay.

The notice is one packet of up to 8 bytes, which nobody relays. It is sent about twice a day, at random times. It contains `B0`, an ID (2 bytes), the signal in dB above the weakest signal that can be decoded (1 byte), the length of the repeater's ID (1 byte), and that ID (1 to 3 bytes). A notice is valid for 36 hours. The ID of the sender is random and changes at each start, so that it doesn't show whose radio it is. The packet isn't signed. Somebody who forges one can only make a repeater relay as much as it does today.

Radios with older firmware can't send this notice. For them, there is a **roll call**. Every repeater relays some of the packets that it receives directly from a person: every advert, and one in four of the other packets. A repeater can tell that a flood came directly from its sender, because the path of the flood is still empty. Each repeater then counts how many other repeaters relay the same packet within a minute. If there are two or fewer, that person hears few repeaters. This repeater then relays all floods for a week, and so do the others that heard the person.

**After a restart,** a repeater doesn't know yet which people depend on it. So it leaves out no relays for the first 15 hours. By then, every radio with new firmware has had time to send its notice at least once.

**Open problem.** A repeater doesn't know about a person with older firmware who hasn't transmitted since the repeater started, or not for more than a week. If this person depends on that repeater alone, group messages can be lost. A possible solution: the repeater keeps the list in flash memory, remembers people for 4 weeks instead of one, and leaves out relays only after it has listened for 2 weeks in total. This isn't implemented yet. Until then, the owner can use `set relay.cancel off`. The same applies to somebody who never transmits, or whose transmissions no repeater hears.

## Private messages first, and channel sensing

When several packets are waiting, a node sends receipts and routed packets first, then private messages that are flooded, and then group messages. Adverts can also wait.

As the channel fills up, a repeater leaves out unneeded relays of group messages sooner. With a probability of 1.5 × (load − 5%) / 95%, it doesn't wait for another copy, but only if all of its neighbors are covered already. A repeater that heard the message directly from its sender always relays it.

Channel sensing (`set cad on` today) is turned on, so that a node also notices packets that it can't decode. Everything else stays as it is: the node tries again after 0.12 to 0.36 s, and it transmits after 4 s at the latest. Longer waits [had no clear advantage](#what-was-tried-and-dropped) in the model.

## Timeouts

A companion waits for a receipt before it tries again. On a known route, it waits 1 s + (7`t` + 0.3 s) for each link. After a flood, it waits 2 s + 25`t`, and twice as long after the second flood. Both times are stretched by 1 + 2 × load. Today, a companion waits 0.5 s + 16`t` after a flood, whether the recipient is one hop away or seven.

The attempts alternate: known route, flood, known route, flood. A companion floods a message at most twice, as the MeshCore project's rules ask.

**The new timeouts only help if the repeaters retry each hop.** Among repeaters with older firmware, today's timeouts work better. So a companion uses the new timeouts only when at least half of the repeaters that it hears send maps. It goes back to today's timeouts if they stop doing so.

## Security

Two changes would help until version 2 arrives. Both come from reading the source code. Neither has a patch, and neither has been tested.

- A radio remembers the timestamps of recent messages from each contact, and discards repeated ones, as proposed in [#259](https://github.com/meshcore-dev/MeshCore/issues/259).
- A radio sends its receipts inside the encrypted packet that returns the route, which version 1 senders already understand, instead of as a bare hash. This costs about 14 bytes. The recipient has to repeat the route that it returned last time, so that the sender's route doesn't change.

## What each part contributes

The table below shows each change added to the current firmware by itself, on a network with hubs and medium traffic. Higher is better in every column.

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

**Relay order and leaving out relays bring the most.** They make room on the channel for everything else, including private messages and requests. Hop retries help these as well, but less than expected. This is probably because most losses in this model happen in floods, which nobody retries. In the hardware test of #2670, over weak links, hop retries raised delivery from 81 to 96 messages out of 100. The new timeouts alone do more harm than good to quick confirmations. They belong together with the other changes, which is why companions use them only where the repeaters have been updated.

## What was tried and dropped

All of these ideas were simulated. They made the results worse, or no better.

- **Only a longer timeout for floods.** Today's timeout is too short for messages that cross several repeaters, but the early second flood also works as a useful repeat. With only the timeout changed, 5 to 8 percentage points fewer messages were confirmed within 30 seconds, and little was gained in return.
- **Starting with a small flood,** and widening it if nobody answers. This saved almost no airtime, and it delayed the first contact.
- **Holding back weak copies for much longer.** This was no better than the short delay described above.
- **Counting both directions of a link in the route cost of version 2.** This looked right on paper, but it made no measurable difference in the model.
- **Counting copies** to decide whether to relay. This worked well on evenly spread networks, but it was harmful around hubs.
- **Longer waits for repeaters with many neighbors.** Everybody ended up waiting for the hubs.
- **Quiet copies.** Instead of staying silent, a repeater sent a copy at the lowest power, for radios close by. This took as much airtime as relaying everything, and it reached fewer people than home repeaters do.
- **Leaving out relays only while the channel is busy.** This brought little, because relays collide with each other even when the channel is quiet on average.
- **Better first routes from the maps,** and **preferring strong copies** in version 1. Neither made a measurable difference together with the other changes. In native version 2, preferring strong copies does help.
- **New timeouts in companions among repeaters with older firmware.** Fewer messages were confirmed quickly than with today's timeouts.
- **Dropping group messages that have waited for a long time.** This helped the first design, which waited longer. With this design, it has no measurable effect.
- **Shorter waits between hop retries** than those of #2670. There was no measurable gain with the other changes in place.
- **Growing pauses while the channel is busy.** This was part of the design up to draft 7. With all of the traffic of real networks, the results were mixed. With medium traffic, a few percentage points more private messages and requests got through. But on the busy network, confirmations came later, and group messages took 3 seconds longer. So today's rule stays.
- **Never transmitting on top of somebody else,** however long the wait. There was no difference beyond chance.
- **Longer waits for group messages on a busy channel.** These only made group messages slower.
- **Shorter turns for private messages,** and **requests to repeaters behind private messages.** There was no gain. With shorter turns, more relays collided, and fewer messages were confirmed.
